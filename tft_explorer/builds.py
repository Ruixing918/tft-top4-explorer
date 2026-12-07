"""Champion-specific equipment queries over actual same-copy item loadouts."""

from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

from .analysis import PlacementSummary


@dataclass(frozen=True)
class ChampionBoard:
    """One champion type on one player's board; repeated copies count once.

    Each loadout is one actual copy's equipped items. A combination must fit
    inside a single loadout, never the union of different copies or champions.
    Placements are integers 1..8 and loadouts are immutable, nonempty tuples.
    """

    match_id: str
    placement: int
    champion: str
    loadouts: tuple[frozenset[str], ...]

    def __post_init__(self):
        if not isinstance(self.match_id, str) or not self.match_id.strip():
            raise ValueError('Missing match identity.')
        if type(self.placement) is not int or not 1 <= self.placement <= 8:
            raise ValueError('Placement must be an integer in 1..8.')
        if not isinstance(self.champion, str) or not self.champion.strip():
            raise ValueError('Missing champion ID.')
        if not isinstance(self.loadouts, tuple) or not self.loadouts:
            raise ValueError('A champion board needs actual loadouts.')
        for items in self.loadouts:
            if not isinstance(items, frozenset) or any(not isinstance(x, str) or not x.strip() for x in items):
                raise ValueError('Loadouts must be immutable sets of item IDs.')


@dataclass(frozen=True)
class BuildResult:
    """Exact result totals and, for equipment, its actual comparison cohort."""

    identifier: str
    summary: PlacementSummary
    cohort_size: int
    baseline: PlacementSummary | None = None

    @property
    def rate_difference(self):
        if not self.baseline or not self.baseline.sample_count or not self.summary.sample_count:
            return None
        return float(Fraction(self.summary.top4_count,self.summary.sample_count)
                     - Fraction(self.baseline.top4_count,self.baseline.sample_count))

    def to_dict(self):
        result={'identifier': self.identifier, **self.summary.to_dict(), 'cohort_size': self.cohort_size}
        if self.baseline is not None:
            result.update(baseline=self.baseline.to_dict(),top4_rate_difference=self.rate_difference)
        return result


def _summary(records, ids):
    bins = [0] * 8
    for position in ids:
        bins[records[position].placement - 1] += 1
    return PlacementSummary(sum(bins), sum(bins[:4]), sum((i+1)*n for i,n in enumerate(bins)), tuple(bins))


def _order(row, order):
    s = row.summary
    if order == 'average_placement':
        primary = Fraction(s.placement_sum, s.sample_count)
    elif order == 'top4_rate':
        primary = -Fraction(s.top4_count, s.sample_count)
    elif order == 'sample_count':
        primary = -s.sample_count
    elif order == 'rate_difference':
        if row.baseline is None or not row.baseline.sample_count:
            raise ValueError('Rate difference requires a nonempty comparison cohort.')
        primary = -(Fraction(s.top4_count,s.sample_count)
                    - Fraction(row.baseline.top4_count,row.baseline.sample_count))
    else:
        raise ValueError('Unsupported ranking order.')
    return primary, -s.sample_count, row.identifier


class ChampionEngine:
    """Immutable champion/item postings with same-copy verification after intersect.

    Record identities (match, placement, champion) must be unique. Queries do not
    modify postings. Each qualifying player board contributes at most once.
    """

    def __init__(self, records):
        self.records = tuple(records)
        seen, postings, item_postings = set(), {}, {}
        for position, record in enumerate(self.records):
            if not isinstance(record, ChampionBoard):
                raise TypeError('Expected ChampionBoard records.')
            identity = (record.match_id, record.placement, record.champion)
            if identity in seen:
                raise ValueError('Duplicate champion-board identity.')
            seen.add(identity)
            postings.setdefault((record.champion, None), set()).add(position)
            for item in set().union(*record.loadouts):
                postings.setdefault((record.champion, item), set()).add(position)
                item_postings.setdefault(item,set()).add(position)
        self.postings = MappingProxyType({key:frozenset(ids) for key,ids in postings.items()})
        self.item_postings = MappingProxyType({item:frozenset(ids) for item,ids in item_postings.items()})

    def champions(self):
        return tuple(sorted(champion for champion,item in self.postings if item is None))

    def select(self, champion, items=()):
        required = frozenset(items)
        postings = [self.postings.get((champion,None), frozenset())]
        postings.extend(self.postings.get((champion,item), frozenset()) for item in required)
        postings.sort(key=len)
        selected = set(postings[0])
        for posting in postings[1:]:
            selected.intersection_update(posting)
        if len(required) > 1:
            selected = {i for i in selected if any(required <= loadout for loadout in self.records[i].loadouts)}
        return frozenset(selected)

    def summary(self, champion, items=()):
        return _summary(self.records, self.select(champion,items))

    def rank_champions(self, allowed, minimum=30, order='top4_rate'):
        rows = []
        boards = len({(r.match_id,r.placement) for r in self.records})
        for champion in sorted(allowed):
            summary = self.summary(champion)
            if summary.sample_count >= minimum:
                rows.append(BuildResult(champion,summary,boards))
        return tuple(sorted(rows,key=lambda row:_order(row,order)))

    def recommend(self, champion, allowed, equipped=None, minimum=10, limit=5, order_by='average_placement'):
        if type(minimum) is not int or minimum < 1 or type(limit) is not int or limit < 1:
            raise ValueError('Positive support and result limit required.')
        if order_by not in ('average_placement','rate_difference'):
            raise ValueError('Unsupported equipment ranking order.')
        base = self.summary(champion, (equipped,) if equipped else ())
        if base.sample_count < minimum:
            return ()
        rows=[]
        for item in sorted(set(allowed)):
            if item == equipped:
                continue
            summary = self.summary(champion, (equipped,item) if equipped else (item,))
            if summary.sample_count >= minimum:
                rows.append(BuildResult(item,summary,base.sample_count,base))
        return tuple(sorted(rows,key=lambda row:_order(row,order_by))[:limit])

    def carriers(self,item,allowed,minimum=3,limit=5,order_by='average_placement'):
        """Rank actual holders from item postings; each champion/board counts once."""
        if type(minimum) is not int or minimum<1 or type(limit) is not int or limit<1:
            raise ValueError('Positive support and result limit required.')
        if order_by not in ('average_placement','top4_rate','sample_count'):
            raise ValueError('Unsupported carrier ranking order.')
        ids=self.item_postings.get(item,frozenset())
        groups={}
        boards=set()
        allowed=set(allowed)
        for position in ids:
            record=self.records[position]
            boards.add((record.match_id,record.placement))
            if record.champion in allowed:
                groups.setdefault(record.champion,set()).add(position)
        rows=[]
        for champion,positions in groups.items():
            summary=_summary(self.records,positions)
            if summary.sample_count>=minimum:
                rows.append(BuildResult(champion,summary,len(boards)))
        return tuple(sorted(rows,key=lambda row:_order(row,order_by))[:limit])


class ScanChampionEngine:
    """Independent full scan for same-champion, same-copy equipment verification."""

    def __init__(self, records):
        self.records=tuple(records)

    def select(self, champion, items=()):
        required = set(items)
        return frozenset(i for i,record in enumerate(self.records) if record.champion == champion
                         and any(all(item in loadout for item in required) for loadout in record.loadouts))

    def summary(self, champion, items=()):
        bins=[0]*8
        required=set(items)
        for record in self.records:
            if record.champion==champion and any(all(x in group for x in required) for group in record.loadouts):
                bins[record.placement-1]+=1
        return PlacementSummary(sum(bins),sum(bins[:4]),sum((i+1)*n for i,n in enumerate(bins)),tuple(bins))

    def recommend(self, champion, allowed, equipped=None, minimum=10, limit=5, order_by='average_placement'):
        if type(minimum) is not int or minimum<1 or type(limit) is not int or limit<1:
            raise ValueError('Positive support and result limit required.')
        if order_by not in ('average_placement','rate_difference'):
            raise ValueError('Unsupported equipment ranking order.')
        base=self.summary(champion,(equipped,) if equipped else ())
        if base.sample_count < minimum:
            return ()
        rows=[]
        for item in set(allowed):
            if item==equipped:
                continue
            value=self.summary(champion,(item,equipped) if equipped else (item,))
            if value.sample_count>=minimum:
                rows.append(BuildResult(item,value,base.sample_count,base))
        if order_by=='average_placement':
            key=lambda row:(Fraction(row.summary.placement_sum,row.summary.sample_count),
                            -row.summary.sample_count,row.identifier)
        else:
            reference=Fraction(base.top4_count,base.sample_count)
            key=lambda row:(reference-Fraction(row.summary.top4_count,row.summary.sample_count),
                            -row.summary.sample_count,row.identifier)
        rows.sort(key=key)
        return tuple(rows[:limit])

    def carriers(self,item,allowed,minimum=3,limit=5,order_by='average_placement'):
        """Independent full scan for the artifact-to-holder query."""
        if type(minimum) is not int or minimum<1 or type(limit) is not int or limit<1:
            raise ValueError('Positive support and result limit required.')
        if order_by not in ('average_placement','top4_rate','sample_count'):
            raise ValueError('Unsupported carrier ranking order.')
        groups,boards={},set()
        allowed=set(allowed)
        for record in self.records:
            if any(item in loadout for loadout in record.loadouts):
                boards.add((record.match_id,record.placement))
                if record.champion in allowed:
                    groups.setdefault(record.champion,[0]*8)[record.placement-1]+=1
        rows=[]
        for champion,bins in groups.items():
            if sum(bins)>=minimum:
                value=PlacementSummary(sum(bins),sum(bins[:4]),sum((i+1)*n for i,n in enumerate(bins)),tuple(bins))
                rows.append(BuildResult(champion,value,len(boards)))
        if order_by=='average_placement':
            key=lambda row:(Fraction(row.summary.placement_sum,row.summary.sample_count),-row.summary.sample_count,row.identifier)
        elif order_by=='top4_rate':
            key=lambda row:(-Fraction(row.summary.top4_count,row.summary.sample_count),-row.summary.sample_count,row.identifier)
        else:
            key=lambda row:(-row.summary.sample_count,row.identifier)
        rows.sort(key=key)
        return tuple(rows[:limit])
