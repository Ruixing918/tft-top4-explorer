"""Player workflows: rankings, standard champion builds, and artifact carriers."""

import hashlib
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from .analysis import AnalysisEngine, FeatureKey
from .builds import ChampionEngine
from .catalog import FeatureCatalog
from .snapshot import load_snapshot
from .taxonomy import GameTaxonomy
from .unit_snapshot import load_units
from .ui_text import translate


ROOT=Path(__file__).resolve().parent.parent
CSS='''<style>
.block-container {max-width:1250px;padding-top:3.5rem;padding-bottom:2rem;}
section[data-testid="stSidebar"] {border-right:1px solid #243247;}
h1 {letter-spacing:-.04em;font-size:2.1rem!important;}
h2,h3 {letter-spacing:-.02em;}
.intro {color:#A9B8CC;line-height:1.8;font-size:.95rem;max-width:900px;margin:.35rem 0;}
.purpose {color:#D1DFEB;margin:.6rem 0 1.1rem;line-height:1.8;}
.side-brand {font-size:1.35rem;font-weight:800;margin-bottom:1.5rem;}
.side-brand span {color:#35D4B4;}
[data-testid="stAppDeployButton"] {display:none;}
[data-testid="stDataFrame"] {border:1px solid #26354B;border-radius:8px;overflow:hidden;}
@media(max-width:640px) {.block-container{padding-left:1rem;padding-right:1rem;}h1{font-size:1.75rem!important;}}
</style>'''


def snapshot_signature(path):
    """Hash all four input files so stale cached equipment cannot survive edits."""
    digest=hashlib.sha256()
    for name in ('manifest.json','records.jsonl','unit_manifest.json','units.jsonl'):
        digest.update(name.encode())
        digest.update((Path(path)/name).read_bytes())
    return digest.hexdigest()


@st.cache_resource(show_spinner=False,max_entries=2)
def load_resources(path,content_signature,behavior_version):
    """Reuse only verified board and per-champion equipment indexes."""
    if len(content_signature)!=64 or behavior_version!=3:
        raise ValueError('Invalid cache signature.')
    dataset=load_snapshot(Path(path))
    units,manifest=load_units(Path(path),dataset)
    return dataset,AnalysisEngine(dataset.records),ChampionEngine(units),manifest


def _starting(key,default):
    return st.session_state.get('_translated_defaults',{}).get(key,default)


def _choice(widget,label,options,*,key,index=0,**kwargs):
    options=list(options)
    default=options[index] if index is not None and options else None
    value=_starting(key,default)
    selected=options.index(value) if value in options else index
    return widget(label,options,index=selected,key=key,**kwargs)


def _table(rows,text,*,differences=None,mark_small=False,change_help=None):
    values=[{
        text('position'):i,text('feature'):name,text('sample_n'):summary.sample_count,
        text('top4'):summary.top4_rate*100,text('average'):summary.average_placement,
    } for i,(name,summary) in enumerate(rows,1)]
    for i,(_,summary) in enumerate(rows):
        if differences is not None:
            values[i][text('rate_change')]=None if differences[i] is None else differences[i]*100
        if mark_small:
            values[i][text('sample_status')]=text('small_sample') if summary.sample_count<10 else ''
    frame=pd.DataFrame(values)
    st.dataframe(frame,hide_index=True,use_container_width=True,column_config={
        text('position'):st.column_config.NumberColumn(format='%d',width='small'),
        text('sample_n'):st.column_config.NumberColumn(format='%d'),
        text('top4'):st.column_config.NumberColumn(format='%.1f%%'),
        text('average'):st.column_config.NumberColumn(format='%.2f'),
        text('rate_change'):st.column_config.NumberColumn(format='%+.1f',help=change_help),
    })


def _rank_page(engine,builds,catalog,taxonomy,language,text):
    st.subheader(text('rank'))
    category=_choice(st.radio,text('dimension'),['champion','trait','ordinary','artifact'],
                     format_func=text,horizontal=True,key='rank_category')
    controls=st.columns([2,1])
    order=_choice(controls[0].selectbox,text('sort'),['top4_rate','average_placement','sample_count'],
                  format_func=text,key='rank_order')
    minimum=controls[1].number_input(text('minimum'),min_value=1,value=_starting('rank_min_samples',30),step=10,key='rank_min_samples')
    search=st.text_input(text('search'),value=_starting('rank_search',''),key='rank_search').strip().casefold()
    if category=='champion':
        values=builds.rank_champions(catalog.champions,minimum=int(minimum),order=order)
        rows=[(catalog.champion_name(row.identifier,language),row.summary) for row in values
              if search in catalog.champion_name(row.identifier,language).casefold() or search in row.identifier.casefold()]
    else:
        kind='trait' if category=='trait' else 'item'
        allowed=taxonomy.traits if category=='trait' else taxonomy.items(category)
        values=engine.rank(kind,min_samples=int(minimum),order_by=order,limit=None)
        rows=[(catalog.name(row.feature,language),row.summary) for row in values
              if row.feature.identifier in allowed and catalog.matches(row.feature,search)]
    if rows:
        _table(rows,text)
    else:
        st.info(text('no_rows'))


def _build_page(builds,catalog,taxonomy,language,text):
    st.subheader(text('builds'))
    champions=sorted(set(builds.champions()) & catalog.champions.keys(),
                     key=lambda value:(catalog.champion_name(value,language),value))
    champion=_choice(st.selectbox,text('choose_champion'),champions,index=None,key='build_champion',
                      placeholder=text('champion_placeholder'),format_func=lambda value:catalog.champion_name(value,language))
    if champion is None:
        return
    options=[None]+sorted(taxonomy.ordinary,key=lambda value:catalog.name(FeatureKey('item',value),language))
    equipped=_choice(st.selectbox,text('equipped'),options,key='build_equipped',
                     format_func=lambda value:text('none') if value is None else catalog.name(FeatureKey('item',value),language))
    controls=st.columns([2,1])
    order=_choice(controls[0].selectbox,text('sort'),['average_placement','rate_difference'],
                  format_func=text,key='build_order')
    small=controls[1].checkbox(text('show_small'),value=_starting('build_small',False),key='build_small')
    minimum=5 if small else 10
    rows=builds.recommend(champion,taxonomy.ordinary,equipped,minimum=minimum,order_by=order)
    fallback=bool(equipped and not rows)
    if fallback:
        rows=builds.recommend(champion,taxonomy.ordinary-{equipped},minimum=minimum,order_by=order)
        if rows:
            st.info(text('pair_insufficient'))
    st.markdown('#### '+text('single_reference' if fallback else ('paired' if equipped else 'recommended')))
    if rows:
        description={
            'champion':catalog.champion_name(champion,language),
            'rate':f'{rows[0].baseline.top4_rate*100:.1f}%',
        }
        if equipped and not fallback:
            description['item']=catalog.name(FeatureKey('item',equipped),language)
        change_help=text('change_help_equipped' if equipped and not fallback else 'change_help_champion').format(**description)
        _table([(catalog.name(FeatureKey('item',row.identifier),language),row.summary) for row in rows],text,
               differences=[row.rate_difference for row in rows],
               mark_small=any(row.summary.sample_count<10 for row in rows),change_help=change_help)
    else:
        st.info(text('both_insufficient') if fallback else text('group_insufficient'))


def _artifact_page(builds,catalog,taxonomy,language,text):
    st.subheader(text('artifacts'))
    choices=sorted(taxonomy.artifacts,key=lambda item:catalog.name(FeatureKey('item',item),language))
    artifact=_choice(st.selectbox,text('choose_artifact'),choices,index=None,key='artifact_item',
                     placeholder=text('artifact_placeholder'),
                     format_func=lambda item:catalog.name(FeatureKey('item',item),language))
    if artifact is None:
        return
    controls=st.columns([2,1])
    order=_choice(controls[0].selectbox,text('sort'),['average_placement','top4_rate','sample_count'],
                  format_func=text,key='artifact_order')
    minimum=controls[1].number_input(text('minimum'),min_value=1,value=_starting('artifact_min_samples',3),
                                      step=1,key='artifact_min_samples')
    rows=builds.carriers(artifact,catalog.champions,minimum=int(minimum),order_by=order)
    st.markdown('#### '+text('carrier_results'))
    if rows:
        _table([(catalog.champion_name(row.identifier,language),row.summary) for row in rows],text,
               mark_small=any(row.summary.sample_count<10 for row in rows))
    else:
        st.info(text('no_carriers'))


def main():
    st.set_page_config(page_title='TFT Top-4 Explorer',page_icon='♟',layout='wide',
                       menu_items={'Get help':None,'Report a Bug':None,'About':None})
    st.markdown(CSS,unsafe_allow_html=True)
    st.sidebar.markdown('<div class="side-brand">TFT <span>Top-4</span></div>',unsafe_allow_html=True)
    language=st.sidebar.selectbox('Language / 语言',['zh','en'],
                                  index=1 if os.environ.get('TFT_UI_LANG')=='en' else 0,
                                  format_func=lambda value:'简体中文' if value=='zh' else 'English',key='ui_language')
    if st.session_state.get('_last_language') not in (None,language):
        st.session_state['_translated_defaults']={key:st.session_state[key] for key in st.session_state
                                                 if not key.startswith('_') and key!='ui_language'}
    st.session_state['_last_language']=language
    text=lambda key:translate(language,key)
    mode=_choice(st.sidebar.radio,text('navigate'),['rank','builds','artifacts'],format_func=text,key='mode')
    with st.sidebar.expander(text('import')):
        folder=st.text_input(text('folder'),value=_starting('snapshot_folder',os.environ.get('TFT_SNAPSHOT_DIR','data/local/snapshot')),key='snapshot_folder')
    st.title('TFT Top-4 Explorer')
    for key,css in (('intro_game','intro'),('intro_rules','intro'),('intro_purpose','purpose')):
        st.markdown(f'<p class="{css}">{text(key)}</p>',unsafe_allow_html=True)
    path=Path(folder).expanduser()
    if not path.is_absolute():
        path=ROOT/path
    try:
        signature=snapshot_signature(path)
        with st.spinner(text('loading')):
            _,engine,builds,_=load_resources(str(path.resolve()),signature,3)
        catalog=FeatureCatalog.from_file(ROOT/'data/catalog/features.json')
        taxonomy=GameTaxonomy.from_file(ROOT/'data/catalog/classification.json')
    except (OSError,ValueError,KeyError,TypeError):
        st.error(text('missing') if not (path/'units.jsonl').is_file() else text('invalid'))
        return
    st.divider()
    if mode=='rank':
        _rank_page(engine,builds,catalog,taxonomy,language,text)
    elif mode=='builds':
        _build_page(builds,catalog,taxonomy,language,text)
    else:
        _artifact_page(builds,catalog,taxonomy,language,text)
