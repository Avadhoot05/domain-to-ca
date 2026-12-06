#!/usr/bin/env python3
"""Creates a signed DomainTrustPolicy bundle with one rule per Tranco domain.

Usage:
  make_tranco_bundle.py --tranco top-1m.csv --mode discover --generation N
  make_tranco_bundle.py --tranco top-1m.csv --mode allowed --anchors anchors.json --generation N
  make_tranco_bundle.py --tranco top-1m.csv --mode blocked --generation N

Modes:
  discover  audit rules allowing only fake-ca, to log every site's real root
  allowed   enforce rules allowing the roots found by tranco_results.py
  blocked   enforce rules allowing only fake-ca

Writes the bundle to BUNDLE_PATH and the site URLs to URLS_PATH, and prints
the matching policies.json. Uses the signing.key of ../Bundle, so the PublicKey
stays the same; never creates a key. Does not touch ~/dtp-test/bundle.json.
"""

import argparse
import base64
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROTOTYPE_DIR = "/home/avadhoot/Desktop/Thesis/mozilla-source/chromium-custom-verifier-macos/policy"
BUNDLE_PATH = Path("/home/avadhoot/dtp-test/tranco/bundle.json")
URLS_PATH = Path("/home/avadhoot/dtp-test/tranco/urls.txt")
KEY_PATH = Path(__file__).resolve().parent.parent / "Bundle" / "signing.key"
FAKE_CA_SPKI = "0" * 64
DOMAIN_COUNT = 10

sys.path.insert(0, PROTOTYPE_DIR)

from CFG01_signed_bundle import sign_bundle  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)


def read_tranco(path, top):
    """Returns [(rank, domain)] for the first `top` rows of a Tranco CSV."""
    sites = []
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if len(row) < 2:
                continue
            sites.append((int(row[0]), row[1].strip().lower().rstrip(".")))
            if len(sites) == top:
                break
    return sites


def rule_id(rank, domain):
    return f"t{rank:03d}-{domain}"


def fake_ca_bundle(sites, mode):
    authorities = [
        {
            "id": "fake-ca",
            "spki_sha256": FAKE_CA_SPKI,
            "kind": "public_ca",
            "dns_scopes": [domain for _, domain in sites],
        }
    ]
    rules = [
        {
            "id": rule_id(rank, domain),
            "dns_scope": domain,
            "include_subdomains": True,
            "mode": mode,
            "allowed_authorities": ["fake-ca"],
        }
        for rank, domain in sites
    ]
    return authorities, rules


def allowed_bundle(sites, anchors):
    """anchors: {domain: [spki hex, ...]} as written by tranco_results.py."""
    scopes_by_spki = {}
    for _, domain in sites:
        for spki in anchors.get(domain, []):
            scopes_by_spki.setdefault(spki, []).append(domain)
    authorities = [
        {
            "id": f"root-{spki[:8]}",
            "spki_sha256": spki,
            "kind": "public_ca",
            "dns_scopes": scopes,
        }
        for spki, scopes in sorted(scopes_by_spki.items())
    ]
    rules = []
    for rank, domain in sites:
        roots = anchors.get(domain)
        if not roots:
            print(f"no root found, no rule: {rank} {domain}", file=sys.stderr)
            continue
        rules.append(
            {
                "id": rule_id(rank, domain),
                "dns_scope": domain,
                "include_subdomains": True,
                "mode": "enforce",
                "allowed_authorities": [f"root-{spki[:8]}" for spki in roots],
            }
        )
    return authorities, rules


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tranco", required=True, help="Tranco list CSV (rank,domain)")
    parser.add_argument("--top", type=int, default=DOMAIN_COUNT)
    parser.add_argument("--mode", required=True, choices=["discover", "allowed", "blocked"])
    parser.add_argument("--anchors", help="anchors.json from tranco_results.py (allowed mode)")
    parser.add_argument("--generation", type=int, required=True)
    args = parser.parse_args()

    if not KEY_PATH.exists():
        sys.exit(f"missing {KEY_PATH}; run Bundle/make_test_bundle.py once first")
    key = Ed25519PrivateKey.from_private_bytes(KEY_PATH.read_bytes())

    sites = read_tranco(args.tranco, args.top)
    if args.mode == "discover":
        authorities, rules = fake_ca_bundle(sites, "audit")
    elif args.mode == "blocked":
        authorities, rules = fake_ca_bundle(sites, "enforce")
    else:
        if not args.anchors:
            sys.exit("--mode allowed needs --anchors")
        authorities, rules = allowed_bundle(sites, json.loads(Path(args.anchors).read_text()))

    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    bundle = {
        "schema_version": 1,
        "generation": args.generation,
        "environment": "dev",
        "valid_from": (now - timedelta(days=1)).strftime(fmt),
        "valid_until": (now + timedelta(days=365)).strftime(fmt),
        "authorities": authorities,
        "rules": rules,
        "revocations": [],
        "delegations": [],
    }
    BUNDLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BUNDLE_PATH.write_text(json.dumps(sign_bundle(bundle, key, "test-key"), indent=2))
    URLS_PATH.write_text("".join(f"https://{domain}/\n" for _, domain in sites))

    public_key = base64.b64encode(
        key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    ).decode()
    print(
        json.dumps(
            {
                "policies": {
                    "DomainTrustPolicy": {
                        "Require": True,
                        "PublicKey": public_key,
                        "Path": str(BUNDLE_PATH),
                        "SchemaVersion": 1,
                        "Generation": args.generation,
                    }
                }
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
