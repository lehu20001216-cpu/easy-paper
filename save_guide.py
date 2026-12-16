"""Save a draft (PDF or text) as a new guide revision without overwriting prior versions."""

import argparse
from pathlib import Path


def save_guide(draft, target):
    """Copy draft bytes to target, using exclusive binary creation ('xb').

    If target already exists, increments to <stem>-r2<suffix>, <stem>-r3<suffix>, ...
    so existing reading guides and reader annotations are never overwritten.
    """
    content = Path(draft).read_bytes()
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    revision = 1
    while True:
        candidate = (
            target
            if revision == 1
            else target.with_name(f"{target.stem}-r{revision}{target.suffix}")
        )
        try:
            with candidate.open("xb") as stream:
                stream.write(content)
            return candidate
        except FileExistsError:
            revision += 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft")
    parser.add_argument("target")
    args = parser.parse_args()
    print(save_guide(args.draft, args.target))
