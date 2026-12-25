"""Generate public visual proof assets from synthetic data only.

Writes accessible SVG charts, an architecture diagram and a terminal demo
transcript under docs/assets. No external assets, no scripts, no real
transcripts. Run: python3 benchmarks/generate_visual_proof.py
"""

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "benchmarks"))
from large_context import run as large_run  # noqa: E402
from rebillgraph import profile_transcript, render_human  # noqa: E402

ASSETS = ROOT / "docs" / "assets"


def bar_chart(title, rows, unit):
    width, row_h, label_w = 760, 44, 250
    height = 90 + row_h * len(rows)
    max_value = max([value for _, value in rows] + [1])
    description = title + ". " + "; ".join(
        "%s %s %s" % (label, format(value, ","), unit)
        for label, value in rows) + "."
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="chart-title chart-desc">' % (width, height, width, height),
        '<title id="chart-title">%s</title>' % html.escape(title),
        '<desc id="chart-desc">%s</desc>' % html.escape(description),
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="38" font-family="sans-serif" font-size="20" font-weight="bold" fill="#111827">%s</text>' % html.escape(title),
        '<text x="24" y="62" font-family="sans-serif" font-size="13" fill="#4b5563">Synthetic corpus. Estimated tokens. Repeated context is evidence to inspect, not automatic waste.</text>',
    ]
    for index, (label, value) in enumerate(rows):
        y = 84 + index * row_h
        bar_w = int((width - label_w - 130) * value / max_value)
        parts.append('<text x="24" y="%d" font-family="sans-serif" font-size="14" fill="#111827">%s</text>' % (y + 18, html.escape(label)))
        parts.append('<rect x="%d" y="%d" width="%d" height="24" rx="4" fill="#2563eb"/>' % (label_w, y, max(bar_w, 2)))
        parts.append('<text x="%d" y="%d" font-family="sans-serif" font-size="14" fill="#111827">%s %s</text>' % (
            label_w + bar_w + 10, y + 18, format(value, ","), unit))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def architecture_svg():
    boxes = [
        ("Transcript file", "JSONL, messages JSON,\nCursor style, plain text"),
        ("Adapters", "Normalise turns\nand reported usage"),
        ("Segment graph", "Hash repeats, near\nduplicates, categories"),
        ("Analysis", "Files, skills, MCP,\ncache, compaction"),
        ("Reports", "Human, JSON, HTML,\nSARIF, compare, doctor"),
    ]
    width, height = 980, 240
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="arch-title arch-desc">' % (width, height, width, height),
        '<title id="arch-title">RebillGraph architecture: local transcript to reports, no network</title>',
        '<desc id="arch-desc">Transcript file flows through adapters, the segment graph and analysis to local human, JSON, HTML, SARIF, compare and doctor reports. No account, no telemetry and no prompt upload.</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="38" font-family="sans-serif" font-size="20" font-weight="bold" fill="#111827">RebillGraph architecture, local only</text>',
    ]
    x = 24
    for index, (title, body) in enumerate(boxes):
        parts.append('<rect x="%d" y="80" width="168" height="104" rx="10" fill="#eff6ff" stroke="#2563eb"/>' % x)
        parts.append('<text x="%d" y="112" font-family="sans-serif" font-size="16" font-weight="bold" fill="#111827">%s</text>' % (x + 14, html.escape(title)))
        for line_index, line in enumerate(body.split("\n")):
            parts.append('<text x="%d" y="%d" font-family="sans-serif" font-size="13" fill="#374151">%s</text>' % (
                x + 14, 138 + line_index * 20, html.escape(line)))
        if index < len(boxes) - 1:
            parts.append('<text x="%d" y="140" font-family="sans-serif" font-size="22" fill="#2563eb">-&gt;</text>' % (x + 170))
        x += 192
    parts.append('<text x="24" y="218" font-family="sans-serif" font-size="13" fill="#4b5563">No account. No telemetry. No prompt upload. Previews redacted and truncated.</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    result = large_run(20000)
    analysis = result["analysis"]
    rows = [
        ("Rebilled repeated context", result["measured_rebilled_estimated_tokens"]),
        ("Duplicate instructions", analysis["duplicate_instruction_rebilled"]),
        ("Skill overhead signal", analysis["skill_estimated_tokens"]),
        ("MCP schema signal", analysis["mcp_schema_estimated_tokens"]),
    ]
    (ASSETS / "large-context-proof.svg").write_text(
        bar_chart("Large synthetic transcript, 20,000 turns", rows, "tokens"), encoding="utf-8")
    experiment = result["controlled_experiment"]
    rows2 = [
        ("Before digest", experiment["rebilled_before"]),
        ("After digest", experiment["rebilled_after"]),
    ]
    (ASSETS / "controlled-experiment.svg").write_text(
        bar_chart("Controlled synthetic experiment, rebilled tokens", rows2, "tokens"), encoding="utf-8")
    (ASSETS / "architecture.svg").write_text(architecture_svg(), encoding="utf-8")
    report = profile_transcript(ROOT / "examples" / "synthetic-transcript.jsonl")
    demo = "$ rebill profile examples/synthetic-transcript.jsonl\n" + render_human(report)
    (ASSETS / "terminal-demo.txt").write_text(demo, encoding="utf-8")
    summary = {
        "turns": result["turns"],
        "profile_seconds": result["profile_seconds"],
        "exact_match": result["rebilled_exact_match"],
        "assets": ["large-context-proof.svg", "controlled-experiment.svg",
                   "architecture.svg", "terminal-demo.txt"],
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    main()
