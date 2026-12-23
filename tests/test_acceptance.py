import json
import pytest
from skillgraph import core
from skillgraph.acceptance import NLA, prompt, run

BASE = dict(revision="r1", review="r1", expected="a", received="a", delivered=True)


@pytest.mark.parametrize("name", core.names())
def test_routed(name):
    key = name[5:]
    case = core.load_yaml(core.read(core.locate(name) / "cases.yaml"))[0]
    assert prompt("$" + key)[0]["status"] == "needs_input"
    rows = prompt(
        f"[${key}](file) ${key}\nSG_INPUT=" + json.dumps({key: case["input"]})
    )
    assert len(rows) == 1 and rows[0]["decision"] == case["expected"]
    assert rows[0]["execution_authority"] is False


@pytest.mark.parametrize(
    "patch",
    [
        dict(received=None),
        dict(received="b"),
        dict(review="r2"),
        dict(delivered=False),
        dict(delivered=1),
        dict(expected=""),
        dict(forged=True),
    ],
)
def test_negative(patch):
    assert run(NLA, BASE | patch)["verdict"] == "hold"


def test_veto_and_no_authority():
    assert not prompt("no skill or $nonexistent")
    assert run(NLA, BASE)["verdict"] == "ready"
    assert run(NLA, BASE, veto=True)["verdict"] == "hold"
    assert "verdict" not in run(NLA, {})
    assert prompt("$nla-operator-critic")[0]["status"] == "needs_input"


def test_study(capsys):
    from benchmarks.acceptance.score import score

    score()
    rows = capsys.readouterr().out.splitlines()
    assert rows[0].split()[:4] == ["digest_only", "24", "0", "48"]
    assert [r.split()[:4] for r in rows[1:]] == [
        [n, "0", "0", "72"] for n in ("script", "text", "graph", "hybrid")
    ]


@pytest.mark.parametrize(
    "old", [None, {}, {"hooks": {"Stop": [{"hooks": []}]}, "extra": 1}]
)
def test_first_install(tmp_path, old, capsys):
    from pathlib import Path
    from benchmarks.acceptance.install import install

    config = tmp_path / ".codex/hooks.json"
    if old is not None:
        config.parent.mkdir()
        config.write_text(json.dumps(old))
    install(tmp_path, Path("/bin/python"))
    release = Path(capsys.readouterr().out.strip())
    previous = release / "hooks.previous"
    assert previous.exists() == (old is not None)
    if old is not None:
        assert json.loads(previous.read_bytes()) == old
    saved = json.loads(config.read_bytes())
    assert len(saved["hooks"].pop("UserPromptSubmit")) == 1
    assert saved == (old or {"hooks": {}})
    with pytest.raises(ValueError, match="already installed"):
        install(tmp_path, Path("/bin/python"))
