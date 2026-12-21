"""Policy shared by the v3 planner and its closed runtime."""

import re
from datetime import datetime

CONTEXT_TARGET = 18


def protected_lines(prose, rules):
    """Keep contiguous prose around a guard, including wrapped conditions."""
    guards = set(rules)
    keep = []
    block = []
    for line, text in prose:
        if block and (
            line != block[-1] + 1 or re.match(r"^\s*(?:[-*+]|\d+[.)])\s", text)
        ):
            if guards.intersection(block):
                keep.extend(block)
            block = []
        block.append(line)
    if guards.intersection(block):
        keep.extend(block)
    return keep


def policy(ir, prose):
    return {
        "operation_source": "host",
        "protected_lines": protected_lines(prose, ir["rules"]),
        "optional_context_target": CONTEXT_TARGET,
        "retry_scope": "unresolved_items",
    }


def validate_operation(ir, operation):
    if operation is None:
        return
    if not isinstance(operation, str) or operation not in {
        binding["kind"] for binding in ir["bindings"]
    }:
        raise ValueError("requested operation is not bound by this source")


def validate_item(binding, item):
    """Validate all rows before invoking any provider for an explicit operation."""
    kind = binding["kind"]
    missing = [k for k in binding["inputs"] if k not in item]
    if missing:
        raise ValueError(f"{kind}: missing inputs {missing}")
    if kind == "differential":
        for key in ("a", "b"):
            obs = item[key]
            if (
                not isinstance(obs, dict)
                or not {"context", "setting", "argument", "effect"} <= obs.keys()
            ):
                raise ValueError(f"differential: incomplete observation {key}")
    elif kind == "definitions":
        if not (
            isinstance(item["source"], str)
            and isinstance(item["name"], str)
            and item["name"].isidentifier()
        ):
            raise ValueError("definitions: expected source and identifier")
    elif kind == "elapsed":
        start = binding["inputs"][0]
        if not isinstance(item[start], str) or (
            item.get(binding["end"]) is not None
            and not isinstance(item[binding["end"]], str)
        ):
            raise ValueError("elapsed: expected time strings")


def elapsed_minutes(item, binding):
    """Validate a same-day clock pair. A missing end is a supported observation."""
    start = datetime.strptime(item[binding["inputs"][0]], "%H:%M")
    end = item.get(binding["end"])
    if end is None:
        return None
    diff = datetime.strptime(end, "%H:%M") - start
    if diff.days < 0:
        raise ValueError("expected ordered same-day times")
    return diff.seconds // 60
