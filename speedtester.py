#!/usr/bin/env python3
"""Offline local disk read speed tester.

By default, the script looks for files named 00 through 30 in the current
directory. You can also pass one or more file paths explicitly.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


SUFFIXES = {
    "K": 1024,
    "M": 1024**2,
    "G": 1024**3,
}


def parse_size(value: str) -> int:
    text = value.strip().upper()
    if not text:
        raise argparse.ArgumentTypeError("size cannot be empty")

    if text[-1] in SUFFIXES:
        number = text[:-1]
        try:
            return int(float(number) * SUFFIXES[text[-1]])
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid size: {value}") from exc

    try:
        return int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid size: {value}") from exc


def human_bytes(value: float) -> str:
    units = ["B", "KiB", "MiB", "GiB", "TiB"]
    size = float(value)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TiB"


def detect_default_files() -> list[Path]:
    candidates = []
    for base in (Path.cwd(), Path(__file__).resolve().parent):
        parts = [base / f"{index:02d}" for index in range(31)]
        existing = [path for path in parts if path.is_file()]
        if existing:
            return existing
        if base not in candidates:
            candidates.append(base)

    searched = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(
        "could not find default files 00 through 30 in: " + searched
    )


def resolve_files(raw_paths: list[str]) -> list[Path]:
    if not raw_paths:
        return detect_default_files()

    files = []
    for raw_path in raw_paths:
        path = Path(raw_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"not a file: {path}")
        files.append(path)
    return files


def read_file(path: Path, block_size: int) -> tuple[int, float]:
    total = 0
    start = time.perf_counter()
    with path.open("rb", buffering=0) as handle:
        while True:
            chunk = handle.read(block_size)
            if not chunk:
                break
            total += len(chunk)
    elapsed = time.perf_counter() - start
    return total, elapsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Benchmark sequential local file read speed."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Files to read. Defaults to local files named 00 through 30.",
    )
    parser.add_argument(
        "--block-size",
        default="8M",
        type=parse_size,
        help="Read chunk size in bytes or with K/M/G suffix. Default: 8M",
    )
    parser.add_argument(
        "--passes",
        default=1,
        type=int,
        help="Number of full read passes to run. Default: 1",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.passes < 1:
        parser.error("--passes must be at least 1")
    if args.block_size < 1:
        parser.error("--block-size must be at least 1 byte")

    try:
        files = resolve_files(args.files)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    grand_total_bytes = 0
    grand_total_seconds = 0.0

    print(f"Files: {len(files)}")
    print(f"Block size: {human_bytes(args.block_size)}")
    print(f"Passes: {args.passes}")
    print()

    for pass_index in range(1, args.passes + 1):
        print(f"Pass {pass_index}/{args.passes}")
        pass_bytes = 0
        pass_seconds = 0.0

        for path in files:
            total_bytes, elapsed = read_file(path, args.block_size)
            speed = total_bytes / elapsed if elapsed > 0 else 0.0
            pass_bytes += total_bytes
            pass_seconds += elapsed
            print(
                f"  {path.name}: {human_bytes(total_bytes)} in {elapsed:.2f}s"
                f"  ({human_bytes(speed)}/s)"
            )

        pass_speed = pass_bytes / pass_seconds if pass_seconds > 0 else 0.0
        print(
            f"  pass total: {human_bytes(pass_bytes)} in {pass_seconds:.2f}s"
            f"  ({human_bytes(pass_speed)}/s)"
        )
        print()

        grand_total_bytes += pass_bytes
        grand_total_seconds += pass_seconds

    average_speed = (
        grand_total_bytes / grand_total_seconds if grand_total_seconds > 0 else 0.0
    )
    print("Summary")
    print(f"  total read: {human_bytes(grand_total_bytes)}")
    print(f"  total time: {grand_total_seconds:.2f}s")
    print(f"  average speed: {human_bytes(average_speed)}/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
