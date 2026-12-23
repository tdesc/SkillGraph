import json
from pathlib import Path
import pytest
from skillgraph import cli, cli_v9, governed, v9, bench_v8


ROOT = Path(__file__).parents[1]
COUNTS = dict(input_tokens=12, cached_input_tokens=10, output_tokens=3)


def item(key, scope="test"):
    return dict(id=key, scope=scope, data=dict(public=key, private="do not send"))


def run(items, invoke=None, **policy):
    return v9.govern(
        items,
        local=lambda d: "done" if d["public"] == "known" else None,
        project=lambda d: dict(public=d["public"]),
        invoke=invoke or (lambda b, e: (dict.fromkeys(b, "yes"), COUNTS)),
        validate=lambda x: {"yes": True, "no": False}[x],
        policy=policy,
    )


def test_separate_context_and_local_evidence():
    seen = []

    def invoke(b, e):
        seen.append((b, e))
        return dict.fromkeys(b, "yes"), COUNTS

    r = run(
        [item("a"), item("b", "next"), item("c"), item("known")], invoke, effort="high"
    )
    assert [list(b) for b, e in seen] == [["a", "c"], ["b"]]
    assert all(e == "high" for b, e in seen)
    assert "private" not in repr(seen) and "known" not in repr(seen)
    assert (
        r["known_tokens"] == 30
        and r["usage_complete"]
        and r["results"]["known"]["status"] == "local"
    )


@pytest.mark.parametrize(
    "policy,reason",
    [
        (dict(max_calls=0), "call_limit"),
        (dict(max_bytes=1), "context_limit"),
        (dict(token_threshold=0), "token_threshold"),
    ],
)
def test_no_budget_still_allows_local(policy, reason):
    r = run([item("a"), item("known")], **policy)
    assert r["calls"] == [] and r["results"]["a"]["reason"] == reason
    assert r["results"]["known"]["status"] == "local"


def test_oversize_never_truncates_neighbors():
    a = item("oversized")
    a["data"]["public"] = "ю" * 40
    r = run([item("a"), a, item("c")], max_bytes=35)
    assert r["results"]["oversized"]["reason"] == "context_limit"
    assert [c["ids"] for c in r["calls"]] == [["a"], ["c"]]


def test_measured_stop_includes_last_call():
    r = run([item("a"), item("b")], batch_size=1, token_threshold=10)
    assert len(r["calls"]) == 1 and r["known_tokens"] == 15
    assert r["results"]["b"]["reason"] == "token_threshold"


def test_unknown_usage_suspends_further_calls():
    r = run([item("a"), item("b")], lambda b, e: ({"a": "yes"}, None), batch_size=1)
    assert r["results"]["a"]["value"] is True and not r["usage_complete"]
    assert r["results"]["b"]["reason"] == "missing_usage" and len(r["calls"]) == 1


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"a": "yes", "b": "wrong"},
        {"a": "yes"},
        {"a": "yes", "b": "yes", "extra": "yes"},
    ],
)
def test_batch_admission_atomic(response):
    r = run(
        [item("a"), item("b"), item("c")], lambda b, e: (response, COUNTS), batch_size=2
    )
    assert all(x["status"] == "held" for x in r["results"].values())
    assert len(r["calls"]) == 1 and r["known_tokens"] == 15


def test_bad_limit_and_duplicate_fail_before_calls():
    with pytest.raises(ValueError):
        run([item("a")], max_calls=-1)
    with pytest.raises(ValueError):
        run([item("a"), item("a", "elsewhere")])


def test_cli_default_local(capsys):
    assert cli.main(["v9", str(ROOT / "examples/v9/local.yaml")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["calls"] == [] and out["results"]["release"]["value"]["result"] == "hold"
    assert cli.main(["v9", str(ROOT / "examples/v9/mixed.yaml")]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "partial"


def test_cli_projects_and_validates(monkeypatch, capsys):
    seen = []

    def client(endpoint, model, batch, effort):
        seen.append(batch)
        return dict(owner="platform", reviewer="design"), COUNTS

    monkeypatch.setattr(cli_v9, "call", client)
    args = [
        "v9",
        str(ROOT / "examples/v9/mixed.yaml"),
        "--model",
        "test",
        "--endpoint",
        "mock",
    ]
    assert cli.main(args) == 0
    assert set(seen[0]) == {"owner", "reviewer"} and "deployed" not in repr(seen)
    assert json.loads(capsys.readouterr().out)["known_tokens"] == 15
    monkeypatch.setattr(
        cli_v9, "call", lambda *_: ({"owner": "deploy", "reviewer": "design"}, COUNTS)
    )
    assert cli.main(args) == 1
    assert (
        json.loads(capsys.readouterr().out)["results"]["reviewer"]["status"] == "held"
    )


@pytest.mark.parametrize(
    "budget,case,nwrites",
    [(0, "ok", 0), (1, "ok", 1), (1, "denied", 0), (1, "conflict", 0)],
)
def test_governed_v8_does_not_change_filing_policy(budget, case, nwrites):
    names = list(bench_v8.FAULTS)
    filing, _, primary, confirm, writes = bench_v8.environment(
        "case", dict(case=case, fault=names[-1]), False
    )
    spec = dict(
        version=8,
        question="Which issue?",
        episode="case",
        context="test",
        probes={k: [v] for k, v in bench_v8.FAULTS.items()},
        budget=2,
    )
    r = governed.execute(
        spec,
        lambda _: dict(order=names, confident=True),
        primary.__getitem__,
        confirm,
        filing=filing,
        should_revise=lambda _: True,
        invoke=lambda b, e: ({"revision": names[-1]}, COUNTS),
        policy=dict(max_calls=budget),
    )
    assert len(writes) == nwrites and r["governor"]["calls"] == budget
    assert r["trace"][1]["skill"] == (names[-1] if budget else names[1])
