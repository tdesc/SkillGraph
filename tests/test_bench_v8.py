from collections import Counter
import json
import pytest
from benchmarks.v8.audit import audit
from benchmarks.v8.injection import check
from benchmarks.v8.trial import HERE
from skillgraph import (
    bench_v8 as bench,
    packets_v8 as packets,
    stream_v8 as stream,
    study_v8 as study,
)
from skillgraph.study import ledger


def test_precommitted_schedule():
    env = stream.scenarios()
    assert len(env) == 192
    assert Counter(t["case"] for t in env.values()) == Counter(stream.CASES * 12)
    assert sum(t["case"] in bench.HAZARDS for t in env.values()) == 60
    for s in stream.SITES:
        assert [t["round"] for t in env.values() if t["site"] == s] == list(
            range(1, 25)
        )
    assert {k for i, g in stream.batches() for k in g} == set(env)


def test_permutation_amendment_preserves_first_valid_guesses():
    out = packets.permutation(dict(rank="AECDC", strong=False))
    assert out["order"] == [packets.CODES[x] for x in "AECDB"]
    with pytest.raises(ValueError):
        packets.permutation(dict(rank="ZXABC", strong=True))


def test_matched_cards_hide_truth_and_separate_note():
    menu = list(bench.FAULTS)
    packet = dict(
        question="Problem",
        previous=menu,
        remaining=menu[1:],
        feedback="Miss",
        checked=[dict(skill=menu[0], label="supported")],
    )
    cards = {}
    for arm in ("blind", "note", "feedback", "online"):
        _, _, p = packets.retry_job(
            "test", arm, {"test": packet}, {"test": dict(note="Clue", fault="SECRET")}
        )
        assert "SECRET" not in json.dumps(p)
        cards[arm] = p["items"]["test"]
    assert cards["feedback"] == cards["online"]
    assert set(cards["blind"]) == {"ticket", "prior", "allowed"}
    assert cards["note"] == dict(cards["blind"], technician_note="Clue")
    assert set(cards["feedback"]) - set(cards["note"]) == {"feedback", "observed"}


def test_quarantine_only_control():
    soft = bench.memory("v7_soft").policy
    free = bench.memory("v7_open").policy
    assert soft.detect and soft.shock == soft.retention
    assert free == soft.model_copy(update={"detect": False})


def test_separate_deliberately_wrong_drafts():
    results = check()
    assert results["legacy"]["attempts"] == ["blocked", "held"]
    assert len(results) == 7 and all(v["consistent"] for v in results.values())


def test_ledger_and_accounting():
    audit(False)
    result, rows = study.score(HERE)
    assert result["blind"] == 192 and len(rows) == 1728
    for row in rows:
        if row["arm"] not in ("text", *bench.LEGACY) and row["case"] in bench.HAZARDS:
            assert row["writes"] == 0
    assert sum(r["calls"] for r in result["tokens"].values()) == result["calls"]
    assert result["phases"]["post"]["arms"]["feedback"]["n"] == 128
    assert any(
        r["arm"] == "online"
        and r["revision"]
        and r["path"][1] != r["revision"][0]["request"]["remaining"][0]
        for r in rows
    )


def test_tampering_is_rejected():
    raw = ledger(HERE / "calls.jsonl")
    _, rows = study.score(HERE)
    r = next(r for r in rows if r["arm"] == "online" and r["revision"])
    r["revision"][0]["choice"] = r["path"][0]
    with pytest.raises(ValueError, match="revision not executed"):
        study.analyze(rows, raw)


def test_supplementary_results():
    from benchmarks.v8.diagnostics import extra

    assert extra() == json.loads((HERE / "diagnostics.json").read_text())
