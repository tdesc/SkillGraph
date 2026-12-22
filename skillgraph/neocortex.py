"""Optional adapter. Import the host-owned Neocortex package only on demand."""

from hashlib import sha256
from pathlib import Path
import inspect


def neighbors(history, proposal):
    # Most recent first for ties. Never pass an unobserved action to the decoder.
    pool = []
    for e in reversed(history):
        winner = next((k for k, v in e.rewards.items() if v == 1), None)
        if winner is not None:
            pool.append((e.proposal, winner))
    if any(p.confident == proposal.confident for p, _ in pool):
        pool = [(p, a) for p, a in pool if p.confident == proposal.confident]
    return pool


def vector(p):
    return [p.order.index(n) for n in sorted(p.order)]


def replay(history, proposal):
    """Portable audit of the optional nearest-neighbor arm, no external code."""
    query = vector(proposal)

    def distance(item):
        return sum((x - y) ** 2 for x, y in zip(query, vector(item[0]), strict=True))

    pool = neighbors(history, proposal)
    return min(pool, key=distance)[1] if pool else proposal.order[0]


class Router:
    def __init__(self):
        from neocortex_core import StratifiedMemoryRouter

        self.decoder = StratifiedMemoryRouter()
        self.source_sha256 = sha256(
            Path(inspect.getfile(StratifiedMemoryRouter)).read_bytes()
        ).hexdigest()
        self.receipts = []

    def __call__(self, history, proposal):
        from neocortex_core import ShadowStep, OracleAction

        pool = neighbors(history, proposal)
        if not pool:
            return proposal.order[0]
        steps = []
        vectors = []
        for i, (p, a) in enumerate(pool + [(proposal, "unobserved")]):
            steps.append(
                ShadowStep(
                    i,
                    "training" if i < len(pool) else "query",
                    f"s{i}",
                    OracleAction(a, "probe"),
                    labels={"stratum": "l2_abstract" if p.confident else "l1_bridge"},
                )
            )
            vectors.append(vector(p))
        prediction = self.decoder.predict(
            steps[-1], vectors[-1], dict(index=len(pool), steps=steps, vectors=vectors)
        )
        self.receipts.append(
            dict(
                source=prediction.source,
                choice=prediction.id,
                peer=prediction.evidence.get("nearest_step_index"),
                pool=len(pool),
            )
        )
        return prediction.id
