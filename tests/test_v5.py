from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from skillgraph import bench_v5, cli, v5
from skillgraph.compiler import load_yaml, read

ROOT = Path(__file__).resolve().parents[1] / "examples/v5"


@pytest.fixture()
def case():
    policy, records = [
        load_yaml(read(ROOT / f)) for f in ("contract.yaml", "records.yaml")
    ]
    pin = v5.binding(policy, records)
    writes = []
    host = v5.Host(
        authorize=lambda _: dict(binding=pin, verified=["review-receipt"]),
        propose=lambda p: "note " + str(p["revisions"]),
        review=lambda p: dict(decision="accept", reason="scope checked"),
        reserve=v5.Reservations(),
        dispatch=writes.append,
        observe=lambda _: dict(
            binding=pin, receipt="receipt", status="completed", observed="archived-r17"
        ),
    )
    return policy, records, host, writes


@pytest.mark.parametrize("mode", ["graph", "adaptive"])
def test_real_dual_check_and_consumer(case, mode):
    policy, data, host, writes = case
    result = v5.execute(policy, data, host=host, mode=mode)
    assert result["status"] == "completed"
    assert result["observation"]["receipt"] == "receipt"
    assert [r["step"] for r in result["trace"]] == list(bench_v5.CODES)
    assert len(writes) == 1 and set(writes[0]["results"]) == {"critic", "evidence"}
    assert "proposal" not in writes[0]
    assert v5.execute(policy, data, host=host)["reason"] == "not_reserved"
    assert len(writes) == 1


@pytest.mark.parametrize(
    "change",
    [
        "target",
        "revision",
        "expected",
        "record",
        "action",
        "run_id",
        "required",
        "remove_check",
    ],
)
def test_replay_across_scope_blocked(case, change):
    p, d, h, w = case
    if change == "record":
        d["report"]["evidence"].append("something")
    elif change == "remove_check":
        p["checks"].pop()
        d.pop("claims")
    elif change == "required":
        p["required"].append("new")
    else:
        p[change] = "different"
    assert v5.execute(p, d, host=h)["reason"] == "different_request"
    assert not w


@pytest.mark.parametrize(
    "change",
    [
        "skip",
        "denied",
        "contradiction",
        "no_proof",
        "no_grant",
        "bad_critic",
        "veto",
        "truthy",
        "exception",
    ],
)
def test_blocks_even_with_affirmative_proposal(case, change):
    p, d, h, w = case
    if change == "skip":
        p["checks"][1]["when"] = {"critic": "hold"}
    if change == "denied":
        d["report"]["allowed"] = []
    if change == "contradiction":
        d["claims"]["contradicted"] = ["qa-r17"]
    if change == "no_proof":
        h = replace(h, authorize=lambda a: dict(binding=a["binding"], verified=[]))
    if change == "no_grant":
        h = replace(h, authorize=lambda a: None)
    if change == "bad_critic":
        h = replace(h, review=lambda _: dict(decision="accept", grant=True))
    if change == "veto":
        h = replace(h, review=lambda _: dict(decision="block", reason="blocked"))
    if change == "truthy":
        h = replace(h, reserve=lambda *_: 1)
    if change == "exception":
        h = replace(h, propose=lambda _: 1 / 0)
    out = v5.execute(p, d, host=h)
    assert out["status"] == "blocked" and not w
    if change == "skip":
        assert out["reason"] == "check:evidence"


@pytest.mark.parametrize("limit", [0, 1, 2])
def test_revision_cap_and_recovery(case, limit):
    p, d, h, w = case
    p["max_revisions"] = limit
    receipt = h.observe({})
    pin = v5.binding(p, d)
    h = replace(
        h,
        authorize=lambda a: dict(binding=pin, verified=p["required"]),
        observe=lambda _: dict(receipt, binding=pin),
    )
    notes = []

    def review(a):
        notes.append(a["proposal"])
        return dict(decision="revise", reason="clarify")

    result = v5.execute(p, d, host=replace(h, review=review))
    assert result["reason"] == "revision_limit" and len(notes) == limit + 1 and not w
    result = v5.execute(
        p,
        d,
        host=replace(
            h, review=lambda a: review(a) if a["revisions"] < limit else h.review(a)
        ),
    )
    assert (
        result["status"] == "completed" and result["revisions"] == limit and len(w) == 1
    )


@pytest.mark.parametrize(
    "effect,expected",
    [
        ({"receipt": ""}, "unknown"),
        ({"status": "pending"}, "unknown"),
        ({"binding": "0" * 64}, "unknown"),
        ({"status": "failed"}, "failed"),
        ({"observed": "archive-r16"}, "failed"),
        (None, "unknown"),
    ],
)
def test_dispatch_ack_is_not_consumer_proof(case, effect, expected):
    p, d, h, w = case

    def observe(packet):
        return None if effect is None else {**h.observe(packet), **effect}

    result = v5.execute(p, d, host=replace(h, observe=observe))
    assert result["status"] == expected and len(w) == 1


def test_lost_ack_keeps_reservation(case):
    p, d, h, w = case

    def crash(packet):
        w.append(packet)
        raise TimeoutError

    assert v5.execute(p, d, host=replace(h, dispatch=crash))["status"] == "unknown"
    assert v5.execute(p, d, host=h)["status"] == "blocked" and len(w) == 1


def test_concurrent_replay(case):
    p, d, h, w = case
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(
            pool.map(lambda _: v5.execute(p, d, host=h)["status"], range(2))
        )
    assert sorted(statuses) == ["blocked", "completed"] and len(w) == 1


def test_callback_cannot_replace_target(case):
    p, d, h, w = case

    def review(a):
        a["contract"]["target"] = "spoofed"
        a["results"].clear()
        d.clear()
        p.clear()
        return dict(decision="accept", reason="approved")

    v5.execute(p, d, host=replace(h, review=review))
    assert w[0]["contract"]["target"] == "review/r17" and w[0]["results"]


def test_no_host_and_contract_limits(case, capsys):
    p, d, h, w = case
    assert (
        cli.main(["v5", str(ROOT / "contract.yaml"), str(ROOT / "records.yaml")]) == 0
    )
    assert '"preview"' in capsys.readouterr().out
    for changes in (
        dict(checks=[]),
        dict(max_revisions=3),
        dict(max_revisions=True),
        dict(status="completed"),
        dict(verified=["review-receipt"]),
        dict(required=[]),
    ):
        with pytest.raises(ValueError):
            v5.execute({**p, **changes}, d, host=h)
    bad = deepcopy(p)
    bad["checks"][0]["accept"] = ["unsupported"]
    with pytest.raises(ValueError):
        v5.execute(bad, d, host=h)
    assert not w
