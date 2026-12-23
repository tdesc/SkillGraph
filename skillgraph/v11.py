"""Price one bounded batch, including incremental calls and paired reversals."""

from itertools import product
from typing import Literal
from pydantic import Field
from . import v10, v9
from .v4 import Strict, ID

LOW, MED = "astra-low", "astra-medium"
PAIR = (LOW, MED)
MODES = (*v10.MODES, "v11")


class Counts(Strict):
    wins: int = Field(default=0, ge=0)
    losses: int = Field(default=0, ge=0)
    n: int = Field(default=0, ge=0)

    def gain(self):
        return (self.wins - self.losses) / (self.n + 4)


class Memory(Strict):
    version: Literal[11] = 11
    seen: dict[ID, list[ID]] = Field(default_factory=dict)
    stats: dict[ID, dict[ID, Counts]] = Field(default_factory=dict)
    costs: dict[ID, dict[ID, list[int]]] = Field(default_factory=dict)

    def observe(self, result, verified):
        if (
            result.get("version") != 11
            or not result["calibration"]
            or not result["usage_complete"]
            or result["stopped"]
        ):
            raise ValueError("complete paired calibration required")
        scope = result["scope"]
        rows = result["results"]
        if (
            not rows
            or set(verified) != set(rows)
            or set(rows).intersection(self.seen.get(scope, []))
        ):
            raise ValueError("unpaired or repeated feedback")
        copy = self.model_copy(deep=True)
        stats = copy.stats.setdefault(scope, {})
        costs = copy.costs.setdefault(scope, {})
        for profile, call in zip(PAIR, result["calls"], strict=True):
            if (
                call["profile"] != profile
                or set(call["ids"]) != set(rows)
                or type(call["tokens"]) is not int
                or call["tokens"] <= 0
            ):
                raise ValueError("missing paired costs")
            sums = costs.setdefault(profile, [0, 0])
            sums[0] += call["tokens"]
            sums[1] += 1
        for key, row in rows.items():
            first, last = row["trace"]
            label = verified[key]
            if (
                row["status"] != "answered"
                or label not in row["choices"]
                or [first["profile"], last["profile"]] != list(PAIR)
            ):
                raise ValueError("invalid calibration")
            a, b = first["choice"] == label, last["choice"] == label
            for k in (row["bucket"], "after_" + row["signal"]):
                count = stats.setdefault(k, Counts())
                count.wins += int(b and not a)
                count.losses += int(a and not b)
                count.n += 1
        copy.seen.setdefault(scope, []).extend(rows)
        self.seen, self.stats, self.costs = copy.seen, copy.stats, copy.costs


def route(items, invoke, *, memory=None, calibrate=False, limits=None):
    """One scope, at most one initial batch per profile and one follow-up."""
    data = [v10.Request.model_validate(x) for x in items]
    policy = v10.Limits.model_validate(limits or {})
    bank = memory or Memory()
    if (
        not data
        or len(data) > policy.batch_size
        or len({x.scope for x in data}) != 1
        or len({x.id for x in data}) != len(data)
    ):
        raise ValueError("one bounded batch in a single scope required")
    scope = data[0].scope
    rows = {}
    for x in data:
        if len(set(x.choices)) != len(x.choices) or (
            x.cue is not None and x.cue not in x.choices
        ):
            raise ValueError("invalid choices")
        rows[x.id] = dict(
            scope=scope,
            choices=x.choices,
            bucket="supported" if x.cue else "ambiguous",
            status="pending",
            trace=[],
        )

    def gain(key):
        return bank.stats.get(scope, {}).get(key, Counts()).gain()

    def price(profile):
        total, n = bank.costs.get(scope, {}).get(profile, [17000, 1])
        return policy.penalty * total / n / 1000

    buckets = sorted({r["bucket"] for r in rows.values()})
    plans = []
    for p in product(PAIR, repeat=len(buckets)):
        mapping = dict(zip(buckets, p))
        cost = sum(price(m) for m in PAIR if m in p)
        benefit = sum(
            gain(r["bucket"]) for r in rows.values() if mapping[r["bucket"]] == MED
        )
        plans.append(
            dict(mapping=mapping, cost=cost, benefit=benefit, net=benefit - cost)
        )
    best = max(plans, key=lambda x: (x["net"], -len(set(x["mapping"].values()))))
    calls = []
    spent = 0
    stopped = None

    def send(profile, group):
        nonlocal spent, stopped
        if not group:
            return
        if stopped:
            for x in group:
                rows[x.id].update(status="held", reason=stopped)
            return
        projected = {x.id: dict(choices=x.choices, evidence=x.evidence) for x in group}
        if len(v9.wire(projected)) > policy.max_bytes:
            stopped = "context_limit"
            for x in group:
                rows[x.id].update(status="held", reason=stopped)
            return
        remaining = policy.model_copy(
            update=dict(
                max_calls=max(0, policy.max_calls - len(calls)),
                token_threshold=max(0, policy.token_threshold - spent),
            )
        )
        out = v10.route(group, invoke, mode=profile, limits=remaining)
        calls.extend(out["calls"])
        spent += out["known_tokens"]
        stopped = out["stopped"]
        for key, r in out["results"].items():
            row = rows[key]
            row["trace"].extend(r["trace"])
            row["status"] = r["status"]
            if r["status"] != "answered":
                row["reason"] = r["reason"]
                row.pop("choice", None)
            elif profile == LOW:
                row["choice"] = r["choice"]
                row["signal"] = (
                    "missing"
                    if not next(x.cue for x in group if x.id == key)
                    else (
                        "match"
                        if next(x.cue for x in group if x.id == key) == r["choice"]
                        else "conflict"
                    )
                )
            elif not calibrate:
                row["choice"] = r["choice"]

    initial = {
        x.id: LOW if calibrate else best["mapping"][rows[x.id]["bucket"]] for x in data
    }
    send(LOW, [x for x in data if initial[x.id] == LOW])
    direct = [x for x in data if initial[x.id] == MED]
    candidates = [
        x
        for x in data
        if "signal" in rows[x.id] and gain("after_" + rows[x.id]["signal"]) > 0
    ]
    benefit = sum(gain("after_" + rows[x.id]["signal"]) for x in candidates)
    extra = 0 if direct else price(MED)
    follow = data if calibrate else (candidates if benefit > extra else [])
    send(MED, direct + follow)
    for r in rows.values():
        if r["status"] == "held":
            r.pop("choice", None)
    return dict(
        version=11,
        mode="v11",
        scope=scope,
        calibration=calibrate,
        plans=plans,
        initial=initial,
        incremental_cost=extra,
        expected_gain=benefit,
        followup=[x.id for x in follow],
        results=rows,
        calls=calls,
        known_tokens=spent,
        usage_complete=all(c["tokens"] is not None for c in calls),
        stopped=stopped,
    )
