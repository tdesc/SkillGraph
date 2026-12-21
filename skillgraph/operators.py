"""Pure local operators. Inputs are data, never Python to import or execute."""

import ast
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Operator:
    events: tuple[str, ...]
    run: Callable[[dict, dict], tuple[str, dict]]


OPS: dict[str, Operator] = {}


def register(name, *events):
    def wrap(fn):
        OPS[name] = Operator(events, fn)
        return fn

    return wrap


@register("parse", "parsed", "invalid")
def parse(x, facts):
    if (
        not isinstance(x["source"], str)
        or not isinstance(x["name"], str)
        or not x["name"].isidentifier()
    ):
        raise ValueError("expected Python source and an identifier")
    try:
        ast.parse(x["source"])
    except (SyntaxError, ValueError, RecursionError) as e:
        return "invalid", {"error": str(e), "result": "invalid"}
    return "parsed", {"parsed": True}


@register("scan", "scanned")
def scan(x, f):
    if not f.get("parsed"):
        raise ValueError("parse first")
    hits = sorted(
        [n.lineno, n.col_offset, type(n).__name__, n.name]
        for n in ast.walk(ast.parse(x["source"]))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        and n.name == x["name"]
    )
    return "scanned", {"hits": hits, "result": "found" if hits else "clear"}


@register("propose", "proposed", "empty")
def propose(x, f):
    if not isinstance(x["candidates"], list):
        raise ValueError("expected a candidate list")
    i = f.get("attempts", 0)
    if i >= len(x["candidates"]):
        return "empty", {"result": "held"}
    return "proposed", {"attempts": i + 1, "candidate": x["candidates"][i]}


@register("review", "accept", "revise", "block")
def review(x, f):
    candidate = f["candidate"]
    if (
        not isinstance(candidate, dict)
        or not isinstance(candidate["action"], str)
        or not candidate["action"]
    ):
        raise ValueError("expected a named action")
    for labels in (x["allowed"], x["required"], candidate["evidence"]):
        if not isinstance(labels, list) or not all(
            isinstance(s, str) and s for s in labels
        ):
            raise ValueError("permissions and evidence must be lists of names")
    if candidate["action"] not in x["allowed"]:
        return "block", {"reason": "outside scope", "result": "blocked"}
    missing = sorted(set(x["required"]) - set(candidate["evidence"]))
    if missing:
        return "revise", {"missing": missing, "result": "held"}
    return "accept", {"missing": [], "result": "accepted"}


def same_value(left, right):
    # JSON values such as true and 1 compare equal in Python.
    import json

    def canonical(v):
        return json.dumps(v, sort_keys=True, allow_nan=False)

    return canonical(left) == canonical(right)


@register("control", "matched", "incomparable")
def control(x, f):
    a, b = x["a"], x["b"]
    if not same_value(a["context"], b["context"]) or same_value(
        a["setting"], b["setting"]
    ):
        return "incomparable", {"result": "inconclusive"}
    return "matched", {"matched": True}


@register("compare", "different", "same")
def compare(x, f):
    if not f.get("matched"):
        raise ValueError("need a matched control")
    a, b = x["a"], x["b"]
    if same_value(a["argument"], b["argument"]):
        return "same", {"result": "unwired", "boundary": "argument"}
    return "different", {"arguments_changed": True}


@register("observe", "observed")
def observe(x, f):
    if not f.get("arguments_changed"):
        raise ValueError("compare first")
    changed = x["a"]["effect"] != x["b"]["effect"]
    return "observed", {
        "result": "changed" if changed else "inconclusive",
        "effect_changed": changed,
    }


@register("hypothesize", "framed")
def hypothesize(x, f):
    return "framed", {
        "hypotheses": [
            "adapter drops the requested value",
            "consumer ignores a delivered value",
        ]
    }


@register("trace", "lost", "delivered", "unknown")
def trace(x, f):
    if not f.get("hypotheses"):
        raise ValueError("frame hypotheses first")
    if "delivered" not in x:
        return "unknown", {"result": "insufficient"}
    if not same_value(x["requested"], x["delivered"]):
        return "lost", {
            "result": "adapter",
            "expected": x["requested"],
            "actual": x["delivered"],
        }
    return "delivered", {"delivered": x["delivered"]}


@register("probe", "tested")
def probe(x, f):
    if "delivered" not in f:
        raise ValueError("trace first")
    if "applied" not in x:
        return "tested", {"result": "insufficient"}
    return "tested", {
        "result": "preserved"
        if same_value(x["applied"], f["delivered"])
        else "consumer",
        "applied": x["applied"],
    }


@register("report", "done")
def report(x, f):
    return "done", {"result": f.get("result", "incomplete")}
