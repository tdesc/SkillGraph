import copy
import json
import subprocess
import sys
import pytest
from benchmarks.transfer import audit, inventory, trial
from benchmarks.transfer.inspect_change import inspect_change
from skillgraph import transfer as t, transfer_analysis as analysis, skillbench, v7, v8
from skillgraph.study import read


def counts(**kw):
    return dict(dict(A=[0, 0], B=0, C=0, D=0), **kw)


def example(**kw):
    return dict(
        dict(
            id="q000",
            rank="ABCD",
            strong=False,
            local=counts(),
            remote=counts(),
            first="B",
            second=False,
            next="B",
            blind="",
        ),
        **kw,
    )


def test_git_diff_and_independent_file_index(tmp_path):
    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            cwd=tmp_path,
            text=True,
        )

    git("init", "-q")
    p = tmp_path / "app"
    p.mkdir()
    (p / "old.py").write_text("print(1)\n")
    git("add", ".")
    git("commit", "-qm", "first")
    (p / "old.py").rename(p / "new.py")
    (p / "lib.proto").write_text("data")
    (tmp_path / "Dockerfile").write_text("FROM scratch")
    git("add", ".")
    git("commit", "-qm", "second")
    sha = git("rev-parse", "HEAD").strip()
    remote = [
        dict(filename="app/new.py", status="renamed", previous_filename="app/old.py"),
        dict(filename="app/lib.proto", status="added"),
        dict(filename="Dockerfile", status="added"),
    ]
    result = inspect_change(tmp_path, sha, remote)
    assert result["comparison"] == "equal" and result["counts"] == counts(
        A=[2, 0], B=1, C=1, D=1
    )
    assert inspect_change(tmp_path, sha, remote[:-1])["comparison"] == "signals_differ"
    assert inspect_change(tmp_path, sha)["comparison"] == "unobserved"
    with pytest.raises(ValueError):
        inventory.local(tmp_path, "--help")
    with pytest.raises(ValueError):
        inventory.remote([])


def test_remote_test_exclusion_and_move_back():
    files = [
        dict(filename=n, status="modified")
        for n in (
            "app/tests/old.py",
            "scripts/a_test.py",
            "crates/tests/t.rs",
            "tests/foo.ts",
            "app/not_a_test.rs",
            "scripts/check.sh",
            "Cargo.toml",
            ".github/workflows/test.yaml",
        )
    ]
    files.extend(
        [
            dict(filename="a", previous_filename="b", status="renamed"),
            dict(filename="b", previous_filename="a", status="renamed"),
        ]
    )
    assert inventory.remote(files) == counts(A=[1, 5], B=1, D=1)


@pytest.mark.parametrize(
    "key,data",
    [
        ("A", counts(A=[1, 0])),
        ("B", counts(B=2)),
        ("C", counts(C=1)),
        ("D", counts(D=1)),
    ],
)
def test_all_real_engines_respect_first_hit_and_witness(key, data):
    c = example(
        rank=key + "".join(x for x in t.CHECKS if x != key), local=data, remote=data
    )
    for arm, m in [("v7", v7.Memory()), ("fixed", v8.Memory()), ("v8", v8.Memory())]:
        r = t.graph(c, arm, m, None)
        assert r["answer"] == r["path"] == key
        assert r["witness"] == (None if arm == "v7" else "confirmed")
    c["remote"] = counts()
    r = t.graph(c, "v8", v8.Memory(), None)
    assert r["witness"] == "conflict" and not r["answer"]


def test_checked_miss_does_not_expose_remaining_counts_or_reference():
    c = example(
        title="Review", local=counts(A=[3, 1], B=4, D=1), remote=counts(B=4, D=1)
    )
    seen = []
    result = t.execute([c], lambda _, packet: seen.append(packet) or "D")[0]
    assert seen == [
        dict(first="A", counts=[3, 1], label="documented", allowed=list("BCD"))
    ]
    assert result["v8"]["path"] == "AD" and result["v8"]["answer"] == "D"
    assert result["fixed"]["path"] == result["v7"]["path"] == "AB"


def test_empty_is_not_proof():
    rows = t.execute([example()], lambda c, p: "B")
    assert all(v["answer"] == "" and len(v["path"]) == 2 for v in rows[0].values())


def test_no_exposed_private_metadata_or_reordered_rows():
    cases = [example(id=f"q{i:03}") for i in range(120)]
    d = dict(cases=cases, rows=[{} for _ in cases], usage={})
    analysis.validate_public(d)
    cases[0]["title"] = "private"
    with pytest.raises(ValueError):
        analysis.validate_public(d)
    del cases[0]["title"]
    cases.reverse()
    with pytest.raises(ValueError):
        analysis.validate_public(d)


def test_phase_order_and_sign_flip():
    assert t.paired([dict(x=True, y=False)] * 96, "x", "y") == dict(
        wins=96, losses=0, blocks=[12] * 8, p=2 / 256
    )


def test_controls_use_only_earlier_observations():
    cases = [example(local=counts(C=2), remote=counts(C=2)) for _ in range(24)]
    cases.extend(example(local=counts(D=1), remote=counts(D=1)) for _ in range(96))
    rows = [dict.fromkeys(t.ARMS, dict(path="AB", answer="")) for _ in cases]
    stats = analysis.extra(cases, rows)
    assert (
        stats["pair"] == "AC"
        and stats["warm_pair"]["found"] == 0
        and stats["scan"]["found"] == 96
    )


def test_frozen_corpus_and_replay():
    audit.audit(replay=True)
    d = read(trial.HERE / "study.json")
    result = t.analyze(d["cases"], d["rows"])
    assert result["holdout"]["n"] == 96 and result["all"]["positive"] == 37
    assert result["different_counts"] == 1 and result["different_flags"] == 0
    assert result["revisions"] and result["all"]["flags"]["C"] == 0


def test_published_cli_and_tamper(monkeypatch, capsys, tmp_path):
    target = tmp_path / "out.jsonl"
    monkeypatch.setattr(
        sys,
        "argv",
        ["skillbench", "transfer", str(trial.HERE), "--details", str(target)],
    )
    skillbench.main()
    summary = json.loads(capsys.readouterr().out)
    assert len(target.read_text().splitlines()) == 120
    assert summary["usage"]["revise"]["calls"] == summary["revisions"]
    raw = read(trial.HERE / "study.json")
    bad = copy.deepcopy(raw)
    bad["cases"][0]["next"] = "A"
    bad["rows"][0]["v8"]["path"] = "AA"
    with pytest.raises(ValueError):
        t.analyze(bad["cases"], bad["rows"])
    (tmp_path / "study.json").write_text(json.dumps(bad))
    (tmp_path / "manifest.json").write_bytes(
        (trial.HERE / "manifest.json").read_bytes()
    )
    with pytest.raises(ValueError, match="study changed"):
        analysis.score(tmp_path)
