"""One disposable archive. No network, external grants or writes to disk."""

from pathlib import Path
from skillgraph import v5
from skillgraph.compiler import read, load_yaml

root = Path(__file__).parent
policy, records = [
    load_yaml(read(root / name)) for name in ("contract.yaml", "records.yaml")
]
# Test fixture only. In production load a pre-approved binding from the trusted owner.
approved = v5.binding(policy, records)
archive = {}


def dispatch(request):
    archive[request["binding"]] = "archived-r17"


def observe(request):
    return dict(
        binding=request["binding"],
        receipt="demo-1",
        status="completed",
        observed=archive.get(request["binding"]),
    )


host = v5.Host(
    authorize=lambda _: dict(binding=approved, verified=["review-receipt"]),
    propose=lambda p: "archive report after inspecting both checks",
    review=lambda p: dict(decision="accept", reason="demo review"),
    reserve=v5.Reservations(),
    dispatch=dispatch,
    observe=observe,
)

if __name__ == "__main__":
    for _ in range(2):
        result = v5.execute(policy, records, host=host)
        print(result["status"], result["reason"])
