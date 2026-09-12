from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sys
import warnings
from backend.risk.hashing_model import HashingA1Model

warnings.warn(
    "classify_with_model.py 是早期 hashing 基线入口,已被 MacBERT 取代。建议用 classify_macbert.py。",
    DeprecationWarning,
    stacklevel=2,
)
print("# WARNING: hashing baseline 已 deprecated,优先使用 classify_macbert.py", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="[DEPRECATED] Classify text with the legacy hashing baseline model.")
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--text")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()
    text = args.text if args.text is not None else sys.stdin.read()
    result = HashingA1Model(args.model_dir).classify(text)
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
