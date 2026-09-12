from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.risk.classifier import AdRiskClassifier


def main() -> int:
    parser = argparse.ArgumentParser(description="Classify A1 advertisement text risk.")
    parser.add_argument("--text", help="Text to classify. If omitted, stdin is used.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    args = parser.parse_args()

    text = args.text if args.text is not None else sys.stdin.read()
    result = AdRiskClassifier().classify(text).to_dict()
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
