#!/usr/bin/env python3
"""Downloads a Tranco list and saves its top domains for make_tranco_bundle.py.

Usage: download_tranco.py [--date YYYY-MM-DD]

Without --date, uses the latest list. Writes OUT_DIR/tranco.csv (rank,domain)
and OUT_DIR/list_id.txt with the list ID to cite. Needs the `tranco` package.
"""

import argparse
import csv
from pathlib import Path

from tranco import Tranco

OUT_DIR = Path("/home/avadhoot/dtp-test/tranco")
# More than the bundle uses, so domains without a website can be replaced by
# the next ones.
DOWNLOAD_COUNT = 1000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="list date, YYYY-MM-DD (default: latest)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tranco = Tranco(cache=True, cache_dir=str(OUT_DIR / "cache"))
    lst = tranco.list(date=args.date) if args.date else tranco.list()
    domains = lst.top(DOWNLOAD_COUNT)

    with open(OUT_DIR / "tranco.csv", "w", newline="") as f:
        csv.writer(f).writerows(enumerate(domains, start=1))
    (OUT_DIR / "list_id.txt").write_text(
        f"list_id={lst.list_id}\n"
        f"date={args.date or 'latest'}\n"
        f"url=https://tranco-list.eu/list/{lst.list_id}\n"
    )
    print(f"Tranco list {lst.list_id}: top {len(domains)} written to {OUT_DIR / 'tranco.csv'}")
    for rank, domain in enumerate(domains[:10], start=1):
        print(f"{rank:4} {domain}")


if __name__ == "__main__":
    main()
