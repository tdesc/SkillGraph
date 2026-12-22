from pathlib import Path
import json
import subprocess
import sys
import pytest
import yaml
from skillgraph import v6, v7
from skillgraph.bench_v6 import sandbox
from skillgraph.incidents import records, FAULTS
from skillgraph.bench_v7 import policy

A, B, C, D, E = FAULTS
ROOT = Path(__file__).resolve().parents[1]


def mission(i, context="staging", budget=2):
    return dict(
        version=7,
        episode=f"t{i}",
        context=context,
        question="Which evidence matters?",
        budget=budget,
        probes={n: [x] for n, x in FAULTS.items()},
    )


def plan(_):
    return dict(order=list(FAULTS), confident=False)


def episode(mem, i, fault, *, context="staging", learn=True, filing=None, planner=plan):
    task = mission(i, context)
    evidence = records(task["episode"], fault)

    def reader(name):
        return dict(record=evidence[name], referral=fault if name != fault else None)

    return v7.execute(task, planner, reader, memory=mem, learn=learn, filing=filing)


def test_alarm_has_no_lookahead_and_discounts_only_its_context():
    m = v7.Memory()
    for i in range(6):
        assert not episode(m, i, A)["feedback"]["alarm"]
    episode(m, 6, C, context="elsewhere")
    other = m.model_dump()["banks"]["elsewhere"]
    for i in (7, 8):
        out = episode(m, i, B)
        assert not out["feedback"]["alarm"]
        assert out["feedback"]["pressure"] == i - 6
    bank = next(iter(m.banks["staging"].values()))
    old = bank.long[A].hits
    out = episode(m, 9, B)
    assert out["feedback"]["alarm"] and out["feedback"]["retained"] == 0.12
    assert out["decision"]["quarantine"] == 0
    assert next(iter(m.banks["staging"].values())).long[A].hits == pytest.approx(
        old * 0.12
    )
    subsequent = [episode(m, i, B) for i in (10, 11, 12)]
    assert [r["decision"]["quarantine"] for r in subsequent] == [2, 1, 0]
    assert all(r["decision"]["expert"] != "long" for r in subsequent[:2])
    assert m.model_dump()["banks"]["elsewhere"] == other
    assert subsequent[-1]["choice"] == B


def test_contradiction_retracted_and_failed_read_never_teaches():
    m = v7.Memory()
    for i in range(5):
        episode(m, i, A)
    assert episode(m, 5, B)["feedback"]["pressure"] == 1
    assert episode(m, 6, A)["feedback"]["pressure"] == 0
    before = m.model_dump()
    out = v7.execute(mission(7), plan, lambda _: dict(record={}), memory=m, learn=True)
    assert out["status"] == "blocked" and out["feedback"] is None
    assert before == m.model_dump()


def test_partial_feedback_only_on_attempted_expert():
    m = v7.Memory()
    episode(m, 0, B)
    bank = next(iter(m.banks["staging"].values()))
    before = bank.scores["semantic"].misses
    result = episode(m, 1, B)
    assert result["decision"]["votes"]["semantic"] == A
    assert [r["skill"] for r in result["trace"]] == [B]
    bank = next(iter(m.banks["staging"].values()))
    assert bank.scores["semantic"].misses == pytest.approx(before * 0.93)
    assert bank.scores["long"].hits == 1
    assert C not in bank.fast


def test_controlled_ablation_and_fast_expert():
    bank = v7.Bank(
        long={A: v7.Tally(hits=12)},
        fast={C: v7.Tally(hits=4)},
        scores={"fast": v7.Tally(hits=10)},
    )
    p = v6.Proposal.model_validate(plan(None))
    assert v7.decide(bank, policy("111"), p)["selected"] == C
    assert v7.decide(bank, policy("110"), p)["selected"] == A
    assert (
        v7.decide(
            bank, policy("111"), v6.Proposal(order=[B, A, C, D, E], confident=True)
        )["expert"]
        == "fast"
    )
    m = v7.Memory(policy=policy("100"))
    for i in range(6):
        r = episode(m, i, A if i < 3 else B)
    assert r["feedback"]["alarm"] and r["feedback"]["retained"] == 1.0
    assert episode(m, 6, B)["decision"]["expert"] == "semantic"


def test_no_undetected_scope_crossing_or_repeat():
    m = v7.Memory()
    episode(m, 0, B)
    with pytest.raises(ValueError):
        episode(m, 0, B)
    with pytest.raises(ValueError):
        episode(m, 1, B, planner=lambda _: dict(order=[A, A, B, C, D], confident=True))
    other = mission(2)
    other["probes"][A] = ["unverified"]
    assert v7.preview(other, plan, memory=m)["prior_updates"] == 0
    assert v7.preview(mission(2, "isolated"), plan, memory=m)["prior_updates"] == 0
    with pytest.raises(ValueError):
        v7.Policy(retention=0.2, shock=0.8)
    with pytest.raises(ValueError):
        v7.Memory.model_validate(dict(m.model_dump(), seen=[]))


def test_frozen_bank_round_trip_and_action_boundary():
    m = v7.Memory()
    episode(m, 0, B)
    frozen = v7.Memory.model_validate_json(m.freeze().model_dump_json())
    before = frozen.model_dump_json()
    with pytest.raises(ValueError):
        episode(frozen, 1, B)
    for i in [1, 5]:
        filing, denied, writes = sandbox(f"t{i}", records(f"t{i}", B))
        out = episode(frozen, i, B, learn=False, filing=filing)
        assert out["status"] == ("blocked" if denied else "completed")
        assert out["decision"]["selected"] == B
        assert len(writes) == int(not denied)
        if not denied:
            assert (
                episode(frozen, i, B, learn=False, filing=filing)["action"]["reason"]
                == "not_reserved"
            )
            assert len(writes) == 1
    assert frozen.model_dump_json() == before


def test_restart_only_aggregates_cross_process(tmp_path):
    root = ROOT / "examples/v7"
    assert set(yaml.safe_load((root / "unseen.yaml").read_text())) == {
        "mission",
        "proposal",
    }
    path = tmp_path / "memory.json"

    def call(name, *args):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-m", "skillgraph", "v7", str(root / name), *args],
                cwd=ROOT,
            )
        )

    call("first.yaml", "--learn-to", path)
    data = json.loads(path.read_text())
    assert set(data) == {"version", "policy", "frozen", "banks", "seen"}
    assert "report18" not in path.read_text()
    warm = call("unseen.yaml", "--choose-only", "--memory", path)
    cold = call("unseen.yaml", "--choose-only")
    assert warm["selected"] == D and cold["selected"] == A
    assert warm["prior_updates"] == 1 and cold["prior_updates"] == 0
