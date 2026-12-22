from pathlib import Path
import json
import pytest
import yaml

from skillgraph import cli, neocortex, v6
from skillgraph import bench_v6 as b

ROOT = Path(__file__).resolve().parents[1]


def example():
    return yaml.safe_load((ROOT / "examples/v6/first.yaml").read_text())


def run(x, **kwargs):
    return v6.execute(
        x["mission"], lambda _: x["proposal"], x["observations"].__getitem__, **kwargs
    )


def test_live_expansion_and_static_control():
    x = example()
    live = run(x)
    fixed = run(x, static=True)
    assert live["status"] == "diagnosed"
    assert (
        live["trace"][0]["redirect"]
        == live["finding"]["skill"]
        == "schema-contract-audit"
    )
    assert fixed["status"] == "abstained"
    assert live["steps"][1]["after"] == ["p0"]
    assert fixed["steps"][1]["after"] == []
    seen = []

    def plan(data):
        seen.append(data)
        return x["proposal"]

    def read(name):
        seen.append(name)
        return x["observations"][name]

    def change(info):
        assert len(info["trace"]) == 1 and info["trace"][0]["label"] == "supported"
        assert len(seen) == 2
        return info["remaining"][0]

    assert v6.execute(x["mission"], plan, read, replan=change)["status"] == "abstained"
    assert set(seen[0]) == {"question", "context", "menu"}
    assert seen[1:] == x["proposal"]["order"][:2]


@pytest.mark.parametrize("target", ["nonexistent", "fable-review"])
def test_replan_cannot_expand_authority(target):
    memory = v6.Memory()
    assert (
        run(example(), memory=memory, learn=True, replan=lambda _: target)["reason"]
        == "invalid_replan"
    )
    assert not memory.episodes


def test_advice_cannot_select_new_tool_or_change_budget():
    x = example()
    x["proposal"]["order"][0] = "tool"
    with pytest.raises(ValueError):
        run(x)
    x = example()
    x["proposal"]["grant"] = True
    with pytest.raises(ValueError):
        run(x)
    x = example()
    x["mission"]["budget"] = 1
    assert len(run(x)["trace"]) == 1
    x["mission"]["budget"] = 4
    with pytest.raises(ValueError):
        run(x)


def test_memory_reload_frozen_transfer_and_context_isolation():
    x = example()
    m = v6.Memory()
    run(x, memory=m, learn=True)
    assert m.episodes[0].rewards == {"fable-review": 0, "schema-contract-audit": 1}
    with pytest.raises(ValueError):
        run(x, memory=m, learn=True)
    m = v6.Memory.model_validate_json(m.model_dump_json()).freeze()
    before = m.model_dump_json()
    x["mission"]["episode"] = "fresh"
    with pytest.raises(ValueError):
        run(x, memory=m, learn=True)
    for policy in [v6.portable, neocortex.replay]:
        r = run(x, memory=m, policy=policy)
        assert r["history"] == 1 and len(r["trace"]) == 1
    assert m.model_dump_json() == before
    with pytest.raises(ValueError):
        run(x, memory=m, policy=lambda *_: "unlisted")
    x["mission"]["context"] = "elsewhere"
    assert run(x, memory=m)["history"] == 0
    x["mission"]["context"] = "warehouse"
    x["mission"]["probes"]["fable-review"] = ["unverified"]
    assert run(x, memory=m)["history"] == 0


def test_bad_unobserved_inputs_do_not_train():
    x = example()
    m = v6.Memory()
    del x["observations"]["schema-contract-audit"]
    assert run(x, memory=m, learn=True)["reason"] == "read_error"
    x["observations"]["fable-review"]["record"] = {}
    assert run(x, memory=m, learn=True)["reason"] == "unverified_probe"
    assert not m.episodes


def test_filing_still_requires_exact_policy_and_grant():
    k = "k001"
    data = b.records(k, "fable-review")
    filing, _, writes = b.sandbox(k, data)
    x = example()
    x["mission"]["episode"] = k
    x["observations"]["fable-review"] = dict(record=data["fable-review"])
    altered = example()
    altered["mission"]["episode"] = k
    altered["observations"]["fable-review"] = dict(
        record=dict(claims=["other"], contradicted=["other"], observed=[])
    )
    assert run(altered, filing=filing)["action"]["reason"] == "no_grant"
    assert not writes
    assert run(x, filing=filing)["status"] == "completed"
    assert run(x, filing=filing)["action"]["reason"] == "not_reserved"
    assert len(writes) == 1
    filing.records["scope"]["evidence"] = []
    assert run(x, filing=filing)["action"]["reason"] == "check:scope"
    assert len(writes) == 1


def test_cli_read_only_and_no_clobber(tmp_path, capsys):
    path = tmp_path / "mem.json"
    args = ["v6", str(ROOT / "examples/v6/first.yaml"), "--learn-to", str(path)]
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "diagnosed"
    original = path.read_bytes()
    assert cli.main(args) == 2
    assert path.read_bytes() == original
    assert (
        cli.main(["v6", str(ROOT / "examples/v6/next.yaml"), "--memory", str(path)])
        == 0
    )
    assert len(json.loads(capsys.readouterr().out)["trace"]) == 1
    assert path.read_bytes() == original


def test_pairs_and_test_partitions():
    env = b.scenarios()

    def themes(phase):
        return {t["theme"] for t in env.values() if t["phase"] == phase}

    assert [len(themes(p)) for p in b.PHASES] == [10, 8, 2]
    assert len(set.union(*(themes(p) for p in b.PHASES))) == 20
    a = [dict(id=i, correct=True) for i in range(6)]
    other = [dict(id=i, correct=False) for i in range(6)]
    assert b.compare(a, other)["p_two_sided"] == 0.03125
    assert b.compare(a, a)["p_two_sided"] == 1
    with pytest.raises(ValueError):
        b.compare(a, other[::-1])
