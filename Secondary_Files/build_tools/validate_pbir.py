"""Validate every PBIR JSON file against the `$schema` it references (schemas cached in Secondary_Files/sandbox/schemas).

    python -m src.validate_pbir
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urldefrag, urlparse

from jsonschema import Draft7Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

from .build_pbip import PBI
from .paths import SECONDARY

CACHE = SECONDARY / "sandbox" / "schemas"


def fetch(uri: str) -> dict:
    """Schema from the cache, downloaded on first use (Microsoft's public schema host only)."""
    url = urldefrag(uri)[0]
    u = urlparse(url)
    assert u.hostname == "developer.microsoft.com", url
    f = CACHE / Path(u.path.lstrip("/"))
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=30) as r:
            f.write_bytes(r.read())
    return json.loads(f.read_text(encoding="utf-8-sig"))


def validate() -> list[str]:
    """List of 'file: path: message' problems (empty = valid)."""
    reg = Registry(retrieve=lambda uri: Resource.from_contents(fetch(uri), default_specification=DRAFT7))
    out = []
    files = [p for p in PBI.rglob("*") if p.suffix in (".json", ".pbir", ".pbip", ".pbism") or p.name == ".platform"]
    for p in files:
        if ".pbi" in p.parts:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if "$schema" not in d:
            continue
        v = Draft7Validator(fetch(d["$schema"]), registry=reg)
        for e in v.iter_errors(d):
            while e.context:                                        # most specific cause of an anyOf/oneOf failure
                e = min(e.context, key=lambda x: (-len(list(x.absolute_path)), len(x.message)))
            out.append(f"{p.relative_to(PBI)}: {'/'.join(map(str, e.absolute_path))}: {e.message[:200]}")
    return out


if __name__ == "__main__":
    probs = validate()
    print("\n".join(probs) or "all PBIR files are valid")
    sys.exit(bool(probs))
