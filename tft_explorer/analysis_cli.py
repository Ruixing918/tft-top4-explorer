"""Offline command-line exploration and eval entry points for the analysis engine."""

import json
from pathlib import Path

from .analysis import AnalysisEngine, FeatureKey, KINDS, Query, SORT_ORDERS
from .snapshot import load_snapshot
from .storage import write_json_atomic


ANALYSIS_COMMANDS = {"rank", "detail", "query", "compare", "features", "verify-analysis", "benchmark"}


def register_analysis_commands(commands):
    """Register four exploration operations plus source-ID search and evaluation."""
    for name in sorted(ANALYSIS_COMMANDS):
        parser = commands.add_parser(name, help=f"Offline analysis: {name}")
        parser.add_argument("--snapshot", type=Path, default=Path("data/local/snapshot"))
        default_output = Path(f"output/analysis/{name}.json") if name in ("verify-analysis", "benchmark") else None
        parser.add_argument("--output", type=Path, default=default_output, help="Optional local JSON output")
        if name in ("rank", "detail", "query", "compare"):
            parser.add_argument("--trait", action="append", default=[], help="Require this activated trait ID; repeat for AND")
            parser.add_argument("--item", action="append", default=[], help="Require this item ID; repeat for AND")
        if name in ("rank", "detail", "compare", "features"):
            parser.add_argument("--kind", choices=KINDS, required=True)
        if name in ("detail", "compare"):
            parser.add_argument("--id", dest="identifier", required=True, help="Exact source feature ID")
        if name == "rank":
            parser.add_argument("--min-samples", type=int, default=30)
            parser.add_argument("--top", type=int, default=20)
            parser.add_argument("--order-by", choices=SORT_ORDERS, default="top4_rate")
        if name == "features":
            parser.add_argument("--contains", default="", help="Case-insensitive substring of source ID")
        if name == "benchmark":
            parser.add_argument("--repeats", type=int, default=5)
            parser.add_argument("--sizes", nargs="+", type=int)


def run_analysis_command(args) -> int:
    """Load only a real snapshot; a missing dataset never falls back to fake data."""
    try:
        dataset = load_snapshot(args.snapshot)
    except FileNotFoundError:
        raise ValueError("Real snapshot not found. Import the private data package or collect and freeze real data first.") from None
    if args.command == "verify-analysis":
        from .evaluation import verify_analysis

        result = verify_analysis(dataset)
    elif args.command == "benchmark":
        from .evaluation import benchmark

        result = benchmark(dataset.records, sizes=args.sizes, repeats=args.repeats)
        result["records_sha256"] = dataset.manifest["records_sha256"]
    else:
        engine = AnalysisEngine(dataset.records)
        query = Query(tuple(getattr(args, "trait", [])), tuple(getattr(args, "item", [])))
        context = {"traits": list(query.traits), "items": list(query.items)}
        if args.command == "rank":
            rows = engine.rank(args.kind, within=query, min_samples=args.min_samples, limit=args.top, order_by=args.order_by)
            result = {"filters": context, "order_by": args.order_by, "min_samples": args.min_samples,
                      "cohort_size": len(engine.select(query)), "rows": [row.to_dict() for row in rows]}
        elif args.command == "detail":
            result = {"filters": context, **engine.detail(FeatureKey(args.kind, args.identifier), query).to_dict()}
        elif args.command == "query":
            result = {"filters": context, "total_snapshot_records": len(dataset.records), **engine.summary(query).to_dict()}
        elif args.command == "compare":
            result = {"filters": context, **engine.compare(FeatureKey(args.kind, args.identifier), query).to_dict()}
        else:
            result = {"kind": args.kind, "identifiers": [key.identifier for key in engine.search(args.kind, args.contains)]}
    if args.output:
        write_json_atomic(args.output, result)
        print("Saved offline analysis to " + str(args.output))
        if args.command == "verify-analysis":
            print("Index/scan verification: " + result["status"])
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
