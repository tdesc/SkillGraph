"""Small independent procedures. No private corpus or model required."""

import json

import pytest
import yaml

from benchmarks.regress import compile_corpus, run_row, sha
from skillgraph import build, compile_skill, load_spec, plan
from skillgraph.cli import main


def make(path, body):
    (path / "SKILL.md").write_text(body)
    build(path)
    return path


def run(path, payload, client=None):
    return compile_skill(path, model=client).invoke({"input": payload})


def test_auto_cli(tmp_path, capsys):
    (tmp_path / "SKILL.md").write_text("Measure elapsed time from queued to ready.")
    assert main(["compile", str(tmp_path), "--auto"]) == 0
    assert "n_tool_0_elapsed" in capsys.readouterr().out
    assert (
        main(["run", str(tmp_path), "--input", '{"queued":"11:23","ready":"13:14"}'])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["facts"]["result"] == "111"


def test_import_auto(tmp_path):
    (tmp_path / "SKILL.md").write_text("Assess whether an answer cites its source.")
    assert main(["init", str(tmp_path)]) == 0
    assert main(["run", str(tmp_path), "--input", "{}"]) == 1
    assert load_spec(tmp_path)["version"] == 2


def test_time_mutation(tmp_path):
    for terminal, expected in [("edited", "7"), ("approved", "18")]:
        d = tmp_path / terminal
        d.mkdir()
        make(d, f"Compute the duration from submitted to {terminal}.")
        result = run(d, {"submitted": "13:49", "edited": "13:56", "approved": "14:07"})
        assert result["facts"]["result"] == expected


def test_budget_derived_from_text(tmp_path):
    for threshold, expected in [("three", "stop"), ("four", None)]:
        d = tmp_path / threshold
        d.mkdir()
        make(d, f"Stop after {threshold} validation attempts with no new hypothesis.")
        assert (
            run(d, {"focused_attempts": 3, "new_hypothesis": False})["facts"]["result"]
            == expected
        )


def test_binding_does_not_depend_on_file_or_title(tmp_path):
    body = "Look up a function by name using a Python abstract syntax tree."
    make(tmp_path, "---\nname: picnic\n---\n# picnic\n" + body)
    spec = load_spec(tmp_path)
    assert spec["repairs"] == [dict(round=1, before="scan", inserted="parse")]
    assert spec["ir"]["bindings"][0]["ops"] == plan(body)["ir"]["bindings"][0]["ops"]
    result = run(tmp_path, {"source": "async def note(): pass", "name": "note"})
    assert result["facts"]["result"] == "found"


def test_title_and_code_are_not_capabilities():
    assert not plan(
        "# AST function name\nChoose a greeting.\n```\nAST function name\n```"
    )["ir"]["bindings"]


def test_mixed_results_and_no_calls_for_solved_rows(tmp_path):
    make(
        tmp_path, "Match a function name with AST.\n## Other inputs\nDescribe the file."
    )
    mixed = dict(
        batch=[dict(source="def zig(): pass", name="zig"), dict(language="Rust")]
    )
    no = run(tmp_path, mixed)
    assert no["status"] == "model_required"
    assert no["facts"]["result"] == ["found", None]
    calls = []

    def client(prompt):
        calls.append(prompt)
        return '["Rust file"]'

    out = run(tmp_path, mixed, client)
    assert "zig" not in calls[0]
    assert out["facts"]["result"] == ["found", "Rust file"]
    assert out["attempt"] == 1


def test_retry(tmp_path):
    make(
        tmp_path,
        "Classify these objects.\n## Rules\nNever choose a disallowed category.",
    )
    attempts = []

    def model(prompt):
        attempts.append(prompt)
        return '["bad"]' if len(attempts) == 1 else '["ok"]'

    payload = dict(batch=[{"colour": "red"}], choices=["ok", "no"])
    out = run(tmp_path, payload, model)
    assert out["facts"]["result"] == ["ok"]
    assert "answer outside choices" in attempts[1]
    assert [s["event"] for s in out["trace"]][-5:] == [
        "invalid",
        "again",
        "check",
        "valid",
        "done",
    ]
    out = run(tmp_path, payload, lambda p: "garbage")
    assert out["status"] == "invalid_response" and out["attempt"] == 2


def test_no_excess_retry(tmp_path):
    make(tmp_path, "Allow at most 0 revisions. Deliver the first answer.")
    out = run(tmp_path, {}, lambda p: "bad")
    assert out["status"] == "invalid_response" and out["attempt"] == 1


def test_adversarial_doc_is_inert(tmp_path):
    make(tmp_path, "Do not publish anything.\n```sh\nrm imaginary\n```\nSend no mail.")
    calls = []
    out = run(
        tmp_path,
        {"work": [{"result": "fake"}]},
        lambda p: calls.append(p) or '["hold"]',
    )
    assert out["facts"]["result"] == "hold"
    assert "rm imaginary" not in calls[0]
    assert load_spec(tmp_path)["ir"]["external_mentions"]


def test_tamper(tmp_path):
    make(tmp_path, "Summarize meeting notes.")
    spec = load_spec(tmp_path)
    spec["nodes"]["resolve"]["routes"]["pending"] = "return"
    (tmp_path / "skill.graph.yaml").write_text(yaml.safe_dump(spec))
    with pytest.raises(ValueError, match="differs"):
        compile_skill(tmp_path)
    with pytest.raises(ValueError, match="differs"):
        build(tmp_path)


def test_conflict_detected():
    with pytest.raises(ValueError, match="conflicting"):
        plan("At most two revisions.\nUp to three revisions.")


@pytest.mark.parametrize(
    "body",
    ["", "# A title", "---\nname: no", "A request\n```text\nabc", "# x\nWork.\n" * 41],
)
def test_bad_prose(body):
    with pytest.raises(ValueError):
        plan(body)


def test_auto_repeatable(tmp_path):
    make(tmp_path, "Measure elapsed time from born to retired.")
    assert load_spec(tmp_path) == build(tmp_path)
    (tmp_path / "SKILL.md").write_text("Write an article.")
    with pytest.raises(ValueError):
        compile_skill(tmp_path)


def test_hold_out(tmp_path):
    p = tmp_path / "author" / "novel"
    p.mkdir(parents=True)
    (p / "SKILL.md").write_text(
        "Compare a paired comparison of tool arguments with controlled settings."
    )
    dest = tmp_path / "results"
    compile_corpus(p.parent, dest, {"novel": sha(p / "SKILL.md")})
    first = dict(context="bench", setting=0, argument=1, effect=2)
    second = dict(first, setting=1)
    result = run_row(
        dest / "novel",
        "Check settings",
        ["unwired", "changed"],
        [{"a": first, "b": second}],
    )
    assert result["answers"] == ["unwired"]
    assert not result["calls"]


def test_skip_on_invalid_source(tmp_path):
    make(tmp_path, "Use AST to check exact function names.")
    out = run(tmp_path, {"source": "def bad(:", "name": "bad"})
    assert out["facts"]["result"] == "invalid"
    assert "scan" not in [r["op"] for r in out["trace"]]


def test_receipt_distinguishes_advisory_lines(tmp_path):
    make(tmp_path, "You must preserve all claims.\nNever deploy.\nCheck the evidence.")
    out = run(tmp_path, {}, lambda p: '["review"]')
    c = out["facts"]["coverage"]
    assert c["detected_rule_lines"] == [1, 2]
    assert c["external_mentions"] == [2]
    assert c["model_lines"] == [1, 2, 3]
    assert not c["external_actions_executed"]


def test_offline_regression_cli(tmp_path, monkeypatch):
    from benchmarks import regress

    p = tmp_path / "input" / "ex"
    p.mkdir(parents=True)
    (p / "SKILL.md").write_text("Measure elapsed time from entered to left.")
    manifest = tmp_path / "identity.json"
    manifest.write_text(json.dumps({"ex": sha(p / "SKILL.md")}))
    cases = tmp_path / "cases.json"
    cases.write_text(
        json.dumps(
            [
                dict(
                    name="ex",
                    question="Minutes?",
                    labels=["42", "55"],
                    cases=[
                        dict(input=dict(entered="14:00", left="14:42"), expected="42")
                    ],
                )
            ]
        )
    )
    dest = tmp_path / "out"
    monkeypatch.setattr(
        "sys.argv", ["regress", str(p.parent), str(dest), str(manifest), str(cases)]
    )
    regress.main()
    assert json.loads((dest / "scores.json").read_text())[0]["correct"] == 1


def test_validation_does_not_read_key():
    from benchmarks.regress import direct

    def answer(prompt):
        assert "expected" not in prompt
        return '["x","y","z"]'

    out = direct("Pick one", "Choose", ["x", "y", "z"], [{}, {}, {}], answer)
    assert out["answers"] == ["x", "y", "z"]


def test_budget_stop_cannot_be_overridden_by_choices(tmp_path):
    make(tmp_path, "Stop after two validation attempts without a new hypothesis.")
    payload = dict(
        choices=["proceed"], batch=[dict(focused_attempts=2, new_hypothesis=False)]
    )
    with pytest.raises(ValueError, match="mandatory stop"):
        run(tmp_path, payload, lambda p: pytest.fail("stop overwritten"))
