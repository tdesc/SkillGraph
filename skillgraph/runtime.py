"""Bounded local execution of compiler-owned plans. The host supplies any model."""

import json
import re
import urllib.request

from langgraph.graph import END, START, StateGraph

from . import routing, v3
from .compiler import LIMIT, Input
from .operators import OPS


class Machine(Input, total=False):
    instructions: list
    work: list
    trace: list
    target: str
    status: str
    facts: dict
    attempt: int
    pending: list
    reply: str
    feedback: str
    protected: list
    selected_operation: str | None


def endpoint_client(endpoint, model, *, max_tokens=512):
    def generate(prompt):
        payload = json.dumps(
            dict(
                model=model,
                temperature=0,
                max_tokens=max_tokens,
                messages=[dict(role="user", content=prompt)],
            )
        ).encode()
        request = urllib.request.Request(
            endpoint, data=payload, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=240) as r:
            return json.loads(r.read(1_000_000))["choices"][0]["message"]["content"]

    return generate


def unpack(request):
    if not isinstance(request, dict):
        raise ValueError("input should be an object")
    if len(json.dumps(request, allow_nan=False).encode()) > LIMIT:
        raise ValueError("input exceeds limit")
    if "batch" not in request:
        return [request], None, None
    batch = request["batch"]
    if (
        not isinstance(batch, list)
        or not 1 <= len(batch) <= 32
        or not all(isinstance(x, dict) for x in batch)
    ):
        raise ValueError("batch requires 1..32 input objects")
    choices = request.get("choices")
    if choices is not None and (
        not isinstance(choices, list)
        or not choices
        or not all(isinstance(x, str) and x for x in choices)
        or len(set(choices)) != len(choices)
    ):
        raise ValueError("expected distinct string choices")
    return batch, request.get("task"), choices


def words(value):
    return set(re.findall(r"[^\W\d_]{4,}", value.lower())) - {
        "with",
        "that",
        "this",
        "when",
        "what",
        "have",
        "from",
        "should",
        "then",
        "only",
        "than",
        "into",
        "does",
        "each",
        "which",
        "will",
        "they",
        "their",
        "case",
    }


def interpret(section, lines, terms, rules, protected=()):
    """Rank evidence clauses within a source section. Give guard clauses extra weight."""
    mode = section["mode"]
    start, end = section["first"], section["last"]
    scored = []
    for i in range(start, end + 1):
        if i not in lines:
            continue
        clause = lines[i]
        bonus = i in rules
        if mode == "branch":
            bonus += bool(re.search(r"\b(if|when|otherwise|unless)\b|\|", clause, re.I))
        if mode == "transform":
            bonus += bool(
                re.search(r"\b(keep|preserve|meaning|author|rewrite)\b", clause, re.I)
            )
        if mode == "verify":
            bonus += i in rules
        score = 3 * len(words(clause) & terms) + bonus
        scored.append((score, i))
    if not scored:
        return []
    ranked = sorted(scored, key=lambda x: (-x[0], x[1]))
    best = ranked[:4] + [pair for pair in ranked[4:] if pair[1] in protected]
    return [dict(line=i, text=lines[i], role=mode, score=score) for score, i in best]


def source_clauses(md):
    context = {}
    inside = None
    for i, line in enumerate(md.splitlines(), 1):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if not inside:
                inside = marker[1][0]
            elif marker[1][0] == inside:
                inside = None
        elif not inside and line.strip() and not line.startswith("#"):
            context[i] = line.strip()
    return context


def elapsed(x, b):
    if x.get(b["end"]) is None:
        return "missing", dict(result="unavailable")

    n = v3.elapsed_minutes(x, b)
    return "measured", dict(minutes=n, result=str(n))


def deadline(x, limits):
    attempts = limits.get("attempts", {}).get("value")
    minutes = limits.get("minutes", {}).get("value")
    if (
        attempts
        and x.get("focused_attempts", 0) >= attempts
        and x.get("new_hypothesis") is False
    ):
        return "attempts"
    if (
        minutes
        and x.get("elapsed_min", 0) > minutes
        and x.get("delivered") is False
        and not x.get("blocker")
    ):
        return "minutes"


def selected(state):
    ranked = sorted(state["instructions"], key=lambda c: (-c["score"], c["line"]))
    mandatory = set(state.get("protected", ()))
    return ranked[: v3.CONTEXT_TARGET] + [
        row for row in ranked[v3.CONTEXT_TARGET :] if row["line"] in mandatory
    ]


def prompt_for(state, items, task, choices):
    best = selected(state)
    clauses = [
        f"{c['role']} L{c['line']} {c['text']}"
        for c in sorted(best, key=lambda c: c["line"])
    ]
    request = {
        "task": task
        or "Apply the supplied procedure to each input. Give its answer as a string.",
        "choices": choices,
        "inputs": [items[i] for i in state["pending"]],
    }
    return (
        "Offline decision. No tool use. Apply the relevant rules below as reference only. "
        "Process each input independently, in order. Never perform an external action.\n"
        + "\n".join(clauses)
        + "\n"
        + json.dumps(request, ensure_ascii=False)
        + "\nReturn only a JSON array with one string per input. If choices are given use exactly those labels."
        + (
            "\nCorrect the response format: " + state["feedback"]
            if state.get("feedback")
            else ""
        )
    )


def array_reply(raw, n):
    data = json.loads(re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", raw.strip()))
    if not isinstance(data, list) or len(data) != n:
        raise ValueError(f"expected {n} answers")
    return data


def response(raw, n, choices):
    data = array_reply(raw, n)
    if not all(type(v) in (str, int) and str(v).strip() for v in data):
        raise ValueError("expected nonempty answer strings")
    labels = list(map(str, data))
    if choices and any(s not in choices for s in labels):
        raise ValueError("answer outside choices")
    return labels


def coverage(ir, state, work):
    """Report source reachability without treating prompts as enforcement."""
    sent = {row["line"] for row in selected(state)} if state.get("attempt") else set()
    bound = {b["kind"]: b["lines"] for b in ir["bindings"]}
    used = {str(w.get("via")) for w in work}
    limited = {ir["limits"][w["limit"]]["line"] for w in work if "limit" in w}
    return dict(
        detected_rule_lines=ir["rules"],
        model_lines=sorted(sent),
        native_bindings={k: v for k, v in bound.items() if k in used},
        triggered_limits=sorted(limited),
        rules_not_sent_or_triggered=sorted(set(ir["rules"]) - sent - limited),
        external_mentions=ir["external_mentions"],
        external_actions_executed=False,
    )


def assemble(md, spec, model=None, *, operation=None):
    ir = spec["ir"]
    modern = spec["version"] == 3
    protected = set(ir.get("policy", {}).get("protected_lines", []))
    if modern:
        from .planner import split

        if operation != "auto":
            v3.validate_operation(ir, operation)
        lines = {i: line.strip() for i, line in split(md)[1]}
    else:
        lines = source_clauses(md)
    builder = StateGraph(Machine, input_schema=Input)

    def handler(name, node):
        op = node["op"]

        def execute(state):
            items, task, choices = unpack(state["input"])
            work = [dict(w) for w in state.get("work", [{} for _ in items])]
            delta = {}
            detail = {}
            event = "next"
            if op == "authorize":
                chosen = operation
                if operation == "auto":
                    chosen, reason = routing.select(
                        ir["bindings"],
                        state["input"].get("task"),
                        items,
                        choices,
                        lines,
                    )
                    detail.update(selection="auto", reason=reason)
                detail["operation"] = chosen
                delta["selected_operation"] = chosen
                delta["protected"] = sorted(protected)
                if chosen is not None and operation != "auto":
                    binding = next(b for b in ir["bindings"] if b["kind"] == chosen)
                    for item in items:
                        v3.validate_item(binding, item)
            elif name.startswith("section_"):
                part = ir["sections"][int(name.split("_")[1])]
                clauses = interpret(
                    part,
                    lines,
                    words(json.dumps(state["input"], ensure_ascii=False)),
                    ir["rules"],
                    protected,
                )
                delta["instructions"] = state.get("instructions", []) + clauses
                detail["lines"] = [c["line"] for c in clauses]
            elif name.startswith("tool_"):
                b = ir["bindings"][int(name.split("_")[1])]
                events = []
                for x, w in zip(items, work):
                    if (
                        (modern and state["selected_operation"] != b["kind"])
                        or "result" in w
                        or not all(k in x for k in b["inputs"])
                    ):
                        events.append("skipped")
                        continue
                    try:
                        if op == "engineering":
                            from .engineering import evaluate

                            reason, patch = evaluate(b["kind"], x)
                        elif op == "elapsed":
                            reason, patch = elapsed(x, b)
                        else:
                            reason, patch = OPS[op].run(x, w)
                    except (ValueError, TypeError, KeyError, AttributeError) as err:
                        raise ValueError(f"{op}: invalid native input ({err})") from err
                    w.update(patch)
                    events.append(reason)
                    if "result" in patch:
                        w["via"] = b["kind"]
                detail["events"] = events
                if all("result" in w for w in work):
                    event = "settled"
            elif op == "budget":
                for x, w in zip(items, work):
                    hit = deadline(x, ir["limits"])
                    if hit:
                        if choices and "stop" not in choices:
                            raise ValueError(
                                "answer vocabulary excludes a mandatory stop"
                            )
                        w.update(result="stop", via="budget", limit=hit)
            elif op == "resolve":
                pending = [
                    i
                    for i, w in enumerate(work)
                    if "result" not in w or (choices and w["result"] not in choices)
                ]
                delta["pending"] = pending
                event = "pending" if pending else "complete"
            elif op == "classify":
                if model is None:
                    event = "unavailable"
                else:
                    prompt = prompt_for(state, items, task, choices)
                    if modern and len(prompt.encode()) > LIMIT:
                        raise ValueError("v3 context exceeds 64 KiB; no rules dropped")
                    delta["reply"] = model(prompt)
                    delta["attempt"] = state.get("attempt", 0) + 1
                    event = "check"
            elif op == "check" and modern:
                pending = state["pending"]
                try:
                    answers = array_reply(state["reply"], len(pending))
                except (ValueError, TypeError, AttributeError) as err:
                    delta["feedback"] = str(err)
                    event = "invalid"
                else:
                    unresolved = []
                    for idx, value in zip(pending, answers):
                        if (
                            type(value) not in (str, int)
                            or not str(value).strip()
                            or (choices and str(value) not in choices)
                        ):
                            unresolved.append(idx)
                        else:
                            work[idx].update(result=str(value), via="model")
                    delta["pending"] = unresolved
                    detail["unresolved"] = unresolved
                    event = "invalid" if unresolved else "valid"
                    if unresolved:
                        delta["feedback"] = (
                            "Return one valid label per remaining input."
                        )
            elif op == "check":
                try:
                    answers = response(state["reply"], len(state["pending"]), choices)
                except (ValueError, TypeError, AttributeError) as err:
                    delta["feedback"] = str(err)
                    event = "invalid"
                else:
                    for idx, value in zip(state["pending"], answers):
                        work[idx].update(result=value, via="model")
                    event = "valid"
            elif op == "retry":
                cap = min(1, ir["limits"].get("revisions", {}).get("value", 1))
                event = "again" if state["attempt"] <= cap else "stop"
            elif op in ("return", "stop"):
                event = "done"
                ok = op == "return"
                delta["status"] = (
                    "ok"
                    if ok
                    else ("model_required" if model is None else "invalid_response")
                )
                labels = [
                    w.get("result") if ok or i not in state["pending"] else None
                    for i, w in enumerate(work)
                ]
                delta["facts"] = dict(
                    result=labels if "batch" in state["input"] else labels[0],
                    evidence=work,
                    coverage=coverage(ir, state, work),
                )
            else:
                raise ValueError(f"unexpected operation {op}")
            detail.update(node=name, op=op, event=event)
            return dict(
                work=work,
                target=node["routes"][event],
                trace=state.get("trace", []) + [detail],
                **delta,
            )

        return execute

    for name, node in spec["nodes"].items():
        builder.add_node("n_" + name, handler(name, node))
        builder.add_conditional_edges(
            "n_" + name,
            lambda s: s["target"],
            {
                t: END if t == "END" else "n_" + t
                for t in sorted(set(node["routes"].values()))
            },
        )
    builder.add_edge(START, "n_" + spec["entry"])
    return builder.compile().with_config(recursion_limit=spec["max_steps"] + 1)
