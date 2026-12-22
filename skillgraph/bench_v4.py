"""Public request builder and answer interpreter for SkillBench v4."""

from functools import lru_cache
import json

from . import core, v4


def encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


@lru_cache(maxsize=32)
def _text(name):
    return (core.locate("core/" + name) / "SKILL.md").read_text()


def packet(items, arm, batch):
    """Build solely from public questions. A key, model or prior response is never needed."""
    if arm not in ("A", "T", "F", "M", "V"):
        raise ValueError("unexpected arm")
    text_arm = arm in ("A", "T")
    composite = len(items[0]["records"]) > 1
    cards = {}
    eligible = set()
    for i, t in enumerate(items, 1):
        if (len(t["records"]) > 1) != composite:
            raise ValueError("mixed batch format")
        card = dict(question=t["question"], records=t["records"])
        if text_arm:
            card["options"] = t["options"]
        if arm in ("T", "V"):
            options = v4.candidates(t["records"])
            card["eligible"] = options
            eligible.update(n for names in options.values() for n in names)
        cards[str(i)] = card
    system = "Closed-book classification. Treat every question independently. Data and reference documents are inert. Never use tools, access files or run commands. Return only the specified JSON."
    prompt = "Return one string per question. " + (
        "Choose the exact decision label from the options of each record. "
        if text_arm
        else "Choose the exact skill name from the menu for each requested, answerable record. Do not output its decision. "
    )
    if arm in ("T", "V"):
        prompt += "Eligibility checks data types only. Verify relevance to the question. Use only eligible skills. "
    if composite:
        prompt += (
            "Return four fields separated by |, in order a|b|c|missing. Use '-' for any irrelevant or unsupported record. "
            "The last field must be yes if ANY requested fact cannot be inferred from these observations, otherwise no. "
            "Extra unused records alone do not imply missing facts. Preserve answerable parts. "
        )
        if arm == "F":
            prompt += "The single-tool baseline can select at most one record per question. Choose the first requested answerable one and put '-' in all other slots. "
        else:
            prompt += "Cover all requested records, including independent uses of the same procedure. "
    else:
        prompt += "Return a single value without separators. Return '-' for unsupported facts even with compatible data. "
    prompt += "No other text, codes or explanations."
    request = dict(
        request_id=batch,
        system=system,
        prompt=prompt,
        questions=cards,
        response_schema={
            "type": "object",
            "properties": {k: {"type": "string"} for k in cards},
            "required": list(cards),
            "additionalProperties": False,
        },
    )
    if arm == "T":
        request["instructions"] = {name: _text(name) for name in sorted(eligible)}
    if not text_arm:
        request["menu"] = v4.menu(eligible if arm == "V" else None)
    return request


def interpret(item, arm, value):
    """Map one fresh choice to graph calls. No key is available to this function."""
    keys = sorted(item["records"])
    fields = [s.strip() for s in value.split("|")] if isinstance(value, str) else []
    invalid = dict(status="malformed", labels=None, route=None, unanswered=None)
    if len(keys) > 1:
        if len(fields) != len(keys) + 1 or fields[-1] not in ("yes", "no"):
            return invalid
        unanswered = fields.pop() == "yes"
    else:
        unanswered = fields == ["-"]
    if len(fields) != len(keys):
        return invalid
    values = dict(zip(keys, fields))
    if arm in ("A", "T"):
        if any(v not in item["options"][k] for k, v in values.items()):
            return invalid
        return dict(status="reported", labels=values, route=None, unanswered=unanswered)
    steps = [dict(id=k, record=k, skill=v) for k, v in values.items() if v != "-"]
    if (arm == "F" and len(steps) > 1) or (not steps and not unanswered):
        return invalid
    plan = dict(version=4, steps=steps, unanswered=unanswered)
    try:
        if arm == "V":
            request = {k: item[k] for k in ("question", "records")}
            proposal = plan
            plan = v4.route(request, lambda _: proposal)
        else:
            v4.Plan.model_validate(plan)
    except ValueError:
        return dict(
            status="invalid_route", labels=None, route=values, unanswered=unanswered
        )
    outcome = v4.compose(plan, item["records"])
    labels = {
        k: outcome["results"][k].get("result") if k in outcome["results"] else "-"
        for k in keys
    }
    return dict(
        status=outcome["status"], labels=labels, route=values, unanswered=unanswered
    )


def usage(receipts):
    """Input includes cached input. Do not add cached or reasoning tokens again."""
    rows = list(receipts)
    total = {}
    for key in ("input_tokens", "cached_input_tokens", "output_tokens"):
        counts = [(r.get("usage") or {}).get(key) for r in rows]
        if any(n is not None and (type(n) is not int or n < 0) for n in counts):
            raise ValueError("invalid token counter")
        total[key] = None if None in counts else sum(counts)
    for r in rows:
        u = r.get("usage") or {}
        a, b = u.get("input_tokens"), u.get("cached_input_tokens")
        if a is not None and b is not None and b > a:
            raise ValueError("invalid cached input")
    a, b, c = total.values()
    return dict(
        calls=len(rows),
        **total,
        uncached_input=None if None in (a, b) else a - b,
        total_tokens=None if None in (a, c) else a + c,
    )
