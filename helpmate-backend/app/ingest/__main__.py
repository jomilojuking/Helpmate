from __future__ import annotations

import argparse
import sys

from ..config import Settings
from .pipeline import run_ingest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.ingest",
        description="Fetch the pages in sources.json and rebuild the knowledge base cache.",
    )
    parser.add_argument("--only", metavar="URL", help="re-ingest just this source URL")
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    print(f"Ingesting from {settings.sources_path} -> {settings.cache_path}\n")
    results = run_ingest(settings, only=args.only)

    for r in results:
        note = f"  ({r.error})" if r.error else ""
        print(f"{r.status:10} {r.entries:3} entries  {r.url}{note}")

    failed = [r for r in results if r.status == "failed"]
    print(f"\n{len(results) - len(failed)}/{len(results)} sources usable.")
    if failed:
        print("Failed sources have no entries yet. Check the URL, your network, or add a fallback_file.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
