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
