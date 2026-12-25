"""Versioned JSON schemas for RebillGraph profile and compare output.

The schemas describe the alpha 0.9 output contract. A small standard
library validator is included so downstream users and tests can check
output without adding a runtime dependency. The validator supports the
JSON Schema subset used by these two schemas: local references, types,
required fields, properties, additional properties, items, enums,
constants, numeric bounds, string length and pattern, minimum items and
anyOf. It is not a general replacement for a full JSON Schema library.
"""

import re


def _obj(properties, required=None, additional=False):
    return {
        "type": "object",
        "properties": properties,
        "required": list(required if required is not None else properties),
        "additionalProperties": additional,
    }


def _arr(items, min_items=None):
    schema = {"type": "array", "items": items}
    if min_items is not None:
        schema["minItems"] = min_items
    return schema


def _ref(name):
    return {"$ref": "#/$defs/" + name}


_NONNEG_INT = {"type": "integer", "minimum": 0}
_NUMBER = {"type": "number"}
_SHARE = {"type": "number", "minimum": 0, "maximum": 1}
_STRING = {"type": "string"}
_NULLABLE_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}

_DEFS = {
    "nonnegative_integer": _NONNEG_INT,
    "share": _SHARE,
    "evidence": _obj({
        "metric": _STRING,
        "value": _NUMBER,
        "threshold": _NUMBER,
    }),
    "recommendation": _obj({
        "id": _STRING,
        "priority": {"enum": ["low", "medium", "high"]},
        "title": _STRING,
        "action": _STRING,
        "evidence": _ref("evidence"),
        "estimated_tokens_addressable": _NONNEG_INT,
        "caution": _STRING,
        "verify": _STRING,
    }),
    "harness_item": _obj({
        "id": _STRING,
        "harness": {"enum": ["generic", "claude-code", "codex", "cursor"]},
        "priority": {"enum": ["low", "medium", "high"]},
        "title": _STRING,
        "action": _STRING,
        "evidence": _ref("evidence"),
        "estimated_tokens_addressable": _NONNEG_INT,
        "caution": _STRING,
        "verify": _STRING,
    }),
    "delta": _obj({
        "before": _NUMBER,
        "after": _NUMBER,
        "delta": _NUMBER,
        "delta_percent": _NULLABLE_NUMBER,
    }),
}

PROFILE_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://github.com/chakri52/Rebill-Graph/schemas/profile-0.9.schema.json",
    "title": "RebillGraph profile output 0.9",
    "description": "Alpha profile output. Token counts are estimates unless reported usage or user supplied counts are present and labelled separate.",
    "$defs": _DEFS,
    **_obj({
        "tool": {"const": "RebillGraph"},
        "version": _STRING,
        "input_format": _STRING,
        "alpha": {"type": "boolean"},
        "source": _STRING,
        "turns": _NONNEG_INT,
        "skipped_lines": _NONNEG_INT,
        "deduped_stream_chunks": _NONNEG_INT,
        "unique_segments": _NONNEG_INT,
        "total_chars": _NONNEG_INT,
        "total_estimated_tokens": _NONNEG_INT,
        "token_method": _STRING,
        "reported_usage": {"type": "object", "additionalProperties": _NONNEG_INT},
        "reported_usage_turns": _NONNEG_INT,
        "billing": _obj({
            "label": _STRING,
            "reported_usage_events": _NONNEG_INT,
            "reported_turns": _NONNEG_INT,
            "turns": _NONNEG_INT,
            "coverage_share": _SHARE,
            "uncached_input_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "cache_read_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "cache_write_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "total_input_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "output_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "reasoning_tokens": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "total_tokens_reported": {"anyOf": [_NONNEG_INT, {"type": "null"}]},
            "cache_read_share_of_input": {"anyOf": [_SHARE, {"type": "null"}]},
            "cache_write_share_of_input": {"anyOf": [_SHARE, {"type": "null"}]},
            "uncached_share_of_input": {"anyOf": [_SHARE, {"type": "null"}]},
            "input_semantics": _arr(_STRING),
            "warnings": _arr(_STRING),
        }),
        "categories": {
            "type": "object",
            "additionalProperties": _obj({
                "segments": _NONNEG_INT,
                "chars": _NONNEG_INT,
                "estimated_tokens": _NONNEG_INT,
                "share_of_estimated_tokens": _SHARE,
            }),
        },
        "compaction_turns": _arr(_NONNEG_INT),
        "rebilled": _obj({
            "repeated_segments": _NONNEG_INT,
            "rebilled_chars": _NONNEG_INT,
            "rebilled_estimated_tokens": _NONNEG_INT,
            "share_of_estimated_tokens": _SHARE,
            "top_repeated": _arr(_obj({
                "hash": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
                "category": _STRING,
                "chars": _NONNEG_INT,
                "estimated_tokens": _NONNEG_INT,
                "occurrences": _NONNEG_INT,
                "first_turn": _NONNEG_INT,
                "turns": _arr(_NONNEG_INT),
                "rebilled_estimated_tokens": _NONNEG_INT,
                "preview": _STRING,
            })),
        }),
        "compaction_reread": _obj({
            "compaction_turns": _arr(_NONNEG_INT),
            "reread_segments": _NONNEG_INT,
            "reread_estimated_tokens": _NONNEG_INT,
            "top_reread": _arr(_obj({
                "hash": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
                "category": _STRING,
                "first_turn": _NONNEG_INT,
                "occurrences_after_compaction": _NONNEG_INT,
                "estimated_tokens": _NONNEG_INT,
                "preview": _STRING,
            })),
            "label": _STRING,
        }),
        "near_duplicates": _obj({
            "threshold": _SHARE,
            "method": _STRING,
            "groups": _arr(_obj({
                "category": _STRING,
                "members": _arr({"type": "string", "pattern": "^[0-9a-f]{16}$"}),
                "member_count": _NONNEG_INT,
                "occurrences": _NONNEG_INT,
                "threshold": _SHARE,
                "estimated_extra_tokens": _NONNEG_INT,
                "preview": _STRING,
            })),
        }),
        "counterfactual": _obj({
            "label": _STRING,
            "tool_digest_keep_ratio": _SHARE,
            "tool_output_rebilled_estimated_tokens": _NONNEG_INT,
            "tool_digest_estimated_tokens_avoided": _NONNEG_INT,
            "prefix_cache_discount": _SHARE,
            "system_prefix_rebilled_estimated_tokens": _NONNEG_INT,
            "prefix_cache_estimated_tokens_discounted": _NONNEG_INT,
        }),
        "pricing": {"anyOf": [{"type": "null"}, _obj({
            "price_per_million_tokens": {"type": "number", "minimum": 0},
            "cache_read_price_per_million_tokens": {"type": "number", "minimum": 0},
            "cache_write_price_per_million_tokens": {"type": "number", "minimum": 0},
            "output_price_per_million_tokens": {"type": "number", "minimum": 0},
            "currency": _STRING,
            "source": _STRING,
            "date": _STRING,
            "estimated_total_cost": {"type": "number", "minimum": 0},
            "estimated_rebilled_cost": {"type": "number", "minimum": 0},
            "reported_usage_cost_breakdown": {"anyOf": [{"type": "null"}, {
                "type": "object",
                "additionalProperties": {"anyOf": [{"type": "number", "minimum": 0}, {"type": "null"}]},
            }]},
            "reported_usage_total_cost": {"anyOf": [{"type": "number", "minimum": 0}, {"type": "null"}]},
            "reported_usage_cost_status": _STRING,
            "label": _STRING,
        }, required=["price_per_million_tokens", "currency", "source", "date",
                     "estimated_total_cost", "estimated_rebilled_cost",
                     "reported_usage_cost_breakdown", "reported_usage_total_cost",
                     "reported_usage_cost_status", "label"])]},
        "token_estimate": _obj({
            "method": _STRING,
            "confidence": _obj({
                "level": {"enum": ["low", "medium", "high"]},
                "score": {"type": "number", "minimum": 0, "maximum": 100},
                "reasons": _arr(_STRING),
                "non_ascii_share": _SHARE,
                "digit_symbol_share": _SHARE,
                "average_segment_chars": {"type": "number", "minimum": 0},
                "label": _STRING,
            }, required=["level", "score", "reasons", "label"]),
            "user_supplied": {"anyOf": [{"type": "null"}, _obj({
                "total_tokens": _NONNEG_INT,
                "rebilled_tokens": _NONNEG_INT,
                "input_tokens": _NONNEG_INT,
                "output_tokens": _NONNEG_INT,
                "source": _STRING,
                "date": _STRING,
                "tokenizer": _STRING,
            }, required=[])]},
            "user_total_delta_vs_estimate": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
            "user_total_ratio_to_estimate": _NULLABLE_NUMBER,
            "external_tokenizer": {"anyOf": [{"type": "null"}, _obj({
                "command_name": _STRING,
                "total_tokens": _NONNEG_INT,
                "delta_vs_estimate": {"type": "integer"},
                "ratio_to_estimate": _NULLABLE_NUMBER,
                "label": _STRING,
            })]},
            "label": _STRING,
        }),
        "privacy": _STRING,
        "limitations": _arr(_STRING, min_items=1),
        "recommendations": _arr(_ref("recommendation")),
        "suppression": _obj({
            "config_hashes": _NONNEG_INT,
            "suppressed_repeated_segments": _NONNEG_INT,
            "suppressed_rebilled_estimated_tokens": _NONNEG_INT,
            "suppressed_recommendations": _arr(_STRING),
            "top_suppressed": _arr(_obj({
                "hash": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
                "category": _STRING,
                "occurrences": _NONNEG_INT,
                "rebilled_estimated_tokens": _NONNEG_INT,
                "preview": _STRING,
            })),
            "label": _STRING,
        }),
        "analysis": {"type": "object", "additionalProperties": True},
        "harness_pack": _obj({
            "harness": {"enum": ["generic", "claude-code", "codex", "cursor"]},
            "items": _arr(_ref("harness_item")),
            "label": _STRING,
        }),
    }),
}

COMPARE_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://github.com/chakri52/Rebill-Graph/schemas/compare-0.9.schema.json",
    "title": "RebillGraph compare output 0.9",
    "description": "Alpha compare output. Deltas use estimated tokens. Different tasks are not a controlled experiment.",
    "$defs": _DEFS,
    **_obj({
        "tool": {"const": "RebillGraph"},
        "version": _STRING,
        "alpha": {"type": "boolean"},
        "before_source": _STRING,
        "after_source": _STRING,
        "turns": _ref("delta"),
        "unique_segments": _ref("delta"),
        "total_estimated_tokens": _ref("delta"),
        "rebilled_estimated_tokens": _ref("delta"),
        "rebilled_share": _obj({
            "before": _SHARE,
            "after": _SHARE,
            "delta_points": _NUMBER,
        }),
        "repeated_segments": _ref("delta"),
        "categories": {
            "type": "object",
            "additionalProperties": _obj({
                "estimated_tokens": _ref("delta"),
                "share_before": _SHARE,
                "share_after": _SHARE,
                "share_delta_points": _NUMBER,
                "segments": _ref("delta"),
            }),
        },
        "compaction": _obj({
            "markers": _ref("delta"),
            "turns_before": _arr(_NONNEG_INT),
            "turns_after": _arr(_NONNEG_INT),
            "reread_estimated_tokens": _ref("delta"),
        }),
        "near_duplicate_groups": _ref("delta"),
        "skipped_lines": _ref("delta"),
        "recommendations_after": _arr(_ref("recommendation")),
        "verdict": _obj({
            "status": {"enum": ["improved", "worse", "mixed", "inconclusive"]},
            "reasons": _arr(_STRING, min_items=1),
            "label": _STRING,
        }),
        "label": _STRING,
        "privacy": _STRING,
    }),
}


DOCTOR_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://github.com/chakri52/Rebill-Graph/schemas/doctor-0.9.schema.json",
    "title": "RebillGraph doctor output 0.9",
    "description": "Alpha diagnostic output for profile trustworthiness.",
    "$defs": _DEFS,
    **_obj({
        "tool": {"const": "RebillGraph"},
        "version": _STRING,
        "alpha": {"type": "boolean"},
        "source": _STRING,
        "input_format": _STRING,
        "verdict": {"enum": ["ready", "ready_with_warnings", "not_ready"]},
        "checks": _arr(_obj({
            "id": _STRING,
            "status": {"enum": ["pass", "warn", "fail"]},
            "title": _STRING,
            "detail": _STRING,
            "action": _STRING,
        }), min_items=1),
        "summary": {"type": "object", "additionalProperties": True},
        "next_actions": _arr(_STRING),
        "privacy": _STRING,
        "label": _STRING,
    }),
}

SCHEMAS = {"profile": PROFILE_SCHEMA, "compare": COMPARE_SCHEMA, "doctor": DOCTOR_SCHEMA}


def get_schema(name):
    """Return the named schema dict. Raises ValueError for unknown names."""
    if name not in SCHEMAS:
        raise ValueError("schema must be one of: " + ", ".join(sorted(SCHEMAS)))
    return SCHEMAS[name]


def _type_ok(instance, expected):
    if expected == "object":
        return isinstance(instance, dict)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    return False


def validate_against_schema(instance, schema, root=None, path="$"):
    """Return a list of validation error strings. Empty means valid."""
    if root is None:
        root = schema
    errors = []
    if "$ref" in schema:
        ref = schema["$ref"]
        prefix = "#/$defs/"
        if not ref.startswith(prefix):
            return [path + ": unsupported reference " + ref]
        target = root.get("$defs", {}).get(ref[len(prefix):])
        if target is None:
            return [path + ": unknown reference " + ref]
        return validate_against_schema(instance, target, root, path)
    if "anyOf" in schema:
        for option in schema["anyOf"]:
            if not validate_against_schema(instance, option, root, path):
                return []
        return [path + ": does not match any allowed schema"]
    if "const" in schema and instance != schema["const"]:
        errors.append(path + ": expected constant " + repr(schema["const"]))
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(path + ": value not in allowed enum")
    expected = schema.get("type")
    if expected is not None:
        types = expected if isinstance(expected, list) else [expected]
        if not any(_type_ok(instance, item) for item in types):
            errors.append(path + ": expected type " + " or ".join(types))
            return errors
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(path + ": below minimum " + str(schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(path + ": above maximum " + str(schema["maximum"]))
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(path + ": shorter than minLength")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(path + ": does not match pattern " + schema["pattern"])
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(path + ": fewer items than minItems")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(validate_against_schema(
                    item, schema["items"], root, path + "[" + str(index) + "]"))
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(path + ": missing required field " + key)
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate_against_schema(
                    value, properties[key], root, path + "." + key))
            elif additional is False:
                errors.append(path + ": unexpected field " + key)
            elif isinstance(additional, dict):
                errors.extend(validate_against_schema(
                    value, additional, root, path + "." + key))
    return errors


def validate_output(instance, name):
    """Validate a profile or compare dict. Return error strings."""
    return validate_against_schema(instance, get_schema(name))
