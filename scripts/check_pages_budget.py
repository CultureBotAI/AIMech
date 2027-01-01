"""Check the unpacked Pages staging directory immediately before upload."""

import argparse
from pathlib import Path

# For the measured baseline and headroom see README.md, "Pages size limits".
MAX_FILES = 2_500
MAX_BYTES = 80_000_000


def measure(site: Path, *, max_files=MAX_FILES, max_bytes=MAX_BYTES) -> tuple[int, int]:
    if not site.is_dir() or site.is_symlink():
        raise ValueError(f"Expected a staged site directory at {site}")
    count = size = 0
    for path in site.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Cannot count a linked Pages asset: {path}")
        if path.is_file():
            count += 1
            size += path.stat().st_size

    if count > max_files or size > max_bytes:
        raise ValueError(
            f"Pages budget exceeded: {count:,} files (limit {max_files:,}), "
            f"{size:,} bytes (limit {max_bytes:,})"
        )
    return count, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    args = parser.parse_args()
    try:
        count, size = measure(args.site)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Pages: {count:,}/{MAX_FILES:,} files, {size:,}/{MAX_BYTES:,} bytes")


if __name__ == "__main__":
    main()
