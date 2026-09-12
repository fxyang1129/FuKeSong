from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def main() -> int:
    parser = argparse.ArgumentParser(description="Classify text with trained MacBERT A1 models.")
    parser.add_argument("--models-dir", required=True)
    parser.add_argument("--deps-path", help="Optional Python dependency target dir.")
    parser.add_argument("--text")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()
    if args.deps_path:
        os.environ["A1_PYTHON_DEPS"] = args.deps_path
        if args.deps_path not in sys.path:
            sys.path.insert(0, args.deps_path)
    from backend.risk.macbert_classifier import MacBertRiskPipeline

    text = args.text if args.text is not None else sys.stdin.read()
    result = MacBertRiskPipeline(args.models_dir).classify(text)
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
