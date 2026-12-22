"""Fresh toy inputs exercise the evaluation code independently of benchmark labels."""

from copy import deepcopy
import json
import socket

import pytest

from benchmarks.core230 import audit, report, run, score


@pytest.fixture(scope="module")
def trial():
    return run.Trial()


@pytest.fixture
def item():
    return dict(
        id="fixture",
        question="Which proof link is missing?",
        data=dict(chain=["write", "check"], witnessed=["check"]),
        options=["documented", "unsupported", "gap"],
    )


def synthetic(trial, arm, task, answers):
    stages = []

    def call(stage, text):
        stages.append((stage, text))
        return answers[stage]

    row = trial.run(arm, task, call)
    return row, stages


def test_new_independent_route_for_direct(trial, item):
    route = run.LETTERS[run.TOOLS.index("why-is-that")]
    direct, calls = synthetic(trial, "F", item, dict(route=route))
    reported, other = synthetic(trial, "D", item, dict(route=route, answer="A"))
    assert [s for s, _ in calls] == ["route"]
    assert other[0] == calls[0] and len(other) == 2
    assert direct["answer"] == "gap"
    assert reported["answer"] == "documented"
    assert reported["observation"] == direct["observation"]


def test_direct_does_not_guess_on_failure(trial, item):
    none = run.LETTERS[run.TOOLS.index("no-tool")]
    wrong = run.LETTERS[run.TOOLS.index("playwright")]
    for value, expected, status in [
        (none, "unsupported", "abstained"),
        (wrong, None, "invalid_input"),
        ("?", None, "invalid_route"),
    ]:
        result, calls = synthetic(trial, "F", item, dict(route=value))
        assert result["answer"] == expected
        assert result["observation"]["status"] == status
        assert len(calls) == 1


def test_feedback_uses_only_own_observation(trial, item):
    answers = dict(
        route=run.LETTERS[run.TOOLS.index("why-is-that")], answer="A", revision="C"
    )
    changed, calls = synthetic(trial, "E", item, answers)
    assert changed["draft"] == "documented" and changed["answer"] == "gap"
    assert len(calls) == 3 and changed["feedback"]
    answers["answer"] = "C"
    accepted, calls = synthetic(trial, "E", item, answers)
    assert not accepted["feedback"] and len(calls) == 2
    answers["answer"] = "A"
    answers["revision"] = "not a letter"
    invalid, _ = synthetic(trial, "E", item, answers)
    assert invalid["answer"] is None


def test_no_key_or_identifier_in_prompt(trial, item):
    item.update(
        answer="secret-label", skill="secret-name", reason="secret-why", id="never-send"
    )
    outputs = dict(route="A", answer="B", revision="C")
    prompts = {arm: synthetic(trial, arm, item, outputs)[1] for arm in score.ARMS}
    assert prompts["A"] == prompts["S"]
    assert prompts["B"][0] == prompts["C"][0]
    assert prompts["F"][0] == prompts["E"][0] == prompts["D"][0]
    assert prompts["B"][1][1].startswith(trial.text[run.TOOLS[0]])
    for calls in prompts.values():
        for _, text in calls:
            assert "secret-" not in text and "never-send" not in text


def test_parser_and_missing():
    assert run.parse(" B.", ["up", "down"]) == "down"
    for bad in ["Answer: B", "B2", "b", "Z", "", "12"]:
        assert run.parse(bad, ["up", "down"]) is None
    with pytest.raises(ValueError, match="duplicate"):
        score.index([{"id": "x", "arm": "A"}] * 2, ["x"])
    with pytest.raises(ValueError, match="missing"):
        score.index([], ["x"])


def test_statistics_keep_clusters():
    assert score.sign_test([1, 1, 1, 1, 0]) == 0.125
    assert score.sign_test([0, 0]) == 1
    assert score.sign_test([2, -1]) == 1
    assert score.comparison([2, -1, 0, 0]) == dict(wins=1, losses=1, ties=2)


def test_tampering_is_rejected(trial, item, monkeypatch):
    # A toy return may be faster than the clock resolution.
    ticks = iter([1000, 2000])
    monkeypatch.setattr(run.time, "time_ns", lambda: next(ticks))

    def generate(text, seed):
        return "C", 42, 1

    record = run.measure(trial, "A", item, generate)
    audit.verify_trial(trial, item, record)
    for field in ("prompt_sha256", "raw", "seed", "stage"):
        altered = deepcopy(record)
        altered["calls"][0][field] = "changed"
        with pytest.raises(ValueError):
            audit.verify_trial(trial, item, altered)


def test_reconstruct_published_records_without_network(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("audit contacted a network")

    monkeypatch.setattr(socket.socket, "connect", fail)
    # The full engine audit runs on the frozen checkout. Keep this archive
    # test valid when a future release changes a CLI or a public procedure.
    assert audit.verify_manifest(archive_only=True) == 6
    tasks, key = score.dataset()
    audit.author_check(tasks, key)
    rows = score.index(score.load(run.HERE / "predictions.jsonl"), key)
    events = list(score.load(run.HERE / "gateway.jsonl"))
    audit.verify_receipts(rows, events)
    assert len(rows) == 1610 and len(events) == 230
    data = score.score()
    assert data["unseen_inputs"] == 219
    assert data["arms"]["F"]["calls"] == 230
    assert data["arms"]["E"]["calls"] == 460 + data["arms"]["E"]["revisions"]
    for arm in score.ARMS:
        assert (
            sum(r[arm] for r in data["skills"].values()) == data["arms"][arm]["correct"]
        )
    assert json.loads((run.HERE / "results.json").read_text()) == data


def test_html_keeps_untrusted_text_inside_data():
    html = report.render({"question": "</script><script>unexpected()</script>"})
    assert html.count("</script>") == 1
    assert "__BENCHMARK_DATA__" not in html
    assert r"\u003c/script>" in html
