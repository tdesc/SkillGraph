import json
from pathlib import Path
import pytest
from skillgraph import cli, cli_v9, v10, study_v10

ROOT = Path(__file__).resolve().parents[1]
ITEM = dict(
    id="q", scope="review", choices=["A", "B"], cue="A", evidence={"path": "docs"}
)
USAGE = dict(input_tokens=10, output_tokens=2, cached_input_tokens=5)


def answer(profile, batch):
    assert all(set(v) == {"choices", "evidence"} for v in batch.values())
    return {k: "B" if profile == "luna-low" else "A" for k in batch}, USAGE


def test_cascade():
    out = v10.route([ITEM, dict(ITEM, id="x", cue="B")], answer, mode="full")
    assert [c["ids"] for c in out["calls"]] == [["q", "x"], ["q"], ["q"]]
    assert out["known_tokens"] == 36
    assert out["results"]["q"]["choice"] == "A"
    assert out["results"]["x"]["choice"] == "B"
    assert out["results"]["q"]["trace"][0]["tokens"] == 6


@pytest.mark.parametrize(
    "limits,reason",
    [
        ({"max_calls": 1}, "call_limit"),
        ({"token_threshold": 1}, "token_threshold"),
        ({"max_bytes": 1}, "context_limit"),
    ],
)
def test_hold(limits, reason):
    row = v10.route([ITEM], answer, mode="full", limits=limits)["results"]["q"]
    assert row["reason"] == reason and row["status"] == "held" and "choice" not in row


def test_feedback():
    mem = v10.Memory()
    out = v10.route([ITEM, dict(ITEM, id="r")], answer, explore="luna-low")
    with pytest.raises(ValueError):
        mem.observe(out, {"q": "B", "r": "invalid"})
    assert mem == v10.Memory()
    mem.observe(out, {"q": "B"})
    with pytest.raises(ValueError):
        mem.observe(out, {"q": "B"})
    assert mem.select("review", "supported", 0.02) == "luna-low"
    assert mem.select("review", "ambiguous", 0.02) == "astra-medium"
    assert mem.select("other", "supported", 0.02) == "astra-medium"
    assert mem.select("review", "supported", 100) == "astra-medium"
    assert v10.route([ITEM], answer, memory=mem)["results"]["q"]["choice"] == "B"


def test_invalid():
    for items in (
        [ITEM, ITEM],
        [dict(ITEM, cue="C")],
        [dict(ITEM, choices=["A", "A"])],
    ):
        with pytest.raises(ValueError):
            v10.route(items, answer)
    out = v10.route([ITEM], lambda *_: ({"q": "C"}, USAGE))
    assert out["stopped"] == "call_failed" and out["known_tokens"] == 12
    out = v10.route(
        [ITEM, dict(ITEM, id="r")],
        lambda *_: ({"q": "A"}, {}),
        limits={"batch_size": 1},
    )
    assert out["stopped"] == "missing_usage" and out["results"]["r"]["status"] == "held"
    with pytest.raises(ValueError):
        v10.Memory().observe(out, {"q": "A"})


def test_cli(monkeypatch, tmp_path, capsys):
    mission = str(ROOT / "examples/v10/review.yaml")
    assert cli.main(["v10", mission]) == 1
    assert json.loads(capsys.readouterr().out)["calls"] == []

    def call(endpoint, model, batch, effort):
        assert (model, effort) == v10.PROFILES["terra-low"]
        return {k: "platform" for k in batch}, USAGE

    monkeypatch.setattr(cli_v9, "call", call)
    assert (
        cli.main(
            ["v10", mission, "--endpoint", "http://localhost", "--explore", "terra-low"]
        )
        == 0
    )
    run, labels, bank = [tmp_path / n for n in ("run", "labels", "bank")]
    run.write_text(capsys.readouterr().out)
    labels.write_text('{"change1":"platform"}')
    assert cli.main(["v10-learn", str(run), str(labels), "--out", str(bank)]) == 0
    assert json.loads(bank.read_text())["seen"] == {"review": ["change1"]}


def test_public():
    folder = ROOT / "benchmarks/v10"
    result, rows = study_v10.score(folder, True)
    assert len(rows) == 96 * 7
    assert (
        sum(a["total_tokens"] for a in result["all"].values())
        == result["total"]["total_tokens"]
    )
    data = json.loads((folder / "study.json").read_text())
    data["calls"][0]["profile"] = "forged"
    with pytest.raises(ValueError):
        study_v10.evaluate(data)


@pytest.mark.parametrize("valid", [True, False])
def test_revision_boundary(valid):
    from skillgraph import bench_v8 as bench, v8, routed

    order = list(bench.FAULTS)
    spec = dict(
        version=8,
        question="Diagnosis?",
        episode="e1",
        context="plant",
        budget=2,
        probes={k: [v] for k, v in bench.FAULTS.items()},
    )
    filing, _, primary, confirm, writes = bench.environment(
        "e1", dict(case="ok", fault=order[-1]), False
    )

    def select(profile, batch):
        assert batch["e1"]["evidence"]["checked"]
        return {"e1": order[-1] if valid else "dispatch"}, USAGE

    revision = routed.Revision("e1", "plant", select)
    out = v8.execute(
        spec,
        lambda _: dict(order=order, confident=True),
        primary.__getitem__,
        confirm,
        filing=filing,
        revise=revision,
    )
    assert revision.result["known_tokens"] == 12
    if valid:
        assert (
            out["finding"]["skill"] == order[-1]
            and out["confirmation"]["status"] == "confirmed"
        )
    else:
        assert not writes and out["status"] == "inconclusive"
