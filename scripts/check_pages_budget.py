"""Check the unpacked Pages staging directory immediately before upload."""

import argparse
import stat
from pathlib import Path

# For the measured baseline and headroom see README.md, "Pages size limits".
MAX_FILES = 2_500
MAX_BYTES = 80_000_000


def _link_target(link: Path, root: Path, pending=frozenset()) -> Path:
    """Check each hop, including paths that leave the site and point back in."""
    if link in pending:
        raise ValueError(f"Pages link loop at {link}")
    target = link.readlink()
    current = link.parent
    if target.is_absolute():
        if not target.is_relative_to(root):
            raise ValueError(f"Pages link outside the site: {link}")
        current = root
        target = target.relative_to(root)
    for part in target.parts:
        if part == "..":
            if current == root:
                raise ValueError(f"Pages link outside the site: {link}")
            current = current.parent
        else:
            current = current / part
            if current.is_symlink():
                current = _link_target(current, root, pending | {link})
    return current


def _asset_sizes(directory: Path, root: Path, ancestors=frozenset()):
    """Mirror upload-pages-artifact v3 exclusions and count aliases by archive name."""
    if directory in ancestors:
        raise ValueError(f"Pages directory loop at {directory}")
    for path in directory.iterdir():
        if path.name in {".git", ".github"}:
            continue
        target = _link_target(path, root) if path.is_symlink() else path
        try:
            info = path.stat()
        except (FileNotFoundError, NotADirectoryError) as exc:
            raise ValueError(f"Missing asset or broken Pages link: {path}") from exc
        if stat.S_ISDIR(info.st_mode):
            yield from _asset_sizes(target, root, ancestors | {directory})
        elif stat.S_ISREG(info.st_mode):
            yield info.st_size


def measure(site: Path, *, max_files=MAX_FILES, max_bytes=MAX_BYTES) -> tuple[int, int]:
    if not site.is_dir() or site.is_symlink():
        raise ValueError(f"Expected a staged site directory at {site}")
    root = site.resolve(strict=True)
    count = size = 0
    for asset_size in _asset_sizes(root, root):
        count += 1
        size += asset_size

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
