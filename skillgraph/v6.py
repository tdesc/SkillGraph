"""Bounded diagnostic synthesis. No model or memory ever owns the action policy."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Callable, Literal

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict
from pydantic import Field, model_validator

from . import v4, v5


class Mission(v4.Strict):
    version: Literal[6]
    episode: v4.ID
    context: v4.ID
    question: v5.Text
    probes: dict[v4.ID, list[v4.ID]] = Field(min_length=1, max_length=23)
    budget: int = Field(ge=1, le=23)

    @model_validator(mode="after")
    def validate_pool(self):
        if self.budget > len(self.probes) or set(self.probes) - v4.CHECKS.keys():
            raise ValueError("invalid Core menu or budget")
        for labels in self.probes.values():
            if (
                len(labels) > 64
                or not labels
                or "unsupported" in labels
                or len(set(labels)) != len(labels)
            ):
                raise ValueError("provide distinct positive result labels")
        return self

    def namespace(self):
        # Changing reward semantics invalidates prior experience.
        return sha256(json.dumps(self.probes, sort_keys=True).encode()).hexdigest()


class Proposal(v4.Strict):
    order: list[v4.ID] = Field(min_length=1, max_length=23)
    confident: bool


class Observation(v4.Strict):
    record: dict
    referral: v4.ID | None = None


class Episode(v4.Strict):
    namespace: v5.Digest
    context: v4.ID
    episode: v4.ID
    proposal: Proposal
    rewards: dict[v4.ID, Literal[0, 1]] = Field(min_length=1, max_length=23)

    @model_validator(mode="after")
    def valid(self):
        names = set(self.proposal.order)
        if (
            len(names) != len(self.proposal.order)
            or set(self.rewards) - names
            or names - v4.CHECKS.keys()
        ):
            raise ValueError("invalid training observation")
        return self


class Memory(v4.Strict):
    version: Literal[1] = 1
    episodes: list[Episode] = Field(default_factory=list)
    frozen: bool = False

    @model_validator(mode="after")
    def unique(self):
        if len({x.episode for x in self.episodes}) != len(self.episodes):
            raise ValueError("duplicate training episode")
        return self

    def freeze(self):
        return self.model_copy(deep=True, update={"frozen": True})

    def peers(self, mission):
        namespace = mission.namespace()
        return [
            e
            for e in self.episodes
            if e.namespace == namespace
            and e.context == mission.context
            and set(e.proposal.order) == mission.probes.keys()
        ]


def portable(history, proposal):
    """Beta(1,1) estimates over attempted probes only, with a semantic ranking prior."""
    scores = {}
    for i, skill in enumerate(proposal.order):
        sample = [e.rewards[skill] for e in history if skill in e.rewards]
        prior = (0.65 if proposal.confident else 0.15) if not i else 0.05 / i
        scores[skill] = (1 + sum(sample)) / (2 + len(sample)) + prior
    return max(scores, key=scores.get)


@dataclass(frozen=True)
class Filing:
    """A trusted application supplies the mandatory v5 contract and grants."""

    contract: dict
    records: dict
    host: v5.Host


def extend(contract, records, skill, label, record):
    """Bind the verified finding to the action without editing any mandatory check."""
    base = v5.Contract.model_validate(deepcopy(contract))
    v5.binding(base.model_dump(), records)
    if "finding" in records or any(c.id == "finding" for c in base.checks):
        raise ValueError("reserved finding")
    base.checks.append(
        v5.Check(id="finding", skill=skill, record="finding", accept=[label])
    )
    spec = base.model_dump()
    data = deepcopy(records) | {"finding": deepcopy(record)}
    v5.binding(spec, data)
    return spec, data


def execute(
    spec,
    planner: Callable,
    read: Callable,
    *,
    memory=None,
    learn=False,
    policy=portable,
    replan=None,
    filing: Filing | None = None,
    static=False,
):
    """Ask the planner once and synthesize a bounded graph as observations arrive.

    The host owns the menu, readers and optional Filing. No reward from planner text.
    Static is a control that commits the entire probe list before any read.
    """
    mission = Mission.model_validate(deepcopy(spec))
    if learn and (memory is None or memory.frozen):
        raise ValueError("learning requires a writable memory")
    if memory is not None and any(
        e.episode == mission.episode for e in memory.episodes
    ):
        raise ValueError("episode already in memory")
    if filing:
        contract, required = deepcopy(filing.contract), deepcopy(filing.records)
        if v5.Contract.model_validate(contract).run_id != mission.episode:
            raise ValueError("run ID differs from mission")
        v5.binding(contract, required)
    menu = v4.menu(mission.probes)
    advice = Proposal.model_validate(
        deepcopy(
            planner(dict(question=mission.question, context=mission.context, menu=menu))
        )
    )
    if set(advice.order) != mission.probes.keys() or len(advice.order) != len(
        mission.probes
    ):
        raise ValueError("proposal must permute the allowed skills")
    history = memory.peers(mission) if memory is not None else []
    choice = (
        policy(deepcopy(history), advice.model_copy(deep=True))
        if history
        else advice.order[0]
    )
    if choice not in mission.probes:
        raise ValueError("memory proposed an unavailable probe")
    queue = [choice] + [n for n in advice.order if n != choice]
    trace = []
    steps = []
    records = {}
    rewards = {}
    hit = None

    def output(status, **details):
        return dict(
            status=status,
            trace=trace,
            steps=steps,
            history=len(history),
            choice=choice,
            **details,
        )

    def acquire(name):
        try:
            observation = Observation.model_validate(deepcopy(read(name)))
        except Exception:
            return None
        slot = f"p{len(steps)}"
        records[slot] = observation.record
        steps.append(
            dict(
                id=slot,
                skill=name,
                record=slot,
                after=[steps[-1]["id"]] if steps and not static else [],
            )
        )
        return observation

    def probe(batch):
        # Each expansion is compiled against the allowlisted Core catalog.
        plan = dict(version=4, unanswered=False, steps=batch)
        return v4.compose(plan, {s["record"]: records[s["record"]] for s in batch})[
            "results"
        ]

    def record(step, row):
        nonlocal hit
        name = step["skill"]
        if row["status"] != "ok" or not any(
            e.get("via") == "core/" + name for e in row.get("evidence", ())
        ):
            return "unverified_probe"
        label = row["result"]
        found = label in mission.probes[name]
        rewards[name] = int(found)
        trace.append(dict(skill=name, label=label, hit=found))
        if found and hit is None:
            hit = (name, label, records[step["record"]])
        return None

    if static:
        for name in queue[: mission.budget]:
            if acquire(name) is None:
                return output("blocked", reason="read_error")
        results = probe(steps)
        for step in steps:
            error = record(step, results[step["id"]])
            if error:
                return output("blocked", reason=error)
    else:

        class Cursor(TypedDict):
            remaining: list[str]
            error: str | None

        def build_node(name):
            def expand(cursor):
                left = cursor["remaining"][1:]
                obs = acquire(name)
                if obs is None:
                    return dict(remaining=[], error="read_error")
                step = steps[-1]
                # Prior nodes have executed. Compile only the new Core fragment.
                error = record(step, probe([dict(step, after=[])])[step["id"]])
                if error or hit or len(steps) >= mission.budget:
                    return dict(remaining=[], error=error)
                suggestion = obs.referral
                if replan is not None:
                    suggestion = replan(
                        dict(
                            remaining=left.copy(),
                            trace=deepcopy(trace),
                            referral=obs.referral,
                        )
                    )
                if suggestion is not None:
                    if suggestion not in left:
                        return dict(remaining=[], error="invalid_replan")
                    trace[-1]["redirect"] = suggestion
                    left.remove(suggestion)
                    left.insert(0, suggestion)
                return dict(remaining=left, error=None)

            return expand

        def next_node(cursor):
            return cursor["remaining"][0] if cursor["remaining"] else END

        graph = StateGraph(Cursor)
        graph.add_edge(START, choice)
        for name in queue:
            graph.add_node(name, build_node(name))
            graph.add_conditional_edges(name, next_node)
        final = graph.compile().invoke(
            dict(remaining=queue, error=None), {"recursion_limit": mission.budget + 2}
        )
        if final["error"]:
            return output("blocked", reason=final["error"])

    if learn:
        memory.episodes.append(
            Episode(
                namespace=mission.namespace(),
                context=mission.context,
                episode=mission.episode,
                proposal=advice,
                rewards=rewards,
            )
        )
    if not hit:
        return output("abstained", reason="budget_exhausted")
    finding = dict(skill=hit[0], label=hit[1])
    if not filing:
        return output("diagnosed", finding=finding)
    spec, data = extend(contract, required, *hit)
    action = v5.execute(spec, data, host=filing.host)
    return output(action["status"], finding=finding, action=action)
