from collections import Counter
import copy
import pytest

from benchmarks.v7.audit import audit
from benchmarks.v7.publish import HERE
from skillgraph import bench_v7 as b, study_v7, stream_v7 as stream
from skillgraph.study import ledger, read


def test_precommitted_denominators_and_blind_assignment():
    env = stream.scenarios()
    assert len(env) == 360
    assert Counter(map(b.group, env.values())) == dict(
        warm=120, stable=80, shift=80, persist=40, **{"return": 40}
    )
    for s in stream.SITES:
        assert [x["round"] for x in env.values() if x["site"] == s] == list(
            range(1, 31)
        )
    groups = [g for _, g in stream.batches()]
    assert len(groups) == 20 and all(len(g) == 18 for g in groups)
    assert [k for g in groups for k in g] != list(env)


def test_sign_flip_groups_same_site():
    a = [dict(site=s, id=i, correct=True) for i, s in enumerate(["x", "x", "y"])]
    c = [dict(r, correct=False) for r in a]
    assert b.paired(a, c) == dict(
        wins=3, losses=0, ties=0, by_site=dict(x=2, y=1), p_site=0.5
    )
    assert b.paired(a, a)["p_site"] == 1
    with pytest.raises(ValueError):
        b.paired(a, c[::-1])


def test_recovery_requires_consecutive_first_hits_and_counts_misses():
    fixture = [
        dict(t, first=t["round"] in [11, 13, 14], alarm=t["round"] == 15)
        for t in stream.scenarios().values()
    ]
    values = b.delays(fixture)
    assert values["detection"]["median"] == 5
    assert values["recovery"]["median"] == 4
    for v in values.values():
        assert v["count"] == 8 and list(v["delays"].values()).count(None) == 4


def test_admission_parity_and_no_future_inputs():
    raw = ledger(HERE / "calls.jsonl")
    tasks, blind = study_v7.verify(raw, read(HERE / "freeze.json"))
    assert len(set(tasks.values())) == len(blind) == 360
    old, _ = stream.initial(raw)
    assert [k for k in tasks if tasks[k] != old[k]] == ["j082"]
    for stage in ("plan", "first", "second"):
        for _, _, p in stream.schedule(raw, stage):
            for card in p["items"].values():
                assert set(card) == {"ticket", "installation"} | (
                    {"plan", "first"} if stage != "plan" else set()
                ) | ({"second"} if stage == "second" else set())
                if stage == "second":
                    assert card["first"]["probe"] != card["second"]["probe"]
    bad = copy.deepcopy(raw)
    bad["plan-00"]["request_sha256"] = "changed"
    with pytest.raises(ValueError, match="input changed"):
        study_v7.verify(bad, read(HERE / "freeze.json"))


def test_published_results_and_control():
    audit(False)
    metrics, rows = study_v7.score(HERE)
    assert metrics["violations"] == 0 and len(rows) == 4680
    assert len({(r["arm"], r["id"]) for r in rows}) == 4680
    assert all(
        1 <= len(r["path"]) <= 2 and len(r["path"]) == len(set(r["path"])) for r in rows
    )
    for r in rows:
        if r["arm"] == "111" and r["alarm"]:
            assert r["retained"] == 0.12 and r["pressure"] == 0
        if r["arm"] in ["000", "010", "001", "011"]:
            assert not r["alarm"]
    corrupt = copy.deepcopy(rows)
    corrupt[-1]["first"] = not corrupt[-1]["first"]
    with pytest.raises(ValueError, match="incorrect score"):
        study_v7.summarize({}, corrupt, {})
