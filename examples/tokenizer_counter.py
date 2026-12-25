"""Example user supplied local tokenizer command.

RebillGraph appends the transcript path as the final argument. This example
counts whitespace separated words in the file and prints one whole number.
It is a word counter for interface proof only, not a provider tokenizer.
Replace it with your own trusted local tokenizer if you need exact counts.
"""

import sys
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("usage: tokenizer_counter.py TRANSCRIPT", file=sys.stderr)
        return 2
    text = Path(sys.argv[-1]).read_text(encoding="utf-8", errors="replace")
    print(len(text.split()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
