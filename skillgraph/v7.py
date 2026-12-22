"""Context-local adaptive routing. The action boundary is still owned by v5."""

from copy import deepcopy
from typing import Literal
from pydantic import Field, model_validator
from typing_extensions import Annotated
from . import v4, v5, v6

Rate = Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
Count = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Policy(v4.Strict):
    detect: bool = True
    forget: bool = True
    compete: bool = True
    retention: Rate = 0.93
    shock: Rate = 0.12
    threshold: int = Field(default=3, ge=2, le=20)
    cooldown: int = Field(default=2, ge=1, le=20)

    @model_validator(mode="after")
    def check_rates(self):
        if self.shock > self.retention:
            raise ValueError("alarm retention exceeds normal retention")
        return self


class Tally(v4.Strict):
    hits: Count = 0.0
    misses: Count = 0.0

    def rate(self):
        return (1 + self.hits) / (2 + self.hits + self.misses)

    def discount(self, r):
        self.hits *= r
        self.misses *= r

    def observe(self, hit):
        if hit:
            self.hits += 1
        else:
            self.misses += 1


Expert = Literal["semantic", "long", "fast"]


class Bank(v4.Strict):
    long: dict[v4.ID, Tally] = Field(default_factory=dict)
    fast: dict[v4.ID, Tally] = Field(default_factory=dict)
    scores: dict[Expert, Tally] = Field(default_factory=dict)
    anchor: v4.ID | None = None
    pressure: int = Field(default=0, ge=0)
    quarantine: int = Field(default=0, ge=0)
    alarms: int = Field(default=0, ge=0)
    updates: int = Field(default=0, ge=0)


class Memory(v4.Strict):
    version: Literal[7] = 7
    policy: Policy = Field(default_factory=Policy)
    frozen: bool = False
    banks: dict[v4.ID, dict[v5.Digest, Bank]] = Field(default_factory=dict)
    seen: list[v4.ID] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent(self):
        counts = sum(b.updates for scope in self.banks.values() for b in scope.values())
        if len(set(self.seen)) != len(self.seen) or counts != len(self.seen):
            raise ValueError("invalid or duplicate episode history")
        return self

    def freeze(self):
        return self.model_copy(deep=True, update={"frozen": True})

    def bank(self, mission):
        return (
            self.banks.get(mission.context, {})
            .get(mission.namespace(), Bank())
            .model_copy(deep=True)
        )


def _vote(table, proposal, fast=False):
    """Match v6's semantic prior on cumulative observations in the all-off control."""
    scores = {}
    for i, name in enumerate(proposal.order):
        prior = (0.65 if proposal.confident else 0.15) if not i else 0.05 / i
        scores[name] = table.get(name, Tally()).rate() + prior * (0.5 if fast else 1)
    return max(scores, key=scores.get)


def decide(bank, policy, proposal):
    votes = dict(
        semantic=proposal.order[0],
        long=_vote(bank.long, proposal),
        fast=_vote(bank.fast, proposal, True),
    )
    # Prefer the cumulative estimate on a tie. After an alarm quarantine it.
    eligible = ["long", "semantic", "fast"] if policy.compete else ["long"]
    if policy.detect and bank.quarantine:
        eligible = ["semantic", "fast"] if policy.compete else ["semantic"]

    def score(name):
        bonus = 0.35 if name == "semantic" and proposal.confident else 0
        return bank.scores.get(name, Tally()).rate() + bonus

    winner = max(eligible, key=score)
    return dict(
        votes=votes,
        expert=winner,
        selected=votes[winner],
        quarantine=bank.quarantine,
        scores={n: score(n) for n in votes},
        prior_updates=bank.updates,
    )


def _alert(bank, policy, rewards):
    if not policy.detect:
        return False
    if bank.quarantine:
        bank.quarantine -= 1
        return False
    anchor = bank.anchor
    if anchor is None:
        return False
    if rewards.get(anchor):
        bank.pressure = max(0, bank.pressure - 2)
    elif anchor in rewards or any(rewards.values()):
        # A different verified finding is evidence of a changed mix. It does
        # not generate a negative reward for an uninspected probe.
        bank.pressure += 1
    if bank.pressure < policy.threshold:
        return False
    bank.anchor = None
    bank.pressure = 0
    bank.quarantine = policy.cooldown
    bank.alarms += 1
    return True


def _update(bank, policy, decision, rewards):
    alarm = _alert(bank, policy, rewards)
    retention = (policy.shock if alarm else policy.retention) if policy.forget else 1.0
    # The fast expert always uses a short trace. F controls long memory and
    # expert reliability, never the chosen strategy's access to evidence.
    for table, factor in (
        (bank.long, retention),
        (bank.fast, 0.55),
        (bank.scores, retention),
    ):
        for t in table.values():
            t.discount(factor)
    for name, hit in rewards.items():
        for table in (bank.long, bank.fast):
            table.setdefault(name, Tally()).observe(hit)
    for expert, probe in decision["votes"].items():
        if probe in rewards:
            bank.scores.setdefault(expert, Tally()).observe(rewards[probe])
    if policy.detect and not bank.quarantine and bank.anchor is None:
        candidates = [
            n for n, t in bank.long.items() if t.hits >= 2.5 and t.rate() >= 0.58
        ]
        if candidates:
            bank.anchor = max(sorted(candidates), key=lambda n: bank.long[n].hits)
    bank.updates += 1
    return dict(
        alarm=alarm, retained=retention, pressure=bank.pressure, anchor=bank.anchor
    )


def _mission(spec):
    if (
        not isinstance(spec, dict)
        or spec.get("version") != 7
        or type(spec["version"]) is not int
    ):
        raise ValueError("expected a v7 mission")
    return v6.Mission.model_validate(deepcopy(spec) | {"version": 6})


def _proposal(raw, mission):
    proposal = v6.Proposal.model_validate(deepcopy(raw))
    if set(proposal.order) != mission.probes.keys() or len(proposal.order) != len(
        mission.probes
    ):
        raise ValueError("invalid proposal")
    return proposal


def preview(spec, planner, *, memory=None):
    """Select the first probe without receiving an observation or action host."""
    m = _mission(spec)
    memory = memory if memory is not None else Memory()
    if m.episode in memory.seen:
        raise ValueError("episode already in memory")
    packet = dict(question=m.question, context=m.context, menu=v4.menu(m.probes))
    return decide(memory.bank(m), memory.policy, _proposal(planner(packet), m))


def execute(spec, planner, read, *, memory=None, learn=False, replan=None, filing=None):
    """Run a v7 mission. A checked first hit or exhausted budget can teach routing."""
    mission = _mission(spec)
    if learn and (memory is None or memory.frozen):
        raise ValueError("learning requires a writable memory")
    memory = memory if memory is not None else Memory()
    if mission.episode in memory.seen:
        raise ValueError("episode already in memory")
    bank = memory.bank(mission)
    decision = {}

    def plan(packet):
        proposal = _proposal(planner(packet), mission)
        decision.update(decide(bank, memory.policy, proposal))
        name = decision["selected"]
        return dict(
            order=[name] + [x for x in proposal.order if x != name],
            confident=proposal.confident,
        )

    outcome = v6.execute(mission.model_dump(), plan, read, replan=replan, filing=filing)
    feedback = None
    if learn and ("finding" in outcome or outcome["status"] == "abstained"):
        rewards = {item["skill"]: item["hit"] for item in outcome["trace"]}
        feedback = _update(bank, memory.policy, decision, rewards)
        memory.banks.setdefault(mission.context, {})[mission.namespace()] = bank
        memory.seen.append(mission.episode)
    outcome.update(
        history=bank.updates - int(feedback is not None),
        decision=decision,
        feedback=feedback,
    )
    return outcome
