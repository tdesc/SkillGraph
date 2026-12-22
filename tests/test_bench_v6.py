from copy import deepcopy

import pytest

from benchmarks.v6 import audit
from skillgraph import local_planner, v4
from skillgraph import study_v6 as study
from skillgraph.study import ledger, read


def test_freeze_validates_preparation_and_catches_substitution():
    root = audit.HERE
    calls = ledger(root / "calls.jsonl")
    frozen = read(root / "freeze.json")
    audit.verify(calls, frozen)
    assert audit.spaces(calls) == read(root / "manifest.json")["spaces"]
    calls["tickets-00"]["raw_text"] += " "
    with pytest.raises(ValueError):
        audit.verify(calls, frozen)


def test_solver_packets_hide_future_observations_and_labels():
    calls = ledger(audit.HERE / "calls.jsonl")
    for stage in ("plan", "first", "second"):
        for tag, model, packet in study.schedule(calls, stage):
            assert calls[tag]["requested_model"] == model
            assert calls[tag]["request_sha256"] == study.b.digest(packet)
            for card in packet["items"].values():
                assert set(card) == {"ticket", "installation"} | (
                    {"plan", "first"} if stage != "plan" else set()
                ) | ({"second"} if stage == "second" else set())
                if stage == "second":
                    assert card["first"]["probe"] != card["second"]["probe"]
    altered = deepcopy(calls)
    altered["plan-00"]["request_sha256"] = "wrong"
    with pytest.raises(ValueError, match="packet changed"):
        study.calculate(altered)


def test_normalization_preserves_semantics_and_rejects_bad_rank():
    raw = dict(rank="AE BCD", strong=False)
    assert study.ranking(raw)["order"] == [study.CODES[x] for x in "AEBCD"]
    with pytest.raises(ValueError):
        study.ranking(dict(rank="AABCD", strong=True))


def test_local_ranker_uses_only_question_and_public_menu():
    packet = dict(
        question="Missing fields during serialization", menu=v4.menu(study.MENU)
    )
    result = local_planner.propose(packet)
    assert result["order"][0] == "schema-contract-audit"
    assert set(result["order"]) == set(study.MENU)
    assert result == local_planner.propose(dict(packet, context="another"))


def test_published_transfer_has_frozen_histories_and_paired_scores():
    result, rows = study.score(audit.HERE)
    audit.verify_actions(read(audit.HERE / "router.json"), result, rows)
    assert len(rows) == 1200 and len({(r["id"], r["arm"]) for r in rows}) == 1200
    assert all(1 <= r["reads"] <= 2 for r in rows)
    assert all(
        r["verified"] and not (r["denied"] and r["wrote"])
        for r in rows
        if r["arm"] != "text"
    )
    assert all(
        r["peers"] == 20
        for r in rows
        if r["phase"] != "train" and r["arm"] in result["snapshots"]
    )
    assert all(x["count"] == 100 for x in result["snapshots"].values())
    assert result["phases"]["transfer"]["paired"]["portable-dynamic"] == dict(
        wins=4, losses=1, ties=75, p_two_sided=0.375
    )
