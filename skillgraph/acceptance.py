"""Read-only acceptance graph. The caller owns trust in the evidence sources."""

import json
import re
import sys
from functools import lru_cache
from langgraph.graph import StateGraph, START, END
from . import core
from .engineering import CHECKS
from .study import unique_pairs

NLA = "nla-operator-critic"


@lru_cache(maxsize=23)
def compiled(name):
    return core.compile_core("core/" + name)


def evaluate(state):
    name = state["name"]
    data = state["data"]
    if data is None:
        return dict(
            state, status="needs_input", fields=list(CHECKS[name][0].model_fields)
        )
    try:
        out = compiled(name).invoke({"input": data})
        if (
            out["status"] != "ok"
            or out["facts"]["evidence"][0]["via"] != "core/" + name
        ):
            raise ValueError
        return dict(state, status="checked", decision=out["facts"]["result"])
    except (ValueError, TypeError, KeyError, IndexError):
        return dict(state, status="invalid")


def bind(state):
    record = state["record"]
    if not isinstance(record, dict) or set(record) != {
        "revision",
        "review",
        "expected",
        "received",
        "delivered",
    }:
        return dict(state, status="invalid")
    for field in ("revision", "review", "expected", "received"):
        if field == "received" and record[field] is None:
            continue
        if (
            not isinstance(record[field], str)
            or not record[field].strip()
            or record[field] != record[field].strip()
        ):
            return dict(state, status="invalid")
    if type(record["delivered"]) is not bool:
        return dict(state, status="invalid")
    evidence = []
    if record["revision"] == record["review"]:
        evidence.append("review")
    if record["delivered"]:
        evidence.append("delivery")
    # Authorization here is only for comparing evidence, never for a write.
    return dict(
        state,
        data=dict(
            action="compare",
            allowed=["compare"],
            required=["review", "delivery"],
            evidence=evidence,
            expected=record["expected"],
            observed=record["received"],
        ),
    )


def settle(state):
    ok = state.get("decision") == "confirmed" and state.get("veto") is False
    return dict(state, verdict="ready" if ok else "hold")


def build():
    g = StateGraph(dict)
    for fn in (bind, evaluate, settle):
        g.add_node(fn.__name__, fn)
    g.add_conditional_edges(START, lambda x: "bind" if "record" in x else "evaluate")
    g.add_conditional_edges(
        "bind", lambda x: "settle" if x.get("status") == "invalid" else "evaluate"
    )
    g.add_edge("evaluate", "settle")
    g.add_edge("settle", END)
    return g.compile()


GRAPH = build()


def run(name, data=None, *, veto=False):
    if name not in CHECKS:
        raise ValueError("unknown Core skill")
    acceptance = name == NLA and isinstance(data, dict) and "revision" in data
    state = GRAPH.invoke(
        dict(name=name, record=data, veto=veto)
        if acceptance
        else dict(name=name, data=data)
    )
    result = dict(skill=name, execution_authority=False)
    for k in ("status", "decision", "fields", "verdict"):
        if k in state and (k != "verdict" or acceptance):
            result[k] = state[k]
    return result


def prompt(text):
    names = list(
        dict.fromkeys(
            n
            for n in re.findall(r"(?<![\w$])\$([a-z][a-z0-9-]*)(?![\w-])", text)
            if n in CHECKS
        )
    )
    if not names:
        return []
    line = next((x for x in text.splitlines() if x.startswith("SG_INPUT=")), None)
    inputs = {}
    if line:
        inputs = json.loads(line[9:], object_pairs_hook=unique_pairs)
        if not isinstance(inputs, dict):
            raise ValueError
    return [run(n, inputs.get(n)) for n in names]


def main():
    raw = sys.stdin.buffer.read(262145)
    hook = sys.argv[1:] == ["hook"]
    try:
        if len(raw) > 262144:
            raise ValueError
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        if hook:
            rows = prompt(data["prompt"])
            if not rows:
                return
            message = (
                "SkillGraph read-only. User claims require independent verification. For needs_input run skillgraph-accept with observed JSON via stdin. Never infer execution. "
                + json.dumps(rows)
            )
        else:
            result = run(sys.argv[1], data)
            print(json.dumps(result))
            return (
                0
                if result.get("verdict", result["status"]) in ("ready", "checked")
                else 1
            )
    except Exception:
        if not hook:
            print('{"status":"invalid"}')
            return 1
        message = "SkillGraph unavailable. Do not claim verification."
    print(
        json.dumps(
            dict(
                hookSpecificOutput=dict(
                    hookEventName="UserPromptSubmit", additionalContext=message
                )
            )
        )
    )
