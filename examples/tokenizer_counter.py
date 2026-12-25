"""Example user supplied local tokenizer command.

RebillGraph appends the transcript path as the final argument. This example
counts whitespace separated words in the file and prints one whole number.
It is a word counter for interface proof only, not a provider tokenizer.
Replace it with your own trusted local tokenizer if you need exact counts.

The transcript path must stay inside the current working directory. Run
RebillGraph from the directory that holds the transcript, so a crafted
path cannot make this example read files elsewhere on disk.
"""

import os
import sys
from pathlib import Path


def confined_path(raw):
    """Resolve raw and require it to stay inside the working directory."""
    root = os.path.realpath(os.getcwd())
    candidate = os.path.realpath(os.path.join(root, raw))
    if candidate != root and not candidate.startswith(root + os.sep):
        raise ValueError("path escapes the working directory: " + raw)
    return Path(candidate)


def main():
    if len(sys.argv) < 2:
        print("usage: tokenizer_counter.py TRANSCRIPT", file=sys.stderr)
        return 2
    try:
        path = confined_path(sys.argv[-1])
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8", errors="replace")
    print(len(text.split()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
