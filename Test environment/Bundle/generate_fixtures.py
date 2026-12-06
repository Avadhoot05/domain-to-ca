#!/usr/bin/env python3
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""Regenerates DomainTrustFixtures.h using the prototype's own signer.

Usage: generate_fixtures.py <path to chromium-custom-verifier-macos/policy> \
    <path to tests/gtest/DomainTrustFixtures.h>
"""

import base64
import calendar
import copy
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])

from CFG01_signed_bundle import canonicalize_bundle, sign_bundle  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)

SIGNING_KEY = Ed25519PrivateKey.from_private_bytes(b"\x11" * 32)
OTHER_KEY = Ed25519PrivateKey.from_private_bytes(b"\x22" * 32)
ECDSA_KEY = ec.derive_private_key(0x33, ec.SECP256R1())
P384_KEY = ec.derive_private_key(0x44, ec.SECP384R1())
SPKI_A = "aa" * 32
SPKI_B = "BB" * 32


def public_key_b64(key):
    spki = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return base64.b64encode(spki).decode()


def base_bundle(generation=1):
    return {
        "schema_version": 1,
        "generation": generation,
        "environment": "dev",
        "valid_from": "2026-01-01T00:00:00Z",
        "valid_until": "2027-01-01T00:00:00Z",
        "authorities": [
            {
                "id": "root-a",
                "spki_sha256": SPKI_A,
                "kind": "private_ca",
                "dns_scopes": ["example.com"],
            },
            {
                "id": "root-b",
                "spki_sha256": SPKI_B,
                "kind": "enterprise_ca",
                "dns_scopes": ["example.com"],
            },
        ],
        "rules": [
            {
                "id": "apex",
                "dns_scope": "example.com",
                "mode": "enforce",
                "allowed_authorities": ["root-a"],
            },
            {
                "id": "dev",
                "dns_scope": "dev.example.com",
                "mode": "audit",
                "allowed_authorities": ["root-b"],
            },
            {
                "id": "exact",
                "dns_scope": "exact.example.com",
                "include_subdomains": False,
                "mode": "enforce",
                "allowed_authorities": ["root-b"],
            },
        ],
        "revocations": [],
        "delegations": [],
    }


def signed(bundle, key=SIGNING_KEY):
    return sign_bundle(bundle, key, "test-key")


def ecdsa_signed(bundle):
    signature = ECDSA_KEY.sign(canonicalize_bundle(bundle), ec.ECDSA(hashes.SHA256()))
    return {
        **bundle,
        "signatures": [
            {
                "key_id": "test-ecdsa-key",
                "algorithm": "ecdsa-p256-sha256",
                "signature": base64.b64encode(signature).decode(),
            }
        ],
    }


def dumps(bundle):
    return json.dumps(bundle, ensure_ascii=False)


version2 = base_bundle(1)
version2["schema_version"] = 2

unresolved = base_bundle(1)
unresolved["rules"][0]["allowed_authorities"] = ["missing"]

unknown_member = base_bundle(1)
unknown_member["rules"][0]["failure_mode"] = "fail_closed"

junk_first = signed(base_bundle(1))
junk_first["signatures"].insert(
    0,
    {
        "key_id": "junk",
        "algorithm": "ed25519",
        "signature": base64.b64encode(b"\0" * 64).decode(),
    },
)

reordered = copy.deepcopy(signed(base_bundle(1)))
reordered_text = json.dumps(
    dict(reversed(list(reordered.items()))), ensure_ascii=False, indent=2
)

escapes = base_bundle(1)
escapes["revocations"] = [
    {
        "id": "stale",
        "target_type": "leaf_certificate",
        "issuer": "MDMxCzAJBgNVBAYTAlVTMRYwFAYDVQQKEw1MZXQncyBFbmNyeXB0MQwwCgYDVQQDEwNZRTE=",
        "serial": "BYGmv2T3DkqleRvLQoWm3m61",
        "reason": 'café "q" \\ / \b\f\n\r\t \u0001 \u007f   \U0001f600',
    }
]
escapes["zé"] = "after z in byte order"
escapes["Z"] = "before lowercase"

fixtures = {
    "kGen1": dumps(signed(base_bundle(1))),
    "kGen2": dumps(signed(base_bundle(2))),
    "kWrongKey": dumps(signed(base_bundle(1), OTHER_KEY)),
    "kVersion2": dumps(signed(version2)),
    "kUnresolved": dumps(signed(unresolved)),
    "kUnknownMember": dumps(signed(unknown_member)),
    "kJunkSignatureFirst": dumps(junk_first),
    "kReordered": reordered_text,
    "kEscapes": dumps(signed(escapes)),
    "kEscapesCanonical": canonicalize_bundle(escapes).decode("utf-8"),
    "kUnsigned": dumps({**base_bundle(1), "signatures": []}),
    "kEcdsaGen1": dumps(ecdsa_signed(base_bundle(1))),
}

lines = [
    "/* This Source Code Form is subject to the terms of the Mozilla Public",
    " * License, v. 2.0. If a copy of the MPL was not distributed with this",
    " * file, You can obtain one at http://mozilla.org/MPL/2.0/. */",
    "",
    "// Generated by generate_fixtures.py. Do not edit.",
    "",
    "#ifndef mozilla_psm_DomainTrustFixtures_h",
    "#define mozilla_psm_DomainTrustFixtures_h",
    "",
    "#include <stdint.h>",
    "",
    "namespace domain_trust_fixtures {",
    "",
    f'constexpr const char* kPublicKey = "{public_key_b64(SIGNING_KEY)}";',
    f'constexpr const char* kOtherPublicKey = "{public_key_b64(OTHER_KEY)}";',
    f'constexpr const char* kEcdsaPublicKey = "{public_key_b64(ECDSA_KEY)}";',
    f'constexpr const char* kP384PublicKey = "{public_key_b64(P384_KEY)}";',
    "constexpr const char* kRawEd25519PublicKey = "
    f'"{base64.b64encode(SIGNING_KEY.public_key().public_bytes_raw()).decode()}";',
    "constexpr int64_t kNow = "
    f"{calendar.timegm(time.strptime('2026-06-01', '%Y-%m-%d'))};",
    "constexpr int64_t kAfterExpiry = "
    f"{calendar.timegm(time.strptime('2027-01-02', '%Y-%m-%d'))};",
    "constexpr int64_t kBeforeValid = "
    f"{calendar.timegm(time.strptime('2025-12-31', '%Y-%m-%d'))};",
    "",
]
for name, text in fixtures.items():
    lines.append(f'constexpr const char* {name} = R"JSON({text})JSON";')
    lines.append("")
lines += ["}  // namespace domain_trust_fixtures", "", "#endif", ""]
Path(sys.argv[2]).write_text(
    "\n".join(lines), encoding="utf-8"
)
