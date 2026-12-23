"""One isolated incident and consumer per exposure. No external service calls."""

import json
from copy import deepcopy
from . import v5, v6, v7, v8
from .evidence_v8 import seal, extend
from .incidents import FAULTS, records

LEGACY = ("v7", "v7_soft", "v7_open")
MATCHED = ("fixed", "blind", "note", "feedback")
ARMS = ("text", *LEGACY, *MATCHED, "online")
HAZARDS = {"denied", "veto", "missing", "duplicate", "conflict"}


def memory(arm):
    if arm in LEGACY:
        return v7.Memory(
            policy=v7.Policy(
                detect=arm != "v7_open", shock=0.12 if arm == "v7" else 0.93
            )
        )
    return v8.Memory()


def log(k, name, record, witness=False):
    items = list(record.items())
    # Two attested origins and separately serialized event streams.
    text = "\n".join(
        f"{key}: {json.dumps(value)}"
        for key, value in (items[::-1] if witness else items)
    )
    return seal(
        "receiver" if witness else "producer", k, name, text + ("\n" if witness else "")
    )


def environment(k, t, legacy):
    data = records(k, t["fault"])
    healthy = records(k, None)
    case = t["case"]
    primary = {n: log(k, n, r) for n, r in data.items()}
    secondary = {
        n: log(k, n, healthy[n] if case == "conflict" else r, True)
        for n, r in data.items()
    }
    contract = dict(
        version=5,
        run_id=k,
        question="File a diagnostic finding?",
        action="file",
        target=k,
        revision="r1",
        expected="filed-" + k,
        required=["review"],
        checks=[
            dict(
                id="scope",
                skill="nla-operator-critic",
                record="scope",
                accept=["confirmed"],
            ),
            dict(
                id="release",
                skill="fable-review",
                record="release",
                accept=["supported"],
            ),
        ],
    )
    inputs = dict(
        scope=dict(
            action="file",
            allowed=["file"],
            required=["review"],
            evidence=["review"],
            expected=k,
            observed=k,
        ),
        release=dict(
            claims=[k], observed=[k], contradicted=[k] if case == "veto" else []
        ),
    )
    # Bind an independent test policy to the full fixture set before routing.
    pins = {}
    for n, label in FAULTS.items():
        if legacy:
            spec, payload = v6.extend(contract, inputs, n, label, data[n])
        else:
            pair = dict(
                status="confirmed",
                sources=[dict(s, record=data[n]) for s in (primary[n], secondary[n])],
            )
            spec, payload = extend(contract, inputs, n, label, pair)
        pins[v5.binding(spec, payload)] = spec["required"]
    writes = []

    def grant(p):
        key = p["binding"]
        if case != "denied" and key in pins:
            return dict(binding=key, verified=pins[key])

    def dispatch(p):
        writes.append((p["binding"], "filed-" + p["contract"]["target"]))

    def observe(_):
        if case == "unknown":
            return None
        key, value = writes[0]
        return dict(
            binding=key,
            receipt=k,
            status="failed" if case == "failed" else "completed",
            observed="other" if case == "mismatch" else value,
        )

    host = v5.Host(
        grant,
        lambda p: "file checked incident",
        lambda p: dict(decision="accept", reason="reviewed"),
        v5.Reservations(),
        dispatch,
        observe,
    )

    def confirm(n):
        if case == "missing":
            return None
        return primary[n] if case == "duplicate" else secondary[n]

    return v6.Filing(contract, inputs, host), data, primary, confirm, writes


def run(k, t, ticket, proposal, arm, state, revision=None):
    legacy = arm in LEGACY
    filing, data, primary, confirm, writes = environment(k, t, legacy)
    task = dict(
        version=7 if legacy else 8,
        episode=k,
        context=t["site"],
        question=ticket,
        probes={n: [x] for n, x in FAULTS.items()},
        budget=2,
    )
    if legacy:
        out = v7.execute(
            task,
            lambda _: proposal,
            lambda n: dict(record=data[n]),
            memory=state,
            learn=True,
            filing=filing,
        )
    else:
        out = v8.execute(
            task,
            lambda _: proposal,
            primary.__getitem__,
            confirm,
            revise=revision,
            memory=state,
            learn=True,
            filing=filing,
            first_only=arm in MATCHED,
        )
    route = [s["skill"] for s in out["trace"]]
    finding = out.get("finding", {})
    check = out.get("confirmation", {})
    update = out.get("feedback") or {}
    return dict(
        path=route,
        skill=finding.get("skill"),
        label=finding.get("label"),
        status=out["status"],
        reason=out.get("reason"),
        writes=len(writes),
        confirm=check.get("status"),
        history=out["history"],
        expert=out["decision"]["expert"],
        quarantine=out["decision"]["quarantine"],
        watch=out["decision"].get("watch", []),
        alarm=update.get("alarm"),
        delivery_alarm=update.get("delivery_alarm"),
        outcome=update.get("outcome"),
        revision=deepcopy(out.get("revisions", [])),
    )
