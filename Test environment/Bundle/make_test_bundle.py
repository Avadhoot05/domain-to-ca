#!/usr/bin/env python3
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Creates a signed DomainTrustPolicy bundle for manual testing.

Usage: make_test_bundle.py <prototype policy dir> <output dir> <generation>

Reuses <output dir>/signing.key if present. Never use this key outside testing.
"""

import base64
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

prototype_dir, output_dir, generation = sys.argv[1:4]
sys.path.insert(0, prototype_dir)

from CFG01_signed_bundle import sign_bundle  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)

output = Path(output_dir)
output.mkdir(parents=True, exist_ok=True)
key_path = output / "signing.key"
if not key_path.exists():
    key_path.write_bytes(Ed25519PrivateKey.generate().private_bytes_raw())
    key_path.chmod(0o600)
key = Ed25519PrivateKey.from_private_bytes(key_path.read_bytes())

now = datetime.now(timezone.utc)
fmt = "%Y-%m-%dT%H:%M:%SZ"
bundle = {
    "schema_version": 1,
    "generation": int(generation),
    "environment": "dev",
    "valid_from": (now - timedelta(days=1)).strftime(fmt),
    "valid_until": (now + timedelta(days=365)).strftime(fmt),
    "authorities": [
        {
            "id": "test-root",
            "spki_sha256": "c2bc05636541c61ab51608df1b2f09618b87b6fb5a6e1871dc0e9f93f28795a9",
            "kind": "private_ca",
            "dns_scopes": ["app.thesis.test"],
        }
    ],
    "rules": [
        {
            "id": "thesis",
            "dns_scope": "app.thesis.test",
            "mode": "enforce",
            "allowed_authorities": ["test-root"],
        }
    ],
    "revocations": [],
    "delegations": [],
}
bundle_path = output / "bundle.json"
bundle_path.write_text(json.dumps(sign_bundle(bundle, key, "test-key"), indent=2))

public_key = base64.b64encode(key.public_key().public_bytes_raw()).decode()
print(
    json.dumps(
        {
            "policies": {
                "DomainTrustPolicy": {
                    "Require": True,
                    "PublicKey": public_key,
                    "Path": str(bundle_path.resolve()),
                    "SchemaVersion": 1,
                    "Generation": int(generation),
                }
            }
        },
        indent=2,
    )
)
