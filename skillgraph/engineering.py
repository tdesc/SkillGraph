"""Pure checks on supplied observations. No filesystem, agent or service calls."""

from datetime import datetime
from inspect import Parameter, signature
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from .operators import same_value

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
Count = Annotated[int, Field(ge=0)]
Names = Annotated[list[Text], Field(min_length=1)]
CHECKS = {}


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


def check(name):
    """Build the CLI schema and runtime validator from the same typed arguments."""

    def register(fn):
        fields = {
            k: (v.annotation, ... if v.default is Parameter.empty else v.default)
            for k, v in signature(fn).parameters.items()
        }
        schema = create_model(fn.__name__ + "_input", __base__=Observation, **fields)
        CHECKS[name] = (schema, fn)
        return fn

    return register


def evaluate(kind, data):
    schema, fn = CHECKS[kind.removeprefix("core/")]
    row = schema.model_validate(data)
    result, evidence = fn(**dict(row))
    return "checked", dict(result=result, **evidence)


@check("fable-review")
def review(claims: Names, observed: list[Text], contradicted: list[Text]):
    conflicts = sorted(set(claims) & set(contradicted))
    gaps = sorted(set(claims) - set(observed) - set(conflicts))
    return (
        "contradicted" if conflicts else "unverified" if gaps else "supported"
    ), dict(conflicts=conflicts, missing=gaps)


@check("swe-repair-cycle")
def repair(
    reproduced: bool,
    focused: bool,
    callers: bool,
    regression: bool,
    live_required: bool,
    live_verified: bool,
):
    for step, passed in [
        ("reproduce", reproduced),
        ("fix", focused),
        ("inspect_callers", callers),
        ("add_regression", regression),
        ("verify_runtime", not live_required or live_verified),
    ]:
        if not passed:
            return step, dict(first_gap=step)
    return "verified", {}


@check("nla-operator-critic")
def critic(
    action: Text,
    allowed: list[Text],
    required: Names,
    evidence: list[Text],
    expected: Text,
    observed: Text | None,
):
    missing = sorted(set(required) - set(evidence))
    if action not in allowed:
        return "blocked", dict(action=action)
    if missing:
        return "hold", dict(missing=missing)
    if observed is None:
        return "await_observation", {}
    return ("confirmed" if observed == expected else "mismatch"), dict(
        expected=expected, observed=observed
    )


@check("playwright")
def browser(
    snapshot_revision: Count,
    page_revision: Count,
    target: Text,
    matches: list[Text],
    visible: bool,
):
    count = matches.count(target)
    if snapshot_revision != page_revision:
        return "refresh_snapshot", {}
    if count != 1:
        return ("ambiguous" if count else "missing"), dict(matches=count)
    return ("located" if visible else "hidden"), dict(matches=count)


@check("coordinate-agent-tests")
def coordinate(request: Text, revision: Text, active: dict[Text, Text], slots: Count):
    if active.get(request) == revision:
        return "join_existing", dict(revision=revision)
    if request in active or len(active) >= slots:
        return "wait", dict(active=len(active))
    return "request_slot", dict(available=slots - len(active))


@check("audit-architecture-conformance")
def architecture(
    owner: Text,
    writer: Text,
    produced: Text,
    consumed: Text | None,
    revision: Text,
    read_revision: Text | None,
):
    if writer != owner:
        return "wrong_owner", dict(writer=writer)
    if consumed is None or read_revision is None:
        return "unobserved", {}
    if revision != read_revision:
        return "stale", dict(read_revision=read_revision)
    return ("conforms" if produced == consumed else "projection_mismatch"), dict(
        consumed=consumed
    )


@check("hypothesis-driven-closed-loop")
def hypotheses(predictions: dict[Text, Text], observation: Text | None):
    if not predictions:
        return "unsupported", dict(reason="no_predictions")
    if observation is None:
        return "probe", {}
    survivors = sorted(k for k, v in predictions.items() if v == observation)
    return (
        "refuted"
        if not survivors
        else "indistinguishable"
        if len(survivors) > 1
        else "candidate"
    ), dict(survivors=survivors)


@check("why-is-that")
def explain(chain: Names, witnessed: list[Text]):
    for i, link in enumerate(chain):
        if link not in witnessed:
            return "gap", dict(first_missing=link, prefix=chain[:i])
    return "documented", dict(prefix=chain)


@check("nobody-asked")
def scope(
    proposed: Names,
    requested: list[Text],
    prerequisites: list[Text],
    external: list[Text],
    authorized: list[Text],
):
    extra = sorted(set(proposed) - set(requested) - set(prerequisites))
    pending = sorted(set(proposed).intersection(external) - set(authorized))
    return (
        "proposal_only" if extra else "needs_permission" if pending else "in_scope"
    ), dict(extra=extra, pending=pending)


@check("wasted-time")
def canary(
    elapsed: Count,
    budget: Count,
    activated: bool,
    baseline: Text,
    treatment: Text,
    outcome: Text | None,
):
    if not activated:
        return "inactive", {}
    if baseline == treatment:
        return "no_contrast", {}
    if outcome is not None:
        return "assess", dict(outcome=outcome)
    return ("stop" if elapsed >= budget else "await_signal"), dict(
        remaining=max(0, budget - elapsed)
    )


@check("unnecessary-gate-audit")
def gate(paths: dict[Text, Text], mandatory: bool):
    if len(paths) < 2:
        return "insufficient", {}
    distinct = len(set(paths.values()))
    return ("retain" if mandatory or distinct > 1 else "redundant_candidate"), dict(
        distinct_paths=distinct
    )


@check("closed-loop-verifier")
def intervention(
    matched: bool,
    baseline: bool,
    cut: bool,
    sham: bool,
    restored: bool,
    read_observed: bool,
):
    if not matched or not baseline:
        return "invalid_experiment", {}
    if not read_observed or not sham or not restored:
        return "inconclusive", {}
    return ("no_detected_dependency" if cut else "dependency_supported"), {}


@check("human-readable")
def edit(before: Text, after: Text, preserve: Names):
    absent = [x for x in preserve if x not in before]
    missing = [x for x in preserve if x not in after]
    return (
        "check_source" if absent else "lost_detail" if missing else "literals_retained"
    ), dict(absent=absent, missing=missing)


class Usage(Observation):
    call: Text
    input_tokens: Count
    output_tokens: Count
    used: bool


@check("llm-cost-tracker")
def cost(
    calls: Annotated[list[Usage], Field(min_length=1)],
    input_per_million: Count,
    output_per_million: Count,
):
    unique = {}
    for row in calls:
        if row.call in unique and unique[row.call] != row:
            return "conflicting_usage", dict(call=row.call)
        unique[row.call] = row
    incoming = sum(c.input_tokens for c in unique.values())
    outgoing = sum(c.output_tokens for c in unique.values())
    return "accounted", dict(
        calls=len(unique),
        input_tokens=incoming,
        output_tokens=outgoing,
        unused_output_tokens=sum(
            c.output_tokens for c in unique.values() if not c.used
        ),
        cost_microunits=incoming * input_per_million + outgoing * output_per_million,
    )


@check("git-pr-velocity")
def velocity(
    goal_received: Text,
    base_adopted: Text,
    pr_opened: Text | None,
    checks: Literal["passed", "failed", "unknown"],
):
    times = [
        datetime.fromisoformat(x)
        for x in (goal_received, base_adopted, pr_opened)
        if x is not None
    ]
    if any(t.utcoffset() is None for t in times) or times != sorted(times):
        raise ValueError("ordered timestamps with timezone offsets required")
    if not pr_opened:
        return "not_opened", {}
    return "measured", dict(
        seconds=(times[-1] - times[0]).total_seconds(),
        setup_seconds=(times[1] - times[0]).total_seconds(),
        checks=checks,
    )


class Run(Observation):
    context: Text
    setting: Text
    argument: Text | None
    effect: Text | None


@check("silent-unwired")
def wiring(a: Run, b: Run, expected_change: bool | None = True):
    # The original contract requires a known argument contrast when omitted.
    if a.context != b.context or a.setting == b.setting:
        return "incomparable", {}
    if expected_change is False:
        return "unsupported", dict(reason="no_expected_contrast")
    if expected_change is None:
        return "inconclusive", dict(reason="unknown_contrast")
    if a.argument is None or b.argument is None:
        return "inconclusive", dict(reason="unobserved_argument")
    if a.argument == b.argument:
        return "unwired", dict(boundary="argument")
    if a.effect is None or b.effect is None:
        return "inconclusive", dict(reason="unobserved_effect")
    return ("effect_observed" if a.effect != b.effect else "inconclusive"), dict(
        boundary="effect"
    )


class Attempt(Observation):
    id: Text
    parent: Text | None
    start: Count
    end: Count
    verified: bool


@check("agent-session-audit")
def session(attempts: Annotated[list[Attempt], Field(min_length=1)]):
    ids = {x.id: x for x in attempts}
    if len(ids) != len(attempts) or any(x.end < x.start for x in attempts):
        raise ValueError("unique attempts and ordered intervals required")
    for x in attempts:
        if x.parent is not None and (
            x.parent not in ids or ids[x.parent].start > x.start
        ):
            return "broken_handoff", dict(child=x.id)
    seen = set()
    for x in attempts:
        path = set()
        while x.id not in seen:
            if x.id in path:
                return "cycle", dict(attempt=x.id)
            path.add(x.id)
            if x.parent is None:
                break
            x = ids[x.parent]
        seen.update(path)
    return "summarized", dict(
        wall=max(x.end for x in attempts) - min(x.start for x in attempts),
        work=sum(x.end - x.start for x in attempts),
        verified=sum(x.verified for x in attempts),
    )


@check("causal-chain-test-audit")
def causal(
    episode: Text,
    witness_episode: Text,
    real_consumer: bool,
    baseline: bool,
    mutation: bool,
    restored: bool,
):
    if episode != witness_episode or not real_consumer:
        return "unlinked", {}
    if not baseline or not restored:
        return "invalid_control", {}
    return ("blind_test" if mutation else "sensitive"), {}


@check("skill-router")
def route(available: list[Text], explicit: list[Text], candidates: list[Text]):
    unavailable = [x for x in explicit if x not in available]
    if unavailable:
        return "missing_requested", dict(missing=unavailable)
    options = list(dict.fromkeys(x for x in candidates if x in available))
    if explicit:
        return "explicit", dict(selected=explicit)
    return (
        "selected" if len(options) == 1 else "ambiguous" if options else "none"
    ), dict(matches=options)


@check("graph-risk-repair")
def risk(events: Names):
    terminal = False
    approved = False
    dispatched = False
    observed = False
    for i, event in enumerate(events):
        if terminal:
            return "after_terminal", dict(index=i)
        if event in {"approve", "reject"} and dispatched:
            return "late_decision", dict(index=i)
        if event == "approve":
            approved = True
        elif event == "reject":
            terminal = True
        elif event == "dispatch":
            if not approved or dispatched:
                return "invalid_dispatch", dict(index=i)
            dispatched = True
        elif event == "observed":
            if not dispatched:
                return "orphan_result", dict(index=i)
            observed = True
        elif event == "success":
            if not observed:
                return "unproven_success", dict(index=i)
            terminal = True
        else:
            raise ValueError("unknown graph event")
    return ("terminal" if terminal else "pending"), {}


class Boundary(Observation):
    name: Text
    episode: Text
    expected: Text
    observed: Text | None


@check("first-causal-break-hunter")
def boundary(chain: Annotated[list[Boundary], Field(min_length=1)]):
    for item in chain:
        if item.episode != chain[0].episode or item.observed is None:
            return "gap", dict(boundary=item.name)
        if item.expected != item.observed:
            return "first_divergence", dict(boundary=item.name)
    return "intact", {}


@check("schema-contract-audit")
def schema_contract(
    version: Text, read_version: Text, required: Names, sent: dict, received: dict
):
    if version != read_version:
        return "version_mismatch", {}
    for name in required:
        if name not in sent:
            return "missing_at_source", dict(field=name)
        if name not in received:
            return "dropped", dict(field=name)
        if not same_value(sent[name], received[name]):
            return "changed", dict(field=name)
    return "preserved", {}


@check("circuit-breaker")
def breaker(
    attempts: Count,
    new_hypothesis: bool,
    elapsed_min: Count,
    budget_min: Count,
    delivered: bool,
    blocker: Text | None,
):
    if delivered:
        return "delivered", {}
    if blocker:
        return "blocked", dict(blocker=blocker)
    if attempts >= 2 and not new_hypothesis:
        return "stop_repeating", {}
    return ("timebox" if elapsed_min > budget_min else "continue"), {}
