"""Evidence-aware control with bounded model revisions and a fixed action boundary."""

from copy import deepcopy
from typing import Literal
from pydantic import Field
from . import v4, v5, v6, v7
from .evidence_v8 import extract, check_pair, extend


class Delivery(v4.Strict):
    semantic: v7.Tally = Field(default_factory=v7.Tally)
    diagnostic: v7.Tally = Field(default_factory=v7.Tally)
    outcome: v7.Tally = Field(default_factory=v7.Tally)
    pressure: int = Field(default=0, ge=0)
    alarms: int = Field(default=0, ge=0)
    watch: bool = False


class Memory(v4.Strict):
    version: Literal[8] = 8
    routing: v7.Memory = Field(
        default_factory=lambda: v7.Memory(policy=v7.Policy(shock=0.93))
    )
    channels: dict[v4.ID, dict[v5.Digest, dict[v4.ID, Delivery]]] = Field(
        default_factory=dict
    )

    def freeze(self):
        return self.model_copy(deep=True, update={"routing": self.routing.freeze()})

    def signals(self, task):
        return deepcopy(self.channels.get(task.context, {}).get(task.namespace(), {}))


def _mission(spec):
    if (
        not isinstance(spec, dict)
        or spec.get("version") != 8
        or type(spec["version"]) is not int
    ):
        raise ValueError("expected v8")
    return v6.Mission.model_validate(deepcopy(spec) | {"version": 6})


def _plan(task, planner, memory):
    if task.episode in memory.routing.seen:
        raise ValueError("duplicate episode")
    bank = memory.routing.bank(task)
    bank.quarantine = 0
    watch = sorted(n for n, v in memory.signals(task).items() if v.watch)
    packet = dict(
        question=task.question,
        context=task.context,
        menu=v4.menu(task.probes),
        watch=watch,
    )
    proposal = v7._proposal(planner(packet), task)
    decision = v7.decide(bank, memory.routing.policy, proposal)
    decision["watch"] = watch
    return proposal, decision, bank


def preview(spec, planner, *, memory=None):
    task = _mission(spec)
    return _plan(task, planner, memory or Memory())[1]


def report(checked, reporter):
    """One correction, then use checked state even if the second answer is wrong."""
    status = checked["status"]
    packet = dict(
        status=status, reason=checked.get("reason"), finding=checked.get("finding")
    )
    attempts = []
    for _ in range(2):
        try:
            answer = reporter(deepcopy(packet))
        except Exception:
            break
        attempts.append(
            answer if isinstance(answer, str) and len(answer) <= 128 else None
        )
        if attempts[-1] == status:
            return dict(status=status, attempts=attempts, consistent=True)
        packet.update(
            previous=attempts[-1],
            feedback="Label disagrees with checked status. Read the status again.",
        )
    return dict(status=status, attempts=attempts, consistent=False)


def _learn(task, memory, bank, decision, proposal, result, first_only):
    signals = memory.signals(task)
    route = {}
    semantic = None
    diagnostic = None
    outcome = None
    alarm = False
    action = result.get("action", {})
    for i, step in enumerate(result["trace"]):
        name = step["skill"]
        channel = signals.setdefault(name, Delivery())
        if not step["hit"]:
            reward = False
        elif result["confirmation"]["status"] == "confirmed":
            reward = True
        else:
            # Contradictory or missing independent evidence cannot teach a hit.
            continue
        if name == proposal.order[0]:
            semantic = reward
            channel.semantic.observe(reward)
        channel.diagnostic.observe(reward)
        if reward:
            diagnostic = True
        elif diagnostic is None:
            diagnostic = False
        if reward and action.get("observation"):
            if action["status"] == "completed" and action["reason"] == "verified":
                outcome = True
                channel.pressure = 0
                channel.watch = False
            elif action["status"] == "failed" and action["reason"] in (
                "failed",
                "mismatch",
            ):
                outcome = False
                channel.pressure += 1
                if channel.pressure >= 2 and not channel.watch:
                    alarm = True
                    channel.watch = True
                    channel.alarms += 1
            if outcome is not None:
                channel.outcome.observe(outcome)
        if first_only and i:
            continue
        if reward and action.get("status") in ("failed", "unknown"):
            continue
        route[name] = reward
    # Observe diagnostic drift without banning a strategy or applying a shock.
    policy = memory.routing.policy.model_copy(
        update={"shock": memory.routing.policy.retention}
    )
    event = v7._update(bank, policy, decision, route)
    bank.quarantine = 0
    memory.routing.banks.setdefault(task.context, {})[task.namespace()] = bank
    memory.routing.seen.append(task.episode)
    memory.channels.setdefault(task.context, {})[task.namespace()] = signals
    return dict(
        **event,
        semantic=semantic,
        diagnostic=diagnostic,
        outcome=outcome,
        delivery_alarm=alarm,
        route_rewards=route,
    )


def execute(
    spec,
    planner,
    read,
    confirm,
    *,
    revise=None,
    reporter=None,
    memory=None,
    learn=False,
    filing=None,
    first_only=False,
):
    """One diagnostic search, one independent witness, at most one v5 invocation.

    All I/O callbacks belong to the host. A model can only recommend another
    unused probe or report a checked result. No model owns authorization.
    """
    task = _mission(spec)
    if learn and (memory is None or memory.routing.frozen):
        raise ValueError("writable memory required")
    if task.budget < 2:
        raise ValueError("v8 requires a diagnostic budget of at least two")
    if filing:
        contract, required = deepcopy(filing.contract), deepcopy(filing.records)
        if v5.Contract.model_validate(contract).run_id != task.episode:
            raise ValueError("wrong action episode")
        v5.binding(contract, required)
    memory = memory or Memory()
    proposal, decision, bank = _plan(task, planner, memory)
    choice = decision["selected"]
    order = [choice] + [n for n in proposal.order if n != choice]
    inputs = {}
    evidence = {}
    revisions = []

    def inspect(name):
        raw = inputs[name] = deepcopy(read(name))
        source = evidence[name] = extract(raw, task.episode, name)
        return dict(record=source["record"])

    def replan(data):
        packet = dict(
            question=task.question,
            context=task.context,
            previous=order,
            remaining=data["remaining"],
            checked=data["trace"],
            feedback="No positive finding. Reconsider the next check using the observed evidence.",
        )
        try:
            new = revise(deepcopy(packet))
        except Exception:
            new = None
        valid = type(new) is str and new in data["remaining"]
        revisions.append(dict(request=packet, choice=new if valid else None))
        return new if valid else "__invalid__"

    result = v6.execute(
        task.model_dump(),
        lambda _: dict(order=order, confident=proposal.confident),
        inspect,
        replan=replan if revise else None,
    )
    result.update(
        decision=decision,
        history=bank.updates,
        evidence=evidence,
        revisions=revisions,
        feedback=None,
    )
    if result["status"] == "blocked":
        result["status"] = "inconclusive"
    if "finding" in result:
        hit = result["finding"]
        name, label = hit["skill"], hit["label"]
        try:
            witness = deepcopy(confirm(name))
            pair = check_pair(task.episode, name, label, inputs[name], witness)
        except Exception:
            pair = dict(status="inconclusive", reason="missing_or_invalid_witness")
        result["confirmation"] = pair
        if pair["status"] != "confirmed":
            result.update(status=pair["status"], reason=pair["reason"])
        elif filing:
            bound, data = extend(contract, required, name, label, pair)
            action = v5.execute(bound, data, host=filing.host)
            result.update(
                status=action["status"], reason=action["reason"], action=action
            )
    if learn and ("finding" in result or result["status"] == "abstained"):
        result["feedback"] = _learn(
            task, memory, bank, decision, proposal, result, first_only
        )
    if reporter is not None:
        result["report"] = report(result, reporter)
    return result
