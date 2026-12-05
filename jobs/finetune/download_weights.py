"""Download a public model weight file in ranges and verify its SHA-256."""

from __future__ import annotations

import argparse
import hashlib
import math
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    parts = args.output.parent / (args.output.name + ".parts")
    parts.mkdir(exist_ok=True)
    chunk_size = math.ceil(args.size / args.workers)

    def fetch(index: int) -> Path:
        start = index * chunk_size
        end = min(args.size - 1, start + chunk_size - 1)
        expected = end - start + 1
        path = parts / f"{index:03d}.part"
        for attempt in range(12):
            current = path.stat().st_size if path.exists() else 0
            if current == expected:
                break
            if current > expected:
                raise RuntimeError(f"Chunk {index} exceeds expected size")
            segment = parts / f"{index:03d}.segment"
            result = subprocess.run(
                ["curl.exe", "--silent", "--show-error", "--fail", "--location",
                 "--connect-timeout", "30", "--speed-limit", "32768", "--speed-time", "45",
                 "--max-time", "300", "--range", f"{start + current}-{end}",
                 "--output", str(segment), args.url],
                check=False, capture_output=True, text=True,
            )
            if segment.exists() and segment.stat().st_size:
                if current + segment.stat().st_size > expected:
                    raise RuntimeError(f"Chunk {index} returned too many bytes")
                with path.open("ab") as destination, segment.open("rb") as source:
                    shutil.copyfileobj(source, destination)
                segment.unlink()
            if path.exists() and path.stat().st_size == expected:
                break
            print(f"chunk {index + 1}: retry {attempt + 1} ({result.stderr.strip()})", flush=True)
        if not path.exists() or path.stat().st_size != expected:
            raise RuntimeError(f"Chunk {index} did not complete")
        print(f"chunk {index + 1}/{args.workers} complete", flush=True)
        return path

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        paths = list(pool.map(fetch, range(args.workers)))
    digest = hashlib.sha256()
    with args.output.open("wb") as destination:
        for path in paths:
            with path.open("rb") as source:
                while block := source.read(8 * 1024 * 1024):
                    destination.write(block)
                    digest.update(block)
    if digest.hexdigest() != args.sha256:
        args.output.unlink()
        raise RuntimeError("Downloaded model SHA-256 mismatch")
    print(f"Verified {args.output} ({args.size} bytes)", flush=True)


if __name__ == "__main__":
    main()
