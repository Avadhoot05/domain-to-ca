#!/usr/bin/env python3
"""Turns DomainTrustPolicy logs from a Tranco run into a results table.

Usage:
  tranco_results.py LOG... [--anchors-out anchors.json] > results.md

Reads the rules from the Tranco bundle, then every `verify` line of those
rules in the given MOZ_LOG files. Prints one Markdown row per site and a
summary. --anchors-out writes {domain: [root spki, ...]} for
make_tranco_bundle.py --mode allowed; use it on the discover run's logs.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BUNDLE_PATH = Path("/home/avadhoot/dtp-test/tranco/bundle.json")
VERIFY = re.compile(
    r"verify host=(?P<host>\S+) rule=(?P<rule>\S+) mode=(?P<mode>\S+) "
    r"scope=(?P<scope>\S+) anchor=(?P<anchor>\S+) outcome=(?P<outcome>\S+)"
)
OUTCOMES = ["allowed", "violation", "blocked", "not-checked"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("logs", nargs="+", help="MOZ_LOG files of one run")
    parser.add_argument("--anchors-out", help="write the roots seen per domain")
    args = parser.parse_args()

    bundle = json.loads(BUNDLE_PATH.read_text())
    rules = {rule["id"]: rule["dns_scope"] for rule in bundle["rules"]}
    modes = {rule["mode"] for rule in bundle["rules"]}

    hosts = defaultdict(set)
    anchors = defaultdict(set)
    outcomes = defaultdict(Counter)
    for log in args.logs:
        for line in Path(log).read_text(errors="replace").splitlines():
            match = VERIFY.search(line)
            if not match or match["rule"] not in rules:
                continue
            domain = rules[match["rule"]]
            hosts[domain].add(match["host"])
            outcomes[domain][match["outcome"]] += 1
            if match["anchor"] != "none":
                anchors[domain].add(match["anchor"])

    print(f"Bundle generation {bundle['generation']}, rule mode {', '.join(sorted(modes))}\n")
    print("| Rank | Domain | Hosts | Roots | " + " | ".join(OUTCOMES) + " |")
    print("|---|---|---|---|" + "---|" * len(OUTCOMES))
    for rule, domain in rules.items():
        rank = int(rule[1:4])
        roots = ", ".join(spki[:8] for spki in sorted(anchors[domain])) or "-"
        seen = ", ".join(sorted(hosts[domain])) or "no TLS connection logged"
        counts = " | ".join(str(outcomes[domain][o]) for o in OUTCOMES)
        print(f"| {rank} | {domain} | {seen} | {roots} | {counts} |")

    logged = [d for d in rules.values() if outcomes[d]]
    print("\nSummary:")
    print(f"- domains with rules: {len(rules)}")
    print(f"- domains with at least one verify line: {len(logged)}")
    print(f"- domains with more than one host: {sum(len(hosts[d]) > 1 for d in logged)}")
    print(f"- domains with more than one root: {sum(len(anchors[d]) > 1 for d in logged)}")
    print(f"- distinct roots: {len(set().union(*anchors.values()) if anchors else set())}")
    for outcome in OUTCOMES:
        domains = sum(outcomes[d][outcome] > 0 for d in logged)
        print(f"- domains with at least one {outcome}: {domains}")

    if args.anchors_out:
        found = {d: sorted(a) for d, a in anchors.items() if a}
        Path(args.anchors_out).write_text(json.dumps(found, indent=2))
        print(f"\nwrote roots of {len(found)} domains to {args.anchors_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
