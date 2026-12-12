"""Project a private, staged synthetic EVE file using the reviewed jq filter."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys


def sibling(name):
    spec = importlib.util.spec_from_file_location(
        name,
        Path(__file__).with_name(f"{name}.py"),
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


common = sibling("audit_common")
file_reader = sibling("audit_file")
FILTER = Path(__file__).resolve().parents[1] / "files/deception/eve-summary.jq"
MAX_SOURCE = 10 * 1024 * 1024


def summarize(path: Path) -> dict:
    data = file_reader.read_bounded(path, max_bytes=MAX_SOURCE, private=True)
    text = data.decode("utf-8")
    status, output = common.run_fixed(
        ("/usr/bin/jq", "-n", "-e", "-f", str(FILTER)),
        timeout=15,
        max_bytes=4096,
        input_text=text,
    )
    if status != "ok":
        raise ValueError("projection refused or unavailable")
    return json.loads(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    args = parser.parse_args()
    try:
        common.emit(summarize(args.source))
    except (OSError, ValueError, UnicodeError):
        print("REFUSED: invalid or unavailable staged EVE evidence", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
