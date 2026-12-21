"""Public synthetic tests for opt-in v3 plans. No service or corpus required."""

import json

import pytest
import yaml

from skillgraph import build, compile_skill, load_spec, plan
from skillgraph.cli import main


def make(p, source):
    (p / "SKILL.md").write_text(source)
    return build(p, version=3)


def invoke(p, payload, model=None, operation=None):
    graph = compile_skill(p, model=model, operation=operation)
    return graph.invoke({"input": payload})


OBS = dict(context="bench", setting="one", argument="A", effect=1)
COMPARE = dict(a=OBS, b=dict(OBS, setting="two"))
AST = "Use AST to check a function name."
PAIR = "Compare provider arguments in a paired comparison."
DELIVERY = "Probe competing hypotheses about adapter and consumer."
TIME = "Calculate elapsed time from queued to ready."


@pytest.mark.parametrize(
    "source,op,fields,answer",
    [
        (AST, "definitions", dict(name="save", source="def save(): pass"), "found"),
        (PAIR, "differential", COMPARE, "unwired"),
        (DELIVERY, "delivery", dict(requested="fast", delivered="slow"), "adapter"),
        (TIME, "elapsed", dict(queued="12:04", ready="12:11"), "7"),
    ],
)
def test_host_selects_operation(tmp_path, source, op, fields, answer):
    spec = make(tmp_path, source)
    assert spec == load_spec(tmp_path) == plan(source, version=3)
    assert spec["entry"] == "authorize"
    row = dict(fields, ticket="ABC-91", operation=op)
    payload = dict(batch=[row], task="Return the ticket.", operation=op)
    assert invoke(tmp_path, payload)["status"] == "model_required"
    out = invoke(tmp_path, payload, lambda p: '["ABC-91"]')
    assert out["facts"]["result"] == ["ABC-91"]
    assert out["facts"]["coverage"]["native_bindings"] == {}
    solved = invoke(tmp_path, fields, lambda _: pytest.fail("unnecessary model"), op)
    assert solved["facts"]["result"] == answer
    assert solved["trace"][0]["operation"] == op


def test_isolated_bindings(tmp_path):
    make(tmp_path, AST + "\n" + PAIR)
    fields = dict(COMPARE, source="def item(): pass", name="item")
    assert (
        invoke(tmp_path, fields, operation="differential")["facts"]["result"]
        == "unwired"
    )
    with pytest.raises(ValueError, match="not bound"):
        compile_skill(tmp_path, operation="elapsed")
    with pytest.raises(ValueError, match="missing inputs"):
        invoke(tmp_path, {"batch": [fields, {}]}, operation="definitions")
    with pytest.raises(ValueError, match="incomplete observation"):
        invoke(tmp_path, dict(a={}, b={}), operation="differential")


def test_guards_outlive_ranking(tmp_path):
    rules = "\n".join(f"- Never skip prerequisite {i}." for i in range(25))
    source = (
        rules
        + "\n- You must preserve the whole\n  condition on the next line.\n~~~\nNever expose example.\n~~~"
    )
    spec = make(tmp_path, source)
    prompts = []
    result = invoke(tmp_path, {}, lambda p: prompts.append(p) or '["ok"]')
    cov = result["facts"]["coverage"]
    assert not cov["rules_not_sent_or_triggered"]
    assert len(spec["ir"]["policy"]["protected_lines"]) == 27
    assert set(cov["model_lines"]) == set(range(1, 28))
    assert "next line." in prompts[0] and "Never expose" not in prompts[0]


def test_retry_maps_to_original_indices(tmp_path):
    make(tmp_path, "Classify colours.")
    calls = []

    def model(prompt):
        calls.append(prompt)
        return '["ok",false,"no","bogus"]' if len(calls) == 1 else '["no","ok"]'

    out = invoke(
        tmp_path,
        dict(
            batch=[dict(value=x) for x in ["ruby", "pink", "blue", "gold"]],
            choices=["ok", "no"],
        ),
        model,
    )
    assert out["facts"]["result"] == ["ok", "no", "no", "ok"]
    assert len(calls) == 2
    assert all(s not in calls[1] for s in ["ruby", "blue"])
    assert "pink" in calls[1] and "gold" in calls[1]
    assert out["pending"] == []


@pytest.mark.parametrize("second", ['["invalid"]', "{}", '["a","b"]'])
def test_partial_results_survive_exhaustion(tmp_path, second):
    make(tmp_path, "Return a label.")
    answers = iter(['["a",null]', second])
    out = invoke(
        tmp_path, dict(batch=[{}, {}], choices=["a", "b"]), lambda p: next(answers)
    )
    assert out["status"] == "invalid_response"
    assert out["facts"]["result"] == ["a", None]
    assert out["pending"] == [1]


def test_explicit_version_and_source_integrity(tmp_path):
    make(tmp_path, AST)
    with pytest.raises(ValueError, match="version differs"):
        build(tmp_path)
    edited = load_spec(tmp_path)
    edited["ir"]["policy"]["operation_source"] = "input"
    (tmp_path / "skill.graph.yaml").write_text(yaml.safe_dump(edited))
    with pytest.raises(ValueError, match="differs"):
        compile_skill(tmp_path)
    with pytest.raises(ValueError, match="version"):
        plan(AST, version=4)


def test_v2_stays_compatible(tmp_path):
    (tmp_path / "SKILL.md").write_text(AST)
    spec = build(tmp_path)
    assert spec["version"] == 2 and "policy" not in spec["ir"]
    row = dict(source="def save(): pass", name="save")
    assert invoke(tmp_path, row)["facts"]["result"] == "found"
    with pytest.raises(ValueError, match="v3"):
        compile_skill(tmp_path, operation="definitions")


def test_v3_cli(tmp_path, capsys):
    (tmp_path / "SKILL.md").write_text(TIME)
    assert main(["init", str(tmp_path), "--plan-version", "3"]) == 0
    assert json.loads(capsys.readouterr().out)["version"] == 3
    assert (
        main(
            [
                "run",
                str(tmp_path),
                "--operation",
                "elapsed",
                "--input",
                '{"queued":"11:04","ready":"11:09"}',
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["facts"]["result"] == "5"


def test_oversize_prompt_fails_before_call(tmp_path):
    make(tmp_path, "Never drop this guard. " + "x" * 50000)
    with pytest.raises(ValueError, match="context exceeds"):
        invoke(tmp_path, {"note": "n" * 20000}, lambda p: pytest.fail("model called"))


def test_regression_runner_and_diagnostic(tmp_path):
    from benchmarks.guardrails import measure
    from benchmarks.regress import compile_corpus, run_row, sha

    folder = tmp_path / "source" / "example"
    folder.mkdir(parents=True)
    src = folder / "SKILL.md"
    src.write_text(AST + "\n" + "\n".join(f"- Never send {i}." for i in range(24)))
    result = measure(src, 3)
    assert not result["missing"]
    assert not result["unexpected_rows"]
    assert measure(src, 2)["unexpected_rows"] == [3]
    compiled = tmp_path / "artifacts"
    records = compile_corpus(folder.parent, compiled, {"example": sha(src)}, version=3)
    assert records["example"]["version"] == 3
    x = dict(name="save", source="def save(): pass")
    call = (compiled / "example", "Check definitions", ["found", "clear"], [x])
    assert run_row(*call)["status"] == "model_required"
    assert run_row(*call, operation="definitions")["answers"] == ["found"]


def test_v3_limit_survives_partial_retry(tmp_path):
    make(tmp_path, "Stop after two validation attempts without a new hypothesis.")
    payload = dict(
        batch=[dict(focused_attempts=2, new_hypothesis=False), dict(id=2), dict(id=3)],
        choices=["ok", "stop"],
    )
    calls = []

    def answer(p):
        calls.append(p)
        return '["ok",null]' if len(calls) == 1 else '["ok"]'

    out = invoke(tmp_path, payload, answer)
    assert out["facts"]["result"] == ["stop", "ok", "ok"]
    assert all("focused_attempts" not in p for p in calls)
    assert '"id": 2' not in calls[-1]
    assert out["facts"]["coverage"]["triggered_limits"] == [1]


def test_hash_prefix_is_prose_unless_a_heading(tmp_path):
    make(tmp_path, "# Rules\n#ticket must have a reviewer.\n")
    calls = []
    result = invoke(tmp_path, {"ticket": 1}, lambda p: calls.append(p) or '["ok"]')
    assert result["facts"]["coverage"]["rules_not_sent_or_triggered"] == []
    assert "#ticket must have a reviewer." in calls[0]
