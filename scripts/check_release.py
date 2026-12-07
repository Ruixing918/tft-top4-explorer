"""Verify a local real snapshot, pytest, and all three UI modes without API access.

Run from the repository root after installing requirements.txt and
requirements-dev.txt. This optional hand-in check writes results locally only.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "data/local/snapshot")
    parser.add_argument("--output", type=Path, default=ROOT / "output/release/check.json")
    parser.add_argument("--skip-tests", action="store_true", help="Only when pytest has already passed for this exact source")
    args = parser.parse_args()
    result = {"status": "running", "python": sys.version.split()[0]}
    if not args.skip_tests:
        checked = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT,
                                 capture_output=True, text=True, timeout=180)
        print(checked.stdout)
        if checked.returncode:
            print(checked.stderr, file=sys.stderr)
            return checked.returncode
        result["pytest"] = checked.stdout.strip()

    # Scope these guards to this verification process, not the machine or server.
    os.environ.pop("RIOT_API_KEY", None)
    os.environ["TFT_SNAPSHOT_DIR"] = str(args.snapshot.resolve())
    os.environ["TFT_UI_LANG"] = "en"

    def offline_only(*args, **kwargs):
        raise AssertionError("Unexpected network access in offline release verification")

    socket.create_connection = offline_only
    socket.socket.connect = offline_only
    from tft_explorer import config
    config.get_api_key = offline_only
    from tft_explorer.evaluation import verify_analysis
    from tft_explorer.snapshot import load_snapshot
    from streamlit.testing.v1 import AppTest

    dataset = load_snapshot(args.snapshot)
    result["analysis"] = verify_analysis(dataset)
    result["views"] = {}
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
    for mode in ("rank", "detail", "compare"):
        if mode != "rank":
            app.radio(key="mode").set_value(mode).run()
        if app.exception or app.error:
            raise AssertionError(f"Interface view failed: {mode}")
        expected_boards = f"{len(dataset.records):,}"
        if not any(metric.label == "Player boards" and metric.value == expected_boards for metric in app.metric):
            raise AssertionError(f"Incorrect dataset shown in {mode}")
        result["views"][mode] = "passed"
    result.update(status="passed", network_connections="disabled", api_key_lookup="disabled")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Offline analysis and all three real-data views passed.")
    print("Local verification report: " + str(args.output.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
