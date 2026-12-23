"""Token Governor for read-only decisions. A host owns local checks and transport."""

import json
from hashlib import sha256
from copy import deepcopy
from typing import Literal
from pydantic import Field
from .v4 import Strict, ID
from .bench_v4 import usage


class Policy(Strict):
    effort: Literal["medium", "high"] = "medium"
    max_calls: int = Field(default=8, ge=0)
    batch_size: int = Field(default=8, ge=1, le=64)
    max_bytes: int = Field(default=32768, ge=1)
    token_threshold: int = Field(default=200000, ge=0)


class Item(Strict):
    id: ID
    # Group jobs by a host-defined trust boundary, never by model output.
    scope: ID
    data: dict


def wire(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def batches(items, policy):
    """Stable grouping, with a byte ceiling on serialized item data."""
    seen = set()
    groups = {}
    for raw in items:
        item = Item.model_validate(raw)
        if item.id in seen:
            raise ValueError("duplicate item")
        seen.add(item.id)
        groups.setdefault(item.scope, []).append(item)
    for group in groups.values():
        batch = {}
        for item in group:
            addition = {item.id: item.data}
            if batch and (
                len(batch) >= policy.batch_size
                or len(wire(batch | addition)) > policy.max_bytes
            ):
                yield batch
                batch = {}
            batch.update(addition)
        if batch:
            yield batch


def govern(items, *, local, project, invoke, validate, policy=None):
    """Each local check returns a decision or None. Only unresolved projections go out.

    The token threshold stops subsequent calls after actual reported usage.
    Missing usage and failed calls suspend further inference. No retry or effect.
    """
    p = Policy.model_validate(policy or {})
    parsed = [Item.model_validate(x) for x in items]
    if len({x.id for x in parsed}) != len(parsed):
        raise ValueError("duplicate item")
    results = {}
    pending = []
    calls = []
    spent = 0
    stopped = None
    for x in parsed:
        answer = local(deepcopy(x.data))
        if answer is not None:
            results[x.id] = dict(status="local", value=answer)
        else:
            pending.append(dict(id=x.id, scope=x.scope, data=project(deepcopy(x.data))))
    for batch in batches(pending, p):
        encoded = wire(batch)
        reason = stopped
        if not reason and len(encoded) > p.max_bytes:
            reason = "context_limit"
        if not reason and len(calls) >= p.max_calls:
            reason = "call_limit"
        if not reason and spent >= p.token_threshold:
            reason = "token_threshold"
        if reason:
            for k in batch:
                results[k] = dict(status="held", reason=reason)
            continue
        receipt = dict(
            ids=list(batch),
            effort=p.effort,
            input_bytes=len(encoded),
            sha256=sha256(encoded).hexdigest(),
        )
        calls.append(receipt)
        try:
            answers, counters = invoke(deepcopy(batch), p.effort)
            measured = usage([dict(usage=counters)])
            receipt["tokens"] = measured["total_tokens"]
            if receipt["tokens"] is None:
                stopped = "missing_usage"
            else:
                spent += receipt["tokens"]
            if not isinstance(answers, dict) or set(answers) != set(batch):
                raise ValueError("wrong batch")
            checked = {k: validate(v) for k, v in answers.items()}
        except Exception:
            stopped = "call_failed"
            for k in batch:
                results[k] = dict(status="held", reason=stopped)
            continue
        for k, v in checked.items():
            results[k] = dict(status="model", value=v)
    return dict(
        version=9,
        results=results,
        calls=calls,
        known_tokens=spent,
        usage_complete=all(c.get("tokens") is not None for c in calls),
        stopped=stopped,
    )
