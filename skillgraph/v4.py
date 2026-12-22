"""Version 4 routes structured observations to bounded, read-only Core graphs."""

from functools import lru_cache
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from typing_extensions import TypedDict

from . import core
from .engineering import CHECKS

ID = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,62}$")]
Records = Annotated[dict[ID, dict], Field(min_length=1, max_length=32)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Request(Strict):
    question: Annotated[str, Field(min_length=1, max_length=8192, pattern=r"\S")]
    records: Records


class Step(Strict):
    id: ID
    skill: ID
    record: ID
    after: list[ID] = Field(default_factory=list, max_length=32)
    when: dict[ID, ID] = Field(default_factory=dict, max_length=32)
    claim: ID | None = None

    @property
    def parents(self):
        return sorted(set(self.after) | set(self.when))


class Plan(Strict):
    version: Literal[4]
    steps: list[Step] = Field(max_length=32)
    unanswered: bool

    @model_validator(mode="after")
    def check_plan(self):
        ids = {s.id for s in self.steps}
        if len(ids) != len(self.steps):
            raise ValueError("duplicate step ID")
        if not ids and not self.unanswered:
            raise ValueError("an empty plan must abstain")
        for s in self.steps:
            if s.skill not in CHECKS:
                raise ValueError(f"unknown Core skill {s.skill}")
            if set(s.parents) - ids:
                raise ValueError(f"unknown dependency for {s.id}")
        try:
            tuple(
                TopologicalSorter({s.id: s.parents for s in self.steps}).static_order()
            )
        except CycleError as exc:
            raise ValueError("cyclic dependencies") from exc
        return self


@lru_cache(maxsize=1)
def _descriptions():
    return {row["name"].split("/")[1]: row["description"] for row in core.catalog()}


def menu(names=None):
    """Expose contracts, never graph decisions or bundled examples."""
    entries = {}
    for name, (schema, _) in sorted(CHECKS.items()):
        if names is not None and name not in names:
            continue
        fields = schema.model_fields
        entry = dict(description=_descriptions()[name], fields=list(fields))
        optional = [k for k, field in fields.items() if not field.is_required()]
        if optional:
            entry["optional"] = optional
        entries[name] = entry
    return entries


def candidates(records):
    """Strictly validate nested types. Do not equate compatible data with intent."""
    options = {}
    for key, data in records.items():
        matches = []
        for name, (schema, _) in sorted(CHECKS.items()):
            if not data.keys() <= schema.model_fields.keys():
                continue
            try:
                schema.model_validate(data)
            except ValidationError:
                continue
            matches.append(name)
        options[key] = matches
    return options


def propose(request):
    req = Request.model_validate(request)
    options = candidates(req.records)
    return dict(
        **req.model_dump(),
        candidates=options,
        menu=menu({n for group in options.values() for n in group}),
    )


def route(request, selector=None):
    """The host supplies a semantic selector or receives a proposal for review."""
    packet = propose(request)
    if selector is None:
        return packet
    options = {k: tuple(v) for k, v in packet["candidates"].items()}
    plan = Plan.model_validate(selector(packet))
    for step in plan.steps:
        if step.skill not in options.get(step.record, ()):
            raise ValueError(f"ineligible selection for {step.id}")
    return plan.model_dump()


@lru_cache(maxsize=32)
def _graph(name):
    return core.compile_core("core/" + name)


def _merge(left, right):
    if left.keys() & right.keys():
        raise ValueError("repeated result")
    return {**left, **right}


class Input(TypedDict):
    records: Records


class State(Input, total=False):
    results: Annotated[dict, _merge]
    status: str
    conflicts: dict
    unanswered: bool


def _node(step):
    def execute(state):
        prior = state.get("results", {})
        row = dict(skill=step.skill, record=step.record)
        if any(prior[p]["status"] == "skipped" for p in step.parents):
            row.update(status="skipped")
        elif any(prior[p]["status"] != "ok" for p in step.parents):
            row.update(status="blocked")
        elif any(prior[p]["result"] != label for p, label in step.when.items()):
            row.update(status="skipped")
        elif step.record not in state["records"]:
            row.update(status="missing_input")
        else:
            data = state["records"][step.record]
            graph = _graph(step.skill)
            try:
                CHECKS[step.skill][0].model_validate(data)
                child = graph.invoke({"input": data})
            except ValueError:
                row.update(status="invalid_input")
            else:
                label = child["facts"]["result"]
                row.update(
                    status="unsupported" if label == "unsupported" else child["status"],
                    result=label,
                    evidence=child["facts"]["evidence"],
                )
        return {"results": {step.id: row}}

    return execute


def _finish(plan, state):
    rows = state.get("results", {})
    claims = {}
    complete = 0
    unsupported = False
    failed = False
    for s in plan.steps:
        row = rows[s.id]
        if row["status"] == "ok":
            complete += 1
            if s.claim:
                claims.setdefault(s.claim, {})[s.id] = row["result"]
        elif row["status"] == "unsupported":
            unsupported = True
        elif row["status"] not in ("skipped", "blocked"):
            failed = True
    conflicts = {k: v for k, v in claims.items() if len(set(v.values())) > 1}
    unanswered = plan.unanswered or unsupported
    if conflicts:
        status = "conflict"
    elif not complete:
        status = "failed" if failed else "unsupported"
    else:
        status = "partial" if failed or unanswered else "ok"
    return dict(status=status, conflicts=conflicts, unanswered=unanswered)


def compile_plan(spec):
    """Compile a closed v4 DAG. Each node is one previously reviewed Core operation."""
    plan = Plan.model_validate(spec)
    g = StateGraph(State, input_schema=Input)

    def prepare(state):
        return {
            "records": Request(
                question="Execute plan", records=state.get("records")
            ).records
        }

    g.add_node("prepare", prepare)
    g.add_edge(START, "prepare")
    g.add_node("finish", lambda state: _finish(plan, state))
    leaves = {s.id for s in plan.steps}
    for s in plan.steps:
        g.add_node("run_" + s.id, _node(s))
        leaves.difference_update(s.parents)
    for s in plan.steps:
        parents = ["run_" + p for p in s.parents]
        g.add_edge(parents or "prepare", "run_" + s.id)
    g.add_edge(["run_" + k for k in sorted(leaves)] or "prepare", "finish")
    g.add_edge("finish", END)
    return g.compile().with_config(recursion_limit=40)


def compose(spec, records):
    req = Request(question="Execute plan", records=records)
    plan = Plan.model_validate(spec)
    state = compile_plan(plan.model_dump()).invoke(
        {"records": req.records}, {"recursion_limit": 40}
    )
    return dict(
        status=state["status"],
        unanswered=state["unanswered"],
        conflicts=state["conflicts"],
        results={s.id: state["results"][s.id] for s in plan.steps},
    )
