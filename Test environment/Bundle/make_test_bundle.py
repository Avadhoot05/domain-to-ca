#!/usr/bin/env python3
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Creates a signed DomainTrustPolicy bundle for manual testing.

Usage: make_test_bundle.py > dtp-test.policies.json

Writes the bundle to BUNDLE_PATH and prints the matching policies.json. Reuses
signing.key next to this script if present. Never use this key outside testing.
"""

import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROTOTYPE_DIR = "/home/avadhoot/Desktop/Thesis/mozilla-source/chromium-custom-verifier-macos/policy"
BUNDLE_PATH = Path("/home/avadhoot/dtp-test/bundle.json")
GENERATION = 12

sys.path.insert(0, PROTOTYPE_DIR)

from CFG01_signed_bundle import sign_bundle  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)

BUNDLE_PATH.parent.mkdir(parents=True, exist_ok=True)
key_path = Path(__file__).resolve().parent / "signing.key"
if not key_path.exists():
    key_path.write_bytes(Ed25519PrivateKey.generate().private_bytes_raw())
    key_path.chmod(0o600)
key = Ed25519PrivateKey.from_private_bytes(key_path.read_bytes())

now = datetime.now(timezone.utc)
fmt = "%Y-%m-%dT%H:%M:%SZ"
bundle = {
    "schema_version": 1,
    "generation": GENERATION,
    "environment": "dev",
    "valid_from": (now - timedelta(days=1)).strftime(fmt),
    "valid_until": (now + timedelta(days=365)).strftime(fmt),
    "authorities": [
        {
            "id": "test-root",
            "spki_sha256": "c2bc05636541c61ab51608df1b2f09618b87b6fb5a6e1871dc0e9f93f28795a9",
            "kind": "private_ca",
            "dns_scopes": ["thesis.test"],
        },
        {
            "id": "isrg-root-x2",
            "spki_sha256": "762195c225586ee6c0237456e2107dc54f1efc21f61a792ebd515913cce68332",
            "kind": "public_ca",
            "dns_scopes": ["se.cs.tu-dresden.de"],
        },
        {
            "id": "isrg-root-x1",
            "spki_sha256": "0b9fa5a59eed715c26c1020c711b4f6ec42d58b0015e14337a39dad301c5afc3",
            "kind": "public_ca",
            "dns_scopes": ["se.cs.tu-dresden.de"],
        },
        {
            "id": "mkcert-root",
            "spki_sha256": "85ef81c5d3d96779663f66787c0584c0fb67557f107b70ef4dcee730f15d28bf",
            "kind": "private_ca",
            "dns_scopes": ["se.cs.tu-dresden.de"],
        }, 
         {
            "id": "ye1",
            "kind": "ancestor_intermediate",
            "spki_sha256": "6ebcefb4210b088654a38b03fea3d7d1c711b4fb1ddc363a45f9b1a4e53da01e",
            "dns_scopes": ["se.cs.tu-dresden.de"]
        },
        {
            "id": "root-ye",
            "kind": "ancestor_intermediate",
            "spki_sha256": "b0292ae545978e0fbb98abbd94c861605e5b18bb32ed523f50d5b7b5c71d47bc",
            "dns_scopes": ["se.cs.tu-dresden.de"]
        },
        {
            "id": "fake-int",
            "spki_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
            "dns_scopes": ["se.cs.tu-dresden.de"]
        }
    ],
    "rules": [
        {
            "id": "parent",
            "dns_scope": "thesis.test",
            "mode": "audit",
            "allowed_authorities": ["test-root"]
        },
        {
            "id": "app",
            "dns_scope": "app.thesis.test",
            "include_subdomains": False,
            "mode": "enforce",
            "allowed_authorities": ["test-root"]
        },
        {
            "id": "api",
            "dns_scope": "api.thesis.test",
            "mode": "enforce",
            "allowed_authorities": ["test-root"]
        },
        {
            "id": "system_engg",
            "dns_scope": "se.cs.tu-dresden.de",
            "include_subdomains": True,
            "mode": "enforce",
            "allowed_authorities": ["mkcert-root"],
        }
    ],
    "revocations": [],
    "delegations": [],
}
BUNDLE_PATH.write_text(json.dumps(sign_bundle(bundle, key, "test-key"), indent=2))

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
                    "Generation": GENERATION,
                }
            }
        },
        indent=2,
    )
)