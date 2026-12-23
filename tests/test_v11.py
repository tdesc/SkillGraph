import json
from pathlib import Path
import pytest
from skillgraph import cli, cli_v9, v11, study_v11

ROOT = Path(__file__).parents[1]
ITEM = dict(
    id="q", scope="review", choices=["A", "B"], evidence={"path": "tests"}, cue="A"
)
OTHER = dict(ITEM, id="x", cue=None)


def answer(profile, batch):
    assert set(next(iter(batch.values()))) == {"choices", "evidence"}
    return {k: "B" if profile == v11.MED else "A" for k in batch}, dict(
        input_tokens=16950, output_tokens=50
    )


def test_paired_cost_and_atomicity():
    out = v11.route([ITEM, OTHER], answer, calibrate=True)
    assert out["known_tokens"] == 34000 and out["results"]["q"]["choice"] == "A"
    bank = v11.Memory()
    for truth in ({"q": "B"}, {"q": "B", "x": "fake"}):
        with pytest.raises(ValueError):
            bank.observe(out, truth)
        assert bank == v11.Memory()
    truth = {"q": "B", "x": "A"}
    bank.observe(out, truth)
    assert bank.stats["review"]["after_match"].wins == 1
    assert bank.stats["review"]["after_missing"].losses == 1
    with pytest.raises(ValueError):
        bank.observe(out, truth)
    # Both profitable individually, but separating the pair costs more than 0.2.
    priced = v11.route([ITEM, OTHER], answer, memory=bank)
    assert len(priced["calls"]) == 1 and priced["followup"] == []
    cheap = v11.route([ITEM, OTHER], answer, memory=bank, limits={"penalty": 0.001})
    assert cheap["initial"] == {"q": v11.MED, "x": v11.LOW}
    assert len(cheap["calls"]) == 2 and cheap["incremental_cost"] == 0


def test_conditional_gain_and_folding():
    gain = v11.Counts(n=1, wins=1)
    bank = v11.Memory(stats={"review": {"after_match": gain}})
    small = v11.route([ITEM], answer, memory=bank)
    assert (
        small["expected_gain"] < small["incremental_cost"] and small["followup"] == []
    )
    both = v11.route([ITEM, dict(ITEM, id="m")], answer, memory=bank)
    assert both["followup"] == ["q", "m"] and len(both["calls"]) == 2
    bank.stats["review"].update(
        ambiguous=v11.Counts(n=8, wins=8), supported=v11.Counts(n=8, losses=8)
    )
    mixed = v11.route([ITEM, OTHER], answer, memory=bank)
    assert mixed["calls"][1]["ids"] == ["x", "q"]
    assert mixed["followup"] == ["q"] and mixed["incremental_cost"] == 0
    assert mixed["results"]["q"]["choice"] == "B"
    bank.stats["review"]["after_match"] = v11.Counts(n=3, wins=1, losses=2)
    assert not v11.route([ITEM, OTHER], answer, memory=bank)["followup"]


@pytest.mark.parametrize(
    "limits", [{"token_threshold": 1}, {"max_calls": 1}, {"max_bytes": 1}]
)
def test_shared_limit(limits):
    out = v11.route([ITEM], answer, calibrate=True, limits=limits)
    row = out["results"]["q"]
    assert len(out["calls"]) <= 1 and row["status"] == "held" and "choice" not in row
    with pytest.raises(ValueError):
        v11.Memory().observe(out, {"q": "A"})


def test_missing_cost_and_invalid_choice():
    for value in ("A", "bad"):
        out = v11.route([ITEM], lambda *_: ({"q": value}, {}), calibrate=True)
        assert out["results"]["q"]["status"] == "held"
        assert not out["usage_complete"] and len(out["calls"]) == 1
        with pytest.raises(ValueError):
            v11.Memory().observe(out, {"q": "A"})


@pytest.mark.parametrize(
    "items",
    [
        [],
        [ITEM, ITEM],
        [ITEM, dict(OTHER, scope="other")],
        [dict(ITEM, cue="C")],
        [dict(ITEM, choices=["A", "A"])],
    ],
)
def test_reject(items):
    with pytest.raises(ValueError):
        v11.route(items, answer)


def test_cli(monkeypatch, tmp_path, capsys):
    mission = str(ROOT / "examples/v11/review.yaml")
    assert cli.main(["v11", mission]) == 1
    assert not json.loads(capsys.readouterr().out)["calls"]

    def call(endpoint, model, batch, effort):
        return {k: "docs" if effort == "medium" else "platform" for k in batch}, dict(
            input_tokens=17000, output_tokens=100
        )

    monkeypatch.setattr(cli_v9, "call", call)
    assert (
        cli.main(["v11", mission, "--endpoint", "http://localhost", "--calibrate"]) == 0
    )
    run, labels, bank = [tmp_path / n for n in ("run", "labels", "memory")]
    run.write_text(capsys.readouterr().out)
    labels.write_text('{"change1":"platform","change2":"docs"}')
    assert cli.main(["v11-learn", str(run), str(labels), "--out", str(bank)]) == 0
    assert json.loads(bank.read_text())["stats"]["review"]["ambiguous"]["wins"] == 1


def test_public():
    folder = ROOT / "benchmarks/v11"
    result, rows = study_v11.score(folder, True)
    assert len(rows) == 96 * 8
    assert (
        sum(a["total_tokens"] for a in result["all"].values())
        == result["total"]["total_tokens"]
    )
    data = json.loads((folder / "study.json").read_text())
    next(r for r in data["calls"] if r["arm"] == "v11")["profile"] = "forged"
    with pytest.raises(ValueError):
        study_v11.evaluate(data)


def test_single_call_host_without_cues():
    items = [
        dict(
            id=f"q{i}",
            scope="pr_title",
            choices=list("ABCD"),
            evidence=dict(paths=["a"], titles=dict(zip("ABCD", "wxyz"))),
        )
        for i in range(8)
    ]
    bank = v11.Memory()
    cold = v11.route(items, answer, memory=bank, limits={"max_calls": 1})
    assert len(cold["calls"]) == 1 and cold["calls"][0]["profile"] == v11.LOW
    bank.observe(
        v11.route(items, answer, calibrate=True), {x["id"]: "B" for x in items}
    )
    warm = v11.route(
        [dict(x, id="new" + x["id"]) for x in items],
        answer,
        memory=bank,
        limits={"max_calls": 1},
    )
    assert len(warm["calls"]) == 1 and warm["calls"][0]["profile"] == v11.MED
    assert all(r["status"] == "answered" for r in warm["results"].values())


def test_recount_without_router():
    """Score only the public decisions, ignoring the scheduler and its traces."""
    folder = ROOT / "benchmarks/v11"
    data = json.loads((folder / "study.json").read_text())
    report = json.loads((folder / "results.json").read_text())

    def flags(counts):
        return (
            counts["A"][0] > 0 and counts["A"][1] == 0,
            *(counts[k] > 0 for k in "BCD"),
        )

    for sample in ("holdout", "all"):
        offset = 32 if sample == "holdout" else 0
        refs = {c["id"]: c for c in data["cases"][offset:]}
        for mode, metrics in report[sample].items():
            chosen = {}
            tokens = 0
            for call in data["calls"]:
                if call["arm"] != mode or call["wave"] * 32 < offset:
                    continue
                tokens += call["usage"]["input_tokens"] + call["usage"]["output_tokens"]
                if (
                    mode == "v11"
                    and call["wave"] == 0
                    and call["profile"] == "astra-medium"
                ):
                    continue
                chosen.update(call["answers"])
            assert set(chosen) == set(refs)
            assert tokens == metrics["total_tokens"]
            assert (
                sum(
                    chosen[k] == c["link"] and flags(c["local"]) == flags(c["remote"])
                    for k, c in refs.items()
                )
                == metrics["joint"]
            )
