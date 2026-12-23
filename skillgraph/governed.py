"""Optional v9 routing of v8 diagnostic continuations. All effects remain in v5."""

from copy import deepcopy
from . import v8, v9


def execute(spec, planner, read, confirm, *, policy, invoke, should_revise, **host):
    """Apply a per-mission budget to second and later diagnostic reads only.

    The host supplies the original ranking. If a revision is not justified
    or cannot be admitted, take the next existing diagnostic probe.
    """
    budget = v9.Policy.model_validate(policy)
    events = []
    remaining = budget.max_calls
    tokens = 0
    suspended = False

    def revise(packet):
        nonlocal tokens, remaining, suspended
        fallback = packet["remaining"][0]
        if suspended or not should_revise(deepcopy(packet)):
            events.append(
                dict(
                    route="fixed", reason="suspended" if suspended else "not_requested"
                )
            )
            return fallback

        def validate(choice):
            if choice not in packet["remaining"]:
                raise ValueError("outside remaining")
            return choice

        policy_now = budget.model_copy(
            update=dict(
                max_calls=remaining,
                token_threshold=max(0, budget.token_threshold - tokens),
            )
        )
        item = dict(id="revision", scope="episode", data=packet)
        result = v9.govern(
            [item],
            policy=policy_now,
            local=lambda _: None,
            project=lambda p: {k: p[k] for k in ("question", "checked", "remaining")},
            invoke=invoke,
            validate=validate,
        )
        remaining -= len(result["calls"])
        tokens += result["known_tokens"]
        suspended = bool(result["stopped"])
        r = result["results"]["revision"]
        events.append(
            dict(route=r["status"], reason=r.get("reason"), calls=result["calls"])
        )
        return r.get("value", fallback)

    result = v8.execute(spec, planner, read, confirm, revise=revise, **host)
    result["governor"] = dict(
        events=events,
        known_tokens=tokens,
        calls=budget.max_calls - remaining,
        suspended=suspended,
    )
    return result
