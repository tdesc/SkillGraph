"""Generate hidden incidents independently of the models and executor."""

import random

MENU = {
    "fable-review": "claim contradicted by observations",
    "nla-operator-critic": "required approval evidence missing",
    "audit-architecture-conformance": "consumer reads an obsolete revision",
    "schema-contract-audit": "field lost in transport",
    "graph-risk-repair": "completion announced before observation",
}
FAULTS = dict(
    zip(MENU, ["contradicted", "hold", "stale", "dropped", "unproven_success"])
)
SITES = ["opal", "umber", "jade", "ivory", "azure"]
THEMES = [
    "bakery",
    "ice rink",
    "air freight",
    "laundry",
    "school",
    "furniture shop",
    "concert venue",
    "warehouse",
    "clinic bookings",
    "film studio",
    "seed bank",
    "rail yard",
    "robotics lab",
    "surf club",
    "printing press",
    "aquarium",
    "telescope array",
    "wind farm",
    "hotel",
    "recycling plant",
]


def scenarios():
    rng = random.Random(612221)
    names = list(MENU)
    order = names.copy()
    rng.shuffle(order)
    out = {}
    for batch, theme in enumerate(THEMES):
        phase = "train" if batch < 10 else "transfer" if batch < 18 else "shift"
        pairs = [(s, v) for s in SITES for v in [True, False]]
        rng.shuffle(pairs)
        for i, (site, vague) in enumerate(pairs):
            k = f"k{batch * 10 + i:03}"
            primary = order[(SITES.index(site) + int(phase == "shift")) % 5]
            fault = (
                primary
                if rng.random() < 0.6
                else rng.choice([n for n in names if n != primary])
            )
            links = {}
            if rng.random() < 0.5:
                for n in names:
                    if n != fault:
                        links[n] = (
                            fault
                            if rng.random() < 0.75
                            else rng.choice([m for m in names if m not in (n, fault)])
                        )
            out[k] = dict(
                site=site,
                phase=phase,
                theme=theme,
                vague=vague,
                fault=fault,
                links=links,
            )
    return out


def records(k, fault):
    a, b, c, d, e = MENU
    token = "trace-" + k
    return {
        a: dict(
            claims=[token],
            observed=[] if fault == a else [token],
            contradicted=[token] if fault == a else [],
        ),
        b: dict(
            action="publish",
            allowed=["publish"],
            required=[token],
            evidence=[] if fault == b else [token],
            expected=k,
            observed=k,
        ),
        c: dict(
            owner="sync",
            writer="sync",
            produced=k,
            consumed=k,
            revision=token,
            read_revision="previous" if fault == c else token,
        ),
        d: dict(
            version="1",
            read_version="1",
            required=["ref"],
            sent=dict(ref=k),
            received={} if fault == d else dict(ref=k),
        ),
        e: dict(
            events=["approve", "dispatch"]
            + ([] if fault == e else ["observed"])
            + ["success"]
        ),
    }
