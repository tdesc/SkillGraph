"""End-to-end selection tests on synthetic sources, without a model."""

import json

import pytest

from skillgraph import build, compile_skill
from skillgraph.cli import main

SOURCE = """# Local decisions
Measure elapsed time from queued to ready.
Check a Python function definition by name using AST.
Probe competing hypotheses about the adapter and consumer.
Compare provider arguments in a paired comparison.
"""
OBS = dict(context="bench", setting="one", argument="A", effect=1)
# All four operations would be runnable from the same fields.
ROW = dict(
    queued="10:02",
    ready="10:23",
    name="solve",
    source="def solve(): pass",
    requested="red",
    delivered="red",
    applied="green",
    a=OBS,
    b=dict(OBS, setting="two", argument="B", effect=2),
    operation="elapsed",
    ticket="ABC-12",
)


def make(path, source=SOURCE):
    (path / "SKILL.md").write_text(source)
    build(path, version=3)
    return compile_skill(path, operation="auto")


@pytest.fixture(scope="module")
def graph(tmp_path_factory):
    return make(tmp_path_factory.mktemp("route"))


def invoke(graph, task, rows=None, choices=None):
    return graph.invoke(
        {"input": dict(task=task, batch=rows or [ROW], choices=choices)}
    )


@pytest.mark.parametrize(
    "task,op,answer",
    [
        ("How many minutes elapsed between queued and ready?", "elapsed", "21"),
        ("Calculate duration in minutes.", "elapsed", "21"),
        ("Сколько минут прошло от queued до ready?", "elapsed", "21"),
        ("Find the named Python function definition.", "definitions", "found"),
        ("Проверь определение функции по имени.", "definitions", "found"),
        (
            "Identify the first mismatch in the requested setting.",
            "delivery",
            "consumer",
        ),
        ("Где потерялось запрошенное значение?", "delivery", "consumer"),
        ("Compare paired provider arguments and effects.", "differential", "changed"),
        ("Сравни аргументы и эффекты в паре.", "differential", "changed"),
    ],
)
def test_one_graph_routes_by_task_per_invocation(graph, task, op, answer):
    out = invoke(graph, task)
    assert out["status"] == "ok"
    assert out["trace"][0]["operation"] == op
    assert out["trace"][0]["reason"] == "matched"
    assert out["facts"]["result"] == [answer]
    assert set(out["facts"]["coverage"]["native_bindings"]) == {op}


@pytest.mark.parametrize(
    "task",
    [
        None,
        "",
        "elapsed",
        "x" * 513,
        {"operation": "delivery"},
        "Give me the ticket ID.",
        "Check the ticket for elapsed minutes.",
        "Don't calculate elapsed minutes.",
        "Не вычисли время в минутах от queued до ready.",
        "Translate 'Find a function definition' into Spanish.",
        "Explain how to check the function definition.",
        "Why should we calculate elapsed minutes?",
        "Compute elapsed minutes. Find a function definition.",
        "Compare paired arguments and effects and find a function definition.",
        "Calculate elapsed minutes and send an email.",
        "Calculate elapsed minutes from ready to queued.",
        "Calculate elapsed minutes from queued to closed.",
        "Compute elapsed review-to-merge minutes.",
        "Compute elapsed minutes between queued and ready and between open and done.",
        "Calculate elapsed minutes in hours.",
        "Find function definition line numbers.",
        "Check top-level function definitions.",
        "Find the function definition of other_name.",
        "Find calls to the function defined here.",
        "List all function definitions.",
        "Where was the requested value lost? Return the ticket.",
        "Classify the boundary of the requested value or compare paired arguments and effects.",
        "Compare the paired arguments.",
        "Определи только номер заявки.",
    ],
)
def test_unrelated_or_ambiguous_never_runs_provider(graph, task):
    out = invoke(graph, task)
    assert out["status"] == "model_required"
    assert out["trace"][0]["operation"] is None
    assert out["facts"]["evidence"] == [{}]
    assert not out["facts"]["coverage"]["native_bindings"]


@pytest.mark.parametrize(
    "invalid",
    [
        {"queued": "invalid", "ready": None},
        {"queued": "12:30", "ready": "01:15"},
        {"queued": 3, "ready": "04:00"},
        {"ticket": "abc"},
    ],
)
def test_all_rows_checked_before_selection(graph, invalid):
    out = invoke(graph, "Compute elapsed minutes.", [ROW, invalid])
    assert out["trace"][0]["reason"] == "invalid_inputs"
    assert out["facts"]["result"] == [None, None]
    assert out["facts"]["evidence"] == [{}, {}]


def test_operation_cannot_be_enabled_by_payload(tmp_path):
    make(tmp_path)
    payload = dict(ROW, task="Compute elapsed minutes", operation="auto")
    manual = compile_skill(tmp_path)
    assert manual.invoke({"input": payload})["status"] == "model_required"
    auto = compile_skill(tmp_path, operation="auto")
    assert auto.invoke({"input": payload})["facts"]["result"] == "21"
    assert (
        invoke(auto, "Find function definition.", choices=["accept", "reject"])[
            "trace"
        ][0]["reason"]
        == "incompatible_choices"
    )
    no_task = auto.invoke({"input": dict(batch=[payload])})
    assert no_task["status"] == "model_required"


def test_abstention_preserves_existing_model_fallback(tmp_path):
    make(tmp_path, "Never compute elapsed time from queued to ready.")

    def client(p):
        return '["review"]'

    graph = compile_skill(tmp_path, operation="auto", model=client)
    for task, reason in [
        ("Compute elapsed minutes", "source_restriction"),
        ("Check a function definition", "no_unique_binding"),
    ]:
        out = invoke(graph, task)
        assert out["trace"][0]["reason"] == reason
        assert out["facts"]["result"] == ["review"]


def test_native_stop_still_wins(tmp_path):
    graph = make(
        tmp_path,
        SOURCE + "Stop after two validation attempts without a new hypothesis.",
    )
    out = invoke(
        graph,
        "Compute elapsed minutes.",
        [dict(ROW, focused_attempts=2, new_hypothesis=False)],
        ["21", "stop"],
    )
    assert out["facts"]["result"] == ["stop"]
    assert out["facts"]["coverage"]["triggered_limits"]


def test_auto_cli_and_v2_boundary(tmp_path, capsys):
    make(tmp_path)
    args = [
        "run",
        str(tmp_path),
        "--operation",
        "auto",
        "--input",
        json.dumps(dict(ROW, task="Compute elapsed minutes")),
    ]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["facts"]["result"] == "21"
    folder = tmp_path / "older"
    folder.mkdir()
    (folder / "SKILL.md").write_text(SOURCE)
    build(folder)
    with pytest.raises(ValueError, match="v3"):
        compile_skill(folder, operation="auto")


@pytest.mark.parametrize(
    "task,choices",
    [
        (
            "Find function definition. Use invalid when function exists.",
            ["found", "clear", "invalid"],
        ),
        (
            "Find function definition. Use invalid if source has a syntax error.",
            ["found", "clear"],
        ),
        ("Find function definition. Use inconclusive when contexts differ.", None),
        (
            "Identify the first mismatch in the requested setting. Use insufficient if values match.",
            None,
        ),
        (
            "Compare paired arguments and effects use inconclusive when arguments differ.",
            None,
        ),
        ("Compute elapsed minutes. Use unavailable when time is positive.", None),
    ],
)
def test_incompatible_conditions_abstain(graph, task, choices):
    out = invoke(graph, task, choices=choices)
    assert out["status"] == "model_required"
    assert out["trace"][0]["operation"] is None
    assert out["facts"]["evidence"] == [{}]


@pytest.mark.parametrize(
    "task,row,result",
    [
        (
            "Calculate elapsed minutes. Use unavailable when the end time is missing.",
            dict(ROW, ready=None),
            "unavailable",
        ),
        (
            "Find function definition. Use invalid if source has a syntax error.",
            dict(ROW, source="def ("),
            "invalid",
        ),
        (
            "Compare paired arguments and effects. Use inconclusive when contexts differ.",
            dict(ROW, b=dict(OBS, context="other")),
            "inconclusive",
        ),
        (
            "Identify the first mismatch in the requested setting. Use insufficient if delivered is missing.",
            {"requested": 42},
            "insufficient",
        ),
    ],
)
def test_supported_conditions_follow_native_contract(graph, task, row, result):
    out = invoke(graph, task, [row])
    assert out["trace"][0]["reason"] == "matched"
    assert out["facts"]["result"] == [result]
