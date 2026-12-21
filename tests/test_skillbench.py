import json
import subprocess
from unittest.mock import Mock

import pytest

from skillgraph import bench, skillbench as cli, skillsbench as adapter


@pytest.fixture
def task(tmp_path):
    root = tmp_path / "dialogue-parser"
    src = root / "environment/skills/parser"
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text("# Parser\nAlways preserve unique identifiers.")
    (root / "task.md").write_text(
        "---\nsecret_metadata: sentinel\n---\nConvert the file."
    )
    for folder in ("verifier", "oracle"):
        (root / folder).mkdir()
        (root / folder / "answer").write_text("private_key")
    return root


@pytest.mark.parametrize("arm", cli.ARMS)
def test_one_fresh_request_with_only_public_inputs(task, arm):
    model = Mock(return_value="print(1)")
    answer, route = bench.generate(task, arm, model)
    model.assert_called_once()
    prompt = model.call_args.args[0]
    assert "private_key" not in prompt and "sentinel" not in prompt
    assert "Convert the file." in prompt
    assert ("unique identifiers" in prompt) == (arm != "none")
    assert answer == "print(1)"
    assert route["via"] == ("model" if arm.startswith("v") else "direct")


def test_input_drift_before_docker(task, tmp_path, monkeypatch):
    docker = Mock()
    monkeypatch.setattr(cli, "image", docker)
    with pytest.raises(ValueError, match="revision"):
        cli.evaluate(task, tmp_path / "out", cli.ARMS)
    docker.assert_not_called()


def test_symlink_rejected(task):
    (task / "environment/ref").symlink_to(task / "verifier/answer")
    with pytest.raises(ValueError, match="Symlink"):
        cli.checked(task)


def test_submission_bound_to_hash(task, tmp_path):
    (tmp_path / "solution.py").write_text("edited")
    (tmp_path / "generation.json").write_text(
        json.dumps({"task": task.name, "code_sha256": "old"})
    )
    with pytest.raises(ValueError, match="mismatch"):
        adapter.verify(task, tmp_path, "image")


def test_solver_has_no_mounts(monkeypatch, task):
    run = Mock(return_value=subprocess.CompletedProcess([], 0, b"{}"))
    monkeypatch.setattr(subprocess, "run", run)
    adapter.container("image", adapter.RUN, b"code")
    args = run.call_args.args[0]
    assert "--network=none" in args and "--mount" not in args
    adapter.container("image", adapter.CHECK, b"{}", verifier=task / "verifier")
    assert any(arg.endswith("dst=/verifier,readonly") for arg in run.call_args.args[0])


def test_reject_foreign_output(task):
    with pytest.raises(ValueError, match="Unexpected"):
        adapter.check_outputs(
            task, "image", ("report.json",), {}, {"files": {"../other": ""}}
        )


def test_reference_failure_blocks_report(monkeypatch, task, tmp_path):
    monkeypatch.setattr(cli, "checked", lambda task: "pin")
    monkeypatch.setattr(cli, "oracle", lambda *args: dict(reward=0, exit=0))
    with pytest.raises(RuntimeError, match="Reference"):
        cli.score(task, tmp_path, "image", cli.ARMS, "pin")
    assert not (tmp_path / "report.json").exists()


def test_local_demo_does_not_need_network():
    result = cli.local(
        "Compute elapsed time from queued to ready.",
        dict(
            task="How many minutes elapsed?",
            batch=[dict(queued="09:17", ready="10:00")],
        ),
    )
    assert result["none"]["status"] == "model_required"
    assert result["v3"]["answers"] == ["43"]


def test_empty_control_must_fail_before_scoring(monkeypatch, task, tmp_path):
    monkeypatch.setattr(cli, "checked", lambda task: "pin")
    monkeypatch.setattr(
        cli, "oracle", lambda *args: dict(reward=1, exit=0, passed=6, tests=6)
    )
    monkeypatch.setattr(cli, "check_outputs", lambda *args: dict(reward=1, tests=6))
    with pytest.raises(RuntimeError, match="Empty"):
        cli.score(task, tmp_path, "image", cli.ARMS, "pin")


def test_evaluate_requires_unique_arms(task, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "checked", lambda task: "pin")
    with pytest.raises(ValueError, match="once"):
        cli.evaluate(task, tmp_path / "out", ["none"] * 4)


def test_refuse_reusing_output(task, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "checked", lambda task: "pin")
    with pytest.raises(FileExistsError):
        cli.evaluate(task, tmp_path, cli.ARMS)


def test_cli_flow_does_not_send_verdict_to_model(task, tmp_path, monkeypatch):
    events = []
    monkeypatch.setattr(cli, "checked", lambda task: "pin")
    monkeypatch.setattr(cli, "image", lambda task: "image")

    def fresh(task, arm, out, *args):
        events.append(arm)

    def reference(*args):
        events.append("oracle")
        return dict(reward=1, exit=0, tests=6, passed=6)

    monkeypatch.setattr(cli, "submit", fresh)
    monkeypatch.setattr(cli, "oracle", reference)
    monkeypatch.setattr(cli, "check_outputs", lambda *args: dict(reward=0, tests=6))
    monkeypatch.setattr(
        cli, "verify", lambda task, out, image: dict(arm=out.name, tests=6)
    )
    cli.evaluate(task, tmp_path / "out", cli.ARMS)
    assert events == [*cli.ARMS, "oracle"]
    assert (tmp_path / "out" / "report.json").is_file()


def test_scorer_checks_controls_and_complete_pairs():
    from benchmarks.external.score import summarize

    name = "sample"
    common = dict(task=name, image="same", tests=6)
    report = dict(
        control=dict(**common, arm="oracle", exit=0, reward=1, passed=6),
        empty=dict(**common, reward=0),
        rows=[
            dict(**common, arm=arm, reward=0, passed=0, model="m") for arm in cli.ARMS
        ],
    )
    plan = {"tasks": {name: list(cli.ARMS)}}
    assert summarize(plan, {name: report})["v3"]["mean"] == 0
    report["empty"]["reward"] = 1
    with pytest.raises(ValueError, match="negative"):
        summarize(plan, {name: report})
    report["empty"]["reward"] = 0
    report["rows"].pop()
    with pytest.raises(ValueError, match="Unpaired"):
        summarize(plan, {name: report})
