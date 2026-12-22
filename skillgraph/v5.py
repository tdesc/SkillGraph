"""Host-owned execution boundary around mandatory Engineering Core checks."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from threading import Lock
from typing import Annotated, Callable, Literal

from langgraph.graph import END, START, StateGraph
from pydantic import Field, model_validator
from typing_extensions import TypedDict

from . import adaptive, v4

Text = Annotated[str, Field(min_length=1, max_length=1024, pattern=r"\S")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Check(v4.Step):
    accept: list[v4.ID] = Field(min_length=1, max_length=64)


class Contract(v4.Strict):
    version: Literal[5]
    run_id: v4.ID
    action: v4.ID
    target: Text
    revision: Text
    expected: Text
    question: adaptive.Question
    required: list[Text] = Field(min_length=1, max_length=64)
    checks: list[Check] = Field(min_length=1, max_length=32)
    max_revisions: int = Field(default=2, ge=0, le=2)
    explain: bool = False

    def plan(self):
        return dict(
            version=4,
            unanswered=False,
            steps=[s.model_dump(exclude={"accept"}) for s in self.checks],
        )

    @model_validator(mode="after")
    def valid(self):
        v4.Plan.model_validate(self.plan())
        if len(set(self.required)) != len(self.required):
            raise ValueError("duplicate prerequisites")
        if any("unsupported" in c.accept for c in self.checks):
            raise ValueError("unsupported cannot be accepted")
        return self


class Grant(v4.Strict):
    """Only supplied by a trusted host. A digest identifies a request, never authority."""

    binding: Digest
    verified: list[Text] = Field(max_length=64)


class Verdict(v4.Strict):
    decision: Literal["accept", "revise", "block"]
    reason: Text


class Readback(v4.Strict):
    binding: Digest
    receipt: Text
    status: Literal["pending", "failed", "completed"]
    observed: Text | None


class Reservations:
    """Share one instance across invocations. Replace with durable CAS in production."""

    def __init__(self):
        self._lock = Lock()
        self._ids = set()

    def __call__(self, run_id, binding):
        with self._lock:
            if run_id in self._ids:
                return False
            self._ids.add(run_id)
            return True


@dataclass(frozen=True)
class Host:
    authorize: Callable[[dict], dict | None]
    propose: Callable[[dict], str]
    review: Callable[[dict], dict]
    reserve: Callable[[str, str], bool]
    dispatch: Callable[[dict], object]
    observe: Callable[[dict], dict | None]


def _snapshot(spec, records):
    # Detach all caller-owned nested values before validating or passing to callbacks.
    contract = Contract.model_validate(deepcopy(spec))
    payload = v4.Request(question=contract.question, records=deepcopy(records)).records
    if set(payload) != {c.record for c in contract.checks}:
        raise ValueError("provide exactly the records referenced by the contract")
    request = dict(contract=contract.model_dump(), records=payload)
    raw = json.dumps(request, sort_keys=True, allow_nan=False, separators=(",", ":"))
    if json.loads(raw) != request:
        raise ValueError("records must be JSON values with string keys")
    return contract, request, sha256(raw.encode()).hexdigest()


def binding(spec, records):
    """Pin these exact inputs in an independently approved host policy."""
    return _snapshot(spec, records)[2]


class _State(TypedDict, total=False):
    trace: list[dict]
    checks: dict
    status: str
    reason: str
    note: str
    revisions: int
    feedback: str
    observation: dict


def execute(
    spec,
    records,
    *,
    host: Host | None = None,
    mode: Literal["graph", "adaptive"] = "graph",
):
    """Invoke a fresh, closed state machine. Without a Host this is a pure preview."""
    if mode not in ("graph", "adaptive"):
        raise ValueError("unknown delivery mode")
    policy, request, pin = _snapshot(spec, records)
    graph = StateGraph(_State)

    def packet(s):
        return deepcopy(
            dict(
                **request,
                binding=pin,
                results=s["checks"]["results"],
                proposal=s.get("note"),
                revisions=s["revisions"],
                feedback=s.get("feedback"),
            )
        )

    def checks(s):
        plan = policy.plan()
        if mode == "adaptive":
            # Never delegate an effect-bearing prerequisite to an unverified text answer.
            out = adaptive.adaptive(
                dict(question=policy.question, records=request["records"]),
                lambda _: dict(**plan, explain=policy.explain),
                execute=True,
            )
        else:
            out = dict(mode="graph", **v4.compose(plan, request["records"]))
        for step in policy.checks:
            row = out["results"][step.id]
            if (
                row["status"] != "ok"
                or row["result"] not in step.accept
                or not any(
                    e.get("via") == "core/" + step.skill
                    for e in row.get("evidence", ())
                )
            ):
                return dict(checks=out, status="blocked", reason="check:" + step.id)
        if out["status"] != "ok" or out["unanswered"]:
            return dict(checks=out, status="blocked", reason=out["status"])
        if host is None:
            return dict(checks=out, status="preview", reason="no_host")
        return dict(checks=out)

    def authorize(s):
        raw = host.authorize(packet(s))
        if raw is None:
            return dict(status="blocked", reason="no_grant")
        grant = Grant.model_validate(raw)
        if grant.binding != pin:
            return dict(status="blocked", reason="different_request")
        if set(policy.required) - set(grant.verified):
            return dict(status="blocked", reason="missing_evidence")
        return {}

    def propose(s):
        note = host.propose(packet(s))
        if not isinstance(note, str) or not note.strip() or len(note) > 4096:
            return dict(status="blocked", reason="invalid_proposal")
        return dict(note=note)

    def review(s):
        verdict = Verdict.model_validate(host.review(packet(s)))
        if verdict.decision == "block":
            return dict(
                status="blocked", reason="critic_block", feedback=verdict.reason
            )
        if verdict.decision == "revise":
            if s["revisions"] >= policy.max_revisions:
                return dict(
                    status="blocked", reason="revision_limit", feedback=verdict.reason
                )
            return dict(
                status="revise", revisions=s["revisions"] + 1, feedback=verdict.reason
            )
        return dict(status="accepted", feedback=verdict.reason)

    def reserve(s):
        if host.reserve(policy.run_id, pin) is not True:
            return dict(status="blocked", reason="not_reserved")
        return {}

    def dispatch(s):
        # Only the frozen action is executable. Free-form notes are advisory.
        host.dispatch(
            dict(
                **deepcopy(request),
                binding=pin,
                results=deepcopy(s["checks"]["results"]),
            )
        )
        return {}

    def observe(s):
        receipt = host.observe(packet(s))
        if receipt is None:
            return dict(status="unknown", reason="no_readback")
        observed = Readback.model_validate(receipt)
        if observed.binding != pin:
            return dict(status="unknown", reason="unrelated_readback")
        info = dict(observation=observed.model_dump())
        if observed.status != "completed":
            return dict(
                **info,
                status="failed" if observed.status == "failed" else "unknown",
                reason=observed.status,
            )
        if observed.observed != policy.expected:
            return dict(**info, status="failed", reason="mismatch")
        return dict(**info, status="completed", reason="verified")

    def instrument(fn):
        name = fn.__name__

        def node(s):
            try:
                result = fn(s)
            except Exception:
                # A transport error after reservation must never trigger automatic replay.
                result = dict(
                    status="unknown" if name in ("dispatch", "observe") else "blocked",
                    reason=name + "_error",
                )
            event = dict(step=name, outcome=result.get("status", "ok"))
            return dict(status="running") | result | dict(trace=[*s["trace"], event])

        return node

    def route(next_step):
        def choose(s):
            if s["status"] == "revise":
                return "propose"
            return next_step if s["status"] in ("running", "accepted") else END

        return choose

    nodes = [checks, authorize, propose, review, reserve, dispatch, observe]
    graph.add_edge(START, "checks")
    for fn in nodes:
        graph.add_node(fn.__name__, instrument(fn))
    for fn, next_fn in zip(nodes, nodes[1:]):
        graph.add_conditional_edges(fn.__name__, route(next_fn.__name__))
    graph.add_edge("observe", END)
    state = graph.compile().invoke(dict(trace=[], revisions=0), {"recursion_limit": 16})
    return dict(binding=pin, run_id=policy.run_id, **state)
