"""RebillGraph: local profiler for coding agent context rebilling."""

from .core import aggregate_billing, build_harness_pack, build_recommendations, check_budget, compare_reports, compare_transcripts, compare_verdict, doctor_transcript, load_input, normalize_record, normalize_usage, profile_transcript, redact_text, render_annotations, render_compare_human, render_doctor_human, render_flame, render_html, render_human, render_sarif, run_user_tokenizer, segment_hash, token_estimate_confidence, validate_price_config, validate_suppression_config, validate_user_token_counts

__version__ = "0.9.0"
__all__ = ["aggregate_billing", "build_harness_pack", "build_recommendations", "check_budget", "compare_reports", "compare_transcripts", "compare_verdict", "doctor_transcript", "load_input", "normalize_usage", "normalize_record", "profile_transcript", "redact_text", "render_annotations", "render_compare_human", "render_doctor_human", "render_flame", "render_html", "render_human", "render_sarif", "run_user_tokenizer", "segment_hash", "token_estimate_confidence", "validate_price_config", "validate_suppression_config", "validate_user_token_counts", "__version__", "build_analysis", "discover_transcripts", "get_adapter", "list_adapters", "register_adapter", "run_adapter", "COMPARE_SCHEMA", "DOCTOR_SCHEMA", "PROFILE_SCHEMA", "get_schema", "validate_against_schema", "validate_output"]

from .adapters import discover_transcripts, get_adapter, list_adapters, register_adapter, run_adapter
from .analysis import build_analysis
from .schemas import COMPARE_SCHEMA, DOCTOR_SCHEMA, PROFILE_SCHEMA, get_schema, validate_against_schema, validate_output
