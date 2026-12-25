"""Adapter SDK and safe opt-in transcript discovery.

An adapter turns one parsed record (a dict) into zero or more normalised
turns: dicts with at least ``role`` and ``text``, optionally ``usage``.
Adapters run locally, must not make network calls, and must treat record
content as untrusted text. Registering an adapter never reads any file by
itself. Discovery only lists file metadata inside a directory the user
explicitly names. It never scans home directories on its own and never
reads transcript content.
"""

import os
from pathlib import Path

_REGISTRY = {}
TRANSCRIPT_SUFFIXES = {".jsonl", ".json", ".txt", ".log", ".md"}


def register_adapter(name, adapter):
    """Register a custom adapter callable under a stable name."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("adapter name must be a non-empty string")
    if not callable(adapter):
        raise ValueError("adapter must be callable")
    _REGISTRY[name.strip().lower()] = adapter
    return name.strip().lower()


def get_adapter(name):
    try:
        return _REGISTRY[name.strip().lower()]
    except (KeyError, AttributeError):
        raise ValueError("unknown adapter: %s" % (name,)) from None


def list_adapters():
    return sorted(_REGISTRY)


def run_adapter(name, record):
    """Run a registered adapter and validate its output shape."""
    if not isinstance(record, dict):
        raise ValueError("adapter input record must be a dict")
    turns = get_adapter(name)(record)
    if turns is None:
        return []
    validated = []
    for turn in turns:
        if not isinstance(turn, dict) or "role" not in turn or "text" not in turn:
            raise ValueError("adapter turns must be dicts with role and text")
        validated.append({
            "role": str(turn["role"]),
            "text": str(turn["text"]),
            "usage": turn.get("usage") if isinstance(turn.get("usage"), dict) else None,
        })
    return validated


def discover_transcripts(directory, max_depth=3, limit=200):
    """List likely transcript files under an explicitly named directory.

    Metadata only: path, size and suffix. Content is never read. Symlinked
    directories are not followed, so discovery stays inside the named tree.
    """
    root = Path(directory)
    if not root.is_dir():
        raise ValueError("discovery directory not found: %s" % (directory,))
    if (isinstance(max_depth, bool) or not isinstance(max_depth, int)
            or isinstance(limit, bool) or not isinstance(limit, int)
            or max_depth < 0 or limit < 1):
        raise ValueError("max_depth must be at least 0 and limit at least 1")
    found = []
    root_resolved = root.resolve()
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        depth = len(current_path.resolve().relative_to(root_resolved).parts) if current_path.resolve() != root_resolved else 0
        if depth >= max_depth:
            dirnames[:] = []
        dirnames[:] = sorted(d for d in dirnames if not (current_path / d).is_symlink())
        for filename in sorted(filenames):
            path = current_path / filename
            if path.suffix.lower() not in TRANSCRIPT_SUFFIXES or path.is_symlink():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if len(found) >= limit:
                # One more candidate exists beyond the limit, so the
                # result really is truncated. Reaching the limit on
                # the final candidate is not truncation.
                return {
                    "directory": str(root),
                    "candidates": found,
                    "truncated": True,
                    "privacy": "metadata only, content not read, directory explicitly named by the user",
                }
            found.append({
                "path": str(path),
                "name": filename,
                "suffix": path.suffix.lower(),
                "bytes": size,
            })
    return {
        "directory": str(root),
        "candidates": found,
        "truncated": False,
        "privacy": "metadata only, content not read, directory explicitly named by the user",
    }
