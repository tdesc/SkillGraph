from hashlib import sha256
import json
import sys
import pytest

from skillgraph import skillbench
from skillgraph.bench_v4 import encode, interpret, packet, usage
from skillgraph.study import ledger, check_batch, decisions, compare


def item():
    return dict(
        id="test-identity",
        question="Are the two paths witnessed? Who approved them?",
        records={
            "a": {"chain": ["read"], "witnessed": []},
            "b": {"chain": ["read"], "witnessed": ["read"]},
            "c": {"before": "a", "after": "b", "preserve": ["a"]},
        },
        options={
            "a": ["gap", "documented", "-"],
            "b": ["documented", "gap", "-"],
            "c": ["lost_detail", "-"],
        },
        answer="NEVER-SEND",
        reason="HIDDEN",
    )


def test_no_key_or_prior_injection_and_matched_controls():
    packets = {a: packet([item()], a, "new") for a in "ATFMV"}
    for a, r in packets.items():
        assert all(
            token not in encode(r)
            for token in ("NEVER-SEND", "HIDDEN", "test-identity")
        )
        assert r["questions"]["1"]["records"] == item()["records"]
        assert ("options" in r["questions"]["1"]) == (a in "AT")
        assert ("instructions" in r) == (a == "T")
        assert ("eligible" in r["questions"]["1"]) == (a in "TV")
    assert packets["F"]["menu"] == packets["M"]["menu"]
    assert len(packets["F"]["menu"]) == 23 and len(packets["V"]["menu"]) == 2


def test_repeated_skill_and_partial_answer_are_exact():
    value = "why-is-that|why-is-that|-|yes"
    graph = interpret(item(), "V", value)
    assert graph["status"] == "partial" and graph["unanswered"]
    assert graph["labels"] == dict(a="gap", b="documented", c="-")
    assert interpret(item(), "T", "gap|documented|-|yes")["labels"] == graph["labels"]
    assert interpret(item(), "F", value)["status"] == "malformed"
    assert interpret(item(), "V", "playwright|-|-|yes")["status"] == "invalid_route"
    assert interpret(item(), "M", "playwright|-|-|yes")["status"] == "failed"


def test_bad_cells_and_duplicate_keys_do_not_shift_scores():
    x, y = list(
        decisions(
            dict(
                group="g",
                arm="A",
                requested_model="m",
                raw_text='{"1":22,"2":"gap|documented|-|yes"}',
            ),
            [item(), item()],
        )
    )
    assert x["labels"] is None and y["status"] == "reported"
    row = dict(
        group="g",
        arm="A",
        requested_model="m",
        raw_text='{"1":"bad","1":"gap|documented|-|yes"}',
    )
    assert next(decisions(row, [item()]))["status"] == "malformed"


def test_usage_never_double_counts_or_zero_fills():
    x = dict(
        input_tokens=400, cached_input_tokens=200, output_tokens=28, reasoning_tokens=9
    )
    result = usage([dict(usage=x)] * 2)
    assert result["total_tokens"] == 856 and result["uncached_input"] == 400
    assert usage([dict(usage=x), dict(usage=None)])["total_tokens"] is None
    with pytest.raises(ValueError):
        usage([dict(usage=dict(x, cached_input_tokens=401))])
    with pytest.raises(ValueError):
        usage([dict(usage=dict(x, input_tokens=True))])


def test_ledger_and_cli(tmp_path, monkeypatch, capsys):
    path = tmp_path / "usage.jsonl"
    request = packet([item()], "A", "batch")
    blob = encode(request).encode()
    full = request["system"].encode() + b"\n\nPUBLIC REQUEST:\n" + blob
    row = dict(
        job="job",
        group="batch",
        arm="A",
        requested_model="model",
        served_model=None,
        status="ok",
        started_ns=5,
        ended_ns=11,
        event_types=["turn.completed"],
        usage=dict(input_tokens=568, cached_input_tokens=0, output_tokens=12),
        request_sha256=sha256(blob).hexdigest(),
        submitted_prompt_sha256=sha256(full).hexdigest(),
    )
    check_batch(row, "model", "batch", "A", request)
    for k in ("served_model", "submitted_prompt_sha256", "request_sha256", "group"):
        with pytest.raises(ValueError):
            check_batch({**row, k: "different"}, "model", "batch", "A", request)
    path.write_text(encode(row) + "\n")
    monkeypatch.setattr(sys, "argv", ["skillbench", "tokens", str(path)])
    skillbench.main()
    assert json.loads(capsys.readouterr().out)["total_tokens"] == 580
    path.write_text(path.read_text() * 2)
    with pytest.raises(ValueError, match="duplicate"):
        ledger(path)


def test_matching_is_by_id():
    rows = [
        dict(arm="V", id="a", correct=True),
        dict(arm="M", id="b", correct=False),
        dict(arm="M", id="a", correct=False),
        dict(arm="V", id="b", correct=False),
    ]
    assert compare(rows, "V", "M") == dict(wins=1, ties=1, losses=0, delta_pp=50.0)
    with pytest.raises(ValueError):
        compare(rows[:-1], "V", "M")


def test_reader_embeds_user_text_as_data_only():
    from benchmarks.v4.report import render

    html = render({"danger": "</script><script>unexpected()</script>"})
    assert html.count("</script>") == 1 and "__STUDY__" not in html
    assert r"\u003c/script>" in html


def test_composition_runtime_is_not_given_expected_fields():
    from benchmarks.v4.trial import groups

    all_items = [t for _, items in groups() for t in items]
    assert len({q["question"] for q in all_items}) == 260
    assert len({encode(x) for q in all_items for x in q["records"].values()}) == 320
    for t in all_items:
        assert set(t) == {"id", "question", "records", "options"}


def test_archived_experiment_grid_and_raw_usage():
    from benchmarks.v4.trial import HERE
    from benchmarks.v4.audit import author_check
    from skillgraph.study import read
    from collections import Counter

    archive = ledger(HERE / "calls.jsonl")
    report = read(HERE / "results.json")
    assert len(archive) == 220
    assert author_check() == 30
    assert report["measured"] == usage(archive.values())
    assert Counter(row["requested_model"] for row in archive.values()) == {
        m: 55 for m in report["core"]
    }
    assert report["decisions"] == 4280
    for part, size in [("core", 230), ("compose", 30)]:
        for model, data in report[part].items():
            for a, r in data["arms"].items():
                assert r["correct"] <= r["items"] == size
                subset = [
                    c
                    for c in archive.values()
                    if c["group"].startswith(part + "-")
                    and c["requested_model"] == model
                    and c["arm"] == a
                ]
                for k, v in usage(subset).items():
                    assert r[k] == v
            for pair, p in data["pairs"].items():
                assert p["wins"] + p["losses"] + p["ties"] == size
                assert (
                    data["arms"]["V"]["correct"] - data["arms"][pair[-1]]["correct"]
                    == p["wins"] - p["losses"]
                )
