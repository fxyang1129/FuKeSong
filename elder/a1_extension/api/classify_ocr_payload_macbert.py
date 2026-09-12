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
    parser = argparse.ArgumentParser(description="Classify an OCR/ASR/chat JSON payload with A1 MacBERT models.")
    parser.add_argument("--models-dir", required=True)
    parser.add_argument("--deps-path", help="Optional Python dependency target dir.")
    parser.add_argument("--input-json", help="Path to upstream JSON. If omitted, JSON is read from stdin.")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()

    if args.deps_path:
        os.environ["A1_PYTHON_DEPS"] = args.deps_path
        if args.deps_path not in sys.path:
            sys.path.insert(0, args.deps_path)

    raw = Path(args.input_json).read_text(encoding="utf-8-sig") if args.input_json else sys.stdin.read()
    payload = json.loads(raw)

    from backend.risk.adapter import classify_upstream_response_with_macbert

    result = classify_upstream_response_with_macbert(payload, args.models_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
