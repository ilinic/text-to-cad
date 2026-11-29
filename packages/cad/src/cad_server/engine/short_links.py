"""Persistent, non-authorizing aliases for existing CAD references.

The normal browser session is required to follow an alias. The index is in the
installation's state folder; it does not track geometry or assign new identities.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from urllib.parse import quote

from cad.engine.ids import is_id
from cad.engine.refs import parse

_ALIAS = re.compile(r"[A-Za-z0-9_-]{8,43}")


def _file(alias: str) -> str:
    # Hex filenames preserve case-sensitive aliases on Windows.
    return "reference-links/" + alias.encode("ascii").hex() + ".json"


def _payload(ident: str, ref: str) -> bytes:
    if not isinstance(ident, str) or not is_id(ident) or not isinstance(ref, str) or not 0 < len(ref) <= 2048:
        raise ValueError("invalid CAD reference")
    if any(ord(c) < 32 or ord(c) == 127 for c in ref):
        raise ValueError("invalid CAD reference")
    _, selectors = parse("#" + ref)
    if len(selectors) != 1:
        raise ValueError("a link names exactly one object")
    return json.dumps([ident, ref], ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def issue(folder, ident: str, ref: str) -> str:
    payload = _payload(ident, ref)
    digest = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode("ascii").rstrip("=")
    for length in range(8, len(digest) + 1):
        alias = digest[:length]
        path = _file(alias)
        found = folder.read(path)
        if found == payload:
            return alias
        if found is None and (folder.create(path, payload) or folder.read(path) == payload):
            return alias
    raise ValueError("CAD reference alias collision")


def lookup(folder, alias: str) -> tuple[str, str] | None:
    if not _ALIAS.fullmatch(alias):
        return None
    data = folder.read(_file(alias))
    if data is None:
        return None
    try:
        ident, ref = json.loads(data)
        if _payload(ident, ref) != data:
            return None
        return ident, ref
    except (TypeError, ValueError):
        return None


def target(folder, alias: str) -> str | None:
    found = lookup(folder, alias)
    return f"/{found[0]}#select={quote(found[1], safe='')}" if found else None


def links(ident: str, refs: list[str], origin: str) -> list[dict[str, str]]:
    from .registry import current

    if not isinstance(refs, list) or len(refs) > 128:
        raise ValueError("at most 128 references per request")
    registry = current()
    if registry is None:
        return []
    return [{"ref": ref, "url": f"{origin.rstrip('/')}/r/{issue(registry.state, ident, ref)}"}
            for ref in refs]
