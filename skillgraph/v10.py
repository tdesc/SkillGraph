"""Read-only, evidence-triggered routing. The host owns validation and feedback."""

from copy import deepcopy
from typing import Literal
from pydantic import Field
from .v4 import Strict, ID
from . import v9
from .bench_v4 import usage

PROFILES = {
    "astra-medium": ("gpt-6.3-astra", "medium"),
    "astra-low": ("gpt-6.3-astra", "low"),
    "terra-low": ("gpt-6.1-terra", "low"),
    "luna-low": ("gpt-6-luna", "low"),
}
MODES = (*PROFILES, "luna-terra", "full", "adaptive")


class Tally(Strict):
    hits: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    tokens: float = Field(default=0, ge=0, allow_inf_nan=False)

    def score(self, penalty):
        n = self.hits + self.misses
        return (self.hits + 1) / (n + 2) - penalty * (
            self.tokens / n if n else 0
        ) / 1000


class Memory(Strict):
    version: Literal[10] = 10
    seen: dict[ID, list[ID]] = Field(default_factory=dict)
    stats: dict[ID, dict[ID, dict[ID, Tally]]] = Field(default_factory=dict)

    def select(self, scope, bucket, penalty):
        table = self.stats.get(scope, {}).get(bucket, {})
        return max(PROFILES, key=lambda k: table.get(k, Tally()).score(penalty))

    def observe(self, result, verified):
        """Apply host-verified labels atomically. No implicit training on guesses."""
        if result["mode"] != "adaptive":
            raise ValueError("foreign feedback")
        copy = self.model_copy(deep=True)
        for key, label in verified.items():
            r = result["results"][key]
            if r["status"] != "answered" or label not in r["choices"]:
                raise ValueError("unverified decision")
            scope = r["scope"]
            seen = copy.seen.setdefault(scope, [])
            if key in seen:
                raise ValueError("duplicate feedback")
            (step,) = r["trace"]
            if step["tokens"] is None:
                raise ValueError("unknown cost")
            tally = (
                copy.stats.setdefault(scope, {})
                .setdefault(r["bucket"], {})
                .setdefault(step["profile"], Tally())
            )
            if step["choice"] == label:
                tally.hits += 1
            else:
                tally.misses += 1
            tally.tokens += step["tokens"]
            seen.append(key)
        self.seen, self.stats = copy.seen, copy.stats


class Request(Strict):
    id: ID
    scope: ID
    choices: list[ID] = Field(min_length=2, max_length=64)
    evidence: dict
    cue: ID | None = None


class Limits(Strict):
    max_calls: int = Field(default=16, ge=0)
    token_threshold: int = Field(default=300000, ge=0)
    max_bytes: int = Field(default=32768, ge=1)
    batch_size: int = Field(default=8, ge=1, le=64)
    penalty: float = Field(default=0.02, ge=0, allow_inf_nan=False)


def route(items, invoke, *, mode="adaptive", memory=None, limits=None, explore=None):
    """invoke(profile, batch) returns choices keyed by ID and token counters."""
    if mode not in MODES or (
        explore is not None and (mode != "adaptive" or explore not in PROFILES)
    ):
        raise ValueError("invalid mode or exploration profile")
    policy = Limits.model_validate(limits or {})
    bank = memory or Memory()
    rows = {}
    data = {}
    pending = {}
    calls = []
    spent = 0
    stopped = None
    for raw in items:
        x = Request.model_validate(raw)
        if (
            x.id in rows
            or len(set(x.choices)) != len(x.choices)
            or (x.cue is not None and x.cue not in x.choices)
        ):
            raise ValueError("duplicate id or invalid menu")
        bucket = "supported" if x.cue else "ambiguous"
        rows[x.id] = dict(
            scope=x.scope, bucket=bucket, choices=x.choices, trace=[], status="pending"
        )
        data[x.id] = x
        if mode == "adaptive":
            profile = explore or bank.select(x.scope, bucket, policy.penalty)
        else:
            profile = mode if mode in PROFILES else "luna-low"
        pending.setdefault(profile, []).append(x.id)
    while pending:
        following = {}
        for profile, keys in pending.items():
            projected = [
                dict(
                    id=k,
                    scope=data[k].scope,
                    data=dict(choices=data[k].choices, evidence=data[k].evidence),
                )
                for k in keys
            ]
            for batch in v9.batches(projected, policy):
                reason = stopped
                if len(v9.wire(batch)) > policy.max_bytes:
                    reason = "context_limit"
                elif len(calls) >= policy.max_calls:
                    reason = "call_limit"
                elif spent >= policy.token_threshold:
                    reason = "token_threshold"
                if not reason:
                    receipt = dict(profile=profile, ids=list(batch), tokens=None)
                    calls.append(receipt)
                    try:
                        answers, counters = invoke(profile, deepcopy(batch))
                        tokens = usage([dict(usage=counters)])["total_tokens"]
                        receipt["tokens"] = tokens
                        if tokens is None:
                            stopped = "missing_usage"
                        else:
                            spent += tokens
                        if (
                            not isinstance(answers, dict)
                            or set(answers) != set(batch)
                            or any(answers[k] not in data[k].choices for k in batch)
                        ):
                            raise ValueError("invalid choices")
                    except Exception:
                        reason = stopped = "call_failed"
                for k in batch:
                    r = rows[k]
                    if reason:
                        r.update(status="held", reason=reason)
                        continue
                    answer = answers[k]
                    r["trace"].append(
                        dict(
                            profile=profile,
                            choice=answer,
                            tokens=None if tokens is None else tokens / len(batch),
                        )
                    )
                    if (
                        mode in ("full", "luna-terra")
                        and profile == "luna-low"
                        and answer != data[k].cue
                    ):
                        following.setdefault("terra-low", []).append(k)
                    elif (
                        mode == "full"
                        and profile == "terra-low"
                        and answer != r["trace"][0]["choice"]
                    ):
                        following.setdefault("astra-medium", []).append(k)
                    else:
                        r.update(status="answered", choice=answer)
        pending = following
    return dict(
        version=10,
        mode=mode,
        results=rows,
        calls=calls,
        known_tokens=spent,
        usage_complete=all(c["tokens"] is not None for c in calls),
        stopped=stopped,
    )
