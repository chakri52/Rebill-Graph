"""Library API example. Run from repository root with PYTHONPATH=src.

Synthetic example only. Alpha API, pin a version in downstream code.
"""
from pathlib import Path

from rebillgraph import (
    check_budget,
    compare_transcripts,
    doctor_transcript,
    get_schema,
    profile_transcript,
    render_doctor_human,
    render_human,
    validate_output,
)

report = profile_transcript(Path("examples/synthetic-transcript.jsonl"))
print(render_human(report))
billing = report["billing"]
print("Billing buckets:", {key: billing[key] for key in (
    "uncached_input_tokens", "cache_read_tokens", "cache_write_tokens",
    "total_input_tokens", "output_tokens", "reasoning_tokens")})
print("Profile schema errors:", validate_output(report, "profile"))
print("Schema title:", get_schema("profile")["title"])
print(check_budget(report, max_rebilled_share=0.30))

doctor = doctor_transcript(Path("examples/synthetic-transcript.jsonl"))
print(render_doctor_human(doctor))
print("Doctor schema errors:", validate_output(doctor, "doctor"))

compare = compare_transcripts(
    Path("examples/synthetic-transcript.jsonl"),
    Path("examples/synthetic-transcript-after.jsonl"),
)
print("Compare verdict:", compare["verdict"]["status"])
print("Compare schema errors:", validate_output(compare, "compare"))
