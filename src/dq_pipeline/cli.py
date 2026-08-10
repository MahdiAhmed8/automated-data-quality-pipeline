from __future__ import annotations

import argparse
import json

from .pipeline import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the automated data-quality pipeline")
    parser.add_argument("command", nargs="?", default="run", choices=["run"])
    parser.add_argument("--config", default="config/pipeline.json")
    parser.add_argument("--allow-quality-failures", action="store_true")
    args = parser.parse_args()
    result = run_pipeline(args.config)
    print(json.dumps({"status": result.status, **result.report["metrics"]}, indent=2))
    return 0 if result.status == "success" or args.allow_quality_failures else 1


if __name__ == "__main__":
    raise SystemExit(main())

