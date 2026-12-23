"""Reconstruct the scheduler and delayed feedback before comparing matched outcomes."""

from collections import Counter, defaultdict
from . import v10
from .study_v9 import local, OPTIONS
from .study import read, require, usage
from .bench_v6 import digest


def replay(data):
    cases = data["cases"]
    require(
        set(data) == {"cases", "calls"}
        and len(cases) == 96
        and {c["id"] for c in cases} == {f"q{i:02}" for i in range(96)},
        "corpus",
    )
    for i, c in enumerate(cases):
        require(
            set(c)
            == {"id", "group", "link", "cue", "local", "remote", "flags", "ambiguous"}
            and c["group"] == i // 4
            and type(c["ambiguous"]) is bool
            and c["link"] in OPTIONS
            and c["cue"] in (*OPTIONS, None),
            "case",
        )
        for counts in (c["local"], c["remote"]):
            require(
                set(counts) == set(OPTIONS)
                and len(counts["A"]) == 2
                and all(
                    type(n) is int and n >= 0
                    for n in [*counts["A"], counts["B"], counts["C"], counts["D"]]
                ),
                "inventory",
            )
        require(local(c["local"]) == c["flags"], "flag drift")
    jobs = defaultdict(list)
    for r in data["calls"]:
        require(
            set(r) == {"wave", "arm", "batch", "profile", "answers", "usage"}
            and set(r["usage"])
            <= {"input_tokens", "output_tokens", "cached_input_tokens"},
            "receipt",
        )
        jobs[r["wave"], r["arm"], r["batch"]].append(r)
    memory = v10.Memory()
    rows = []
    for wave in range(3):
        feedback = []
        for arm in v10.MODES:
            for b in range(4):
                group = cases[32 * wave : 32 * (wave + 1)][b::4]
                queue = jobs.pop((wave, arm, b), [])

                def invoke(profile, batch):
                    r = queue.pop(0)
                    require(
                        profile == r["profile"] and set(batch) == set(r["answers"]),
                        "route drift",
                    )
                    return r["answers"], r["usage"]

                items = [
                    dict(
                        id=c["id"],
                        scope="review",
                        choices=list(OPTIONS),
                        evidence={},
                        cue=c["cue"],
                    )
                    for c in group
                ]
                explore = (
                    list(v10.PROFILES)[b] if wave == 0 and arm == "adaptive" else None
                )
                out = v10.route(items, invoke, mode=arm, memory=memory, explore=explore)
                require(
                    not queue and out["usage_complete"] and not out["stopped"],
                    "receipt or routing drift",
                )
                for c in group:
                    r = out["results"][c["id"]]
                    require(r["status"] == "answered", "missing decision")
                    link = r["choice"] == c["link"]
                    flags = local(c["remote"]) == c["flags"]
                    rows.append(
                        dict(
                            id=c["id"],
                            group=c["group"],
                            ambiguous=c["ambiguous"],
                            wave=wave,
                            arm=arm,
                            trace=r["trace"],
                            first=r["trace"][0]["choice"] == c["link"],
                            link=link,
                            flags=flags,
                            joint=link and flags,
                        )
                    )
                if arm == "adaptive" and wave < 2:
                    feedback.append((out, {c["id"]: c["link"] for c in group}))
        for result, truth in feedback:
            memory.observe(result, truth)
    require(not jobs, "orphan calls")
    return rows


def paired(rows, baseline):
    delta = Counter()
    for r in rows:
        delta[r["group"]] += r["joint"] - baseline[r["id"]]
    dist = Counter({0: 1})
    for d in delta.values():
        new = Counter()
        for k, n in dist.items():
            new[k + d] += n
            new[k - d] += n
        dist = new
    p = sum(n for k, n in dist.items() if abs(k) >= abs(sum(delta.values()))) / sum(
        dist.values()
    )
    return dict(
        wins=sum(r["joint"] and not baseline[r["id"]] for r in rows),
        losses=sum(not r["joint"] and baseline[r["id"]] for r in rows),
        group_sign_p=p,
    )


def summarize(rows, calls, modes=v10.MODES):
    base = {r["id"]: r["joint"] for r in rows if r["arm"] == "astra-medium"}
    results = {}
    for arm in modes:
        group = [r for r in rows if r["arm"] == arm]
        counters = usage(r for r in calls if r["arm"] == arm)
        hits = sum(r["joint"] for r in group)
        results[arm] = dict(
            **counters,
            **paired(group, base),
            n=len(group),
            joint=hits,
            link=sum(r["link"] for r in group),
            flags=sum(r["flags"] for r in group),
            ambiguous_n=sum(r["ambiguous"] for r in group),
            ambiguous_hits=sum(r["ambiguous"] and r["joint"] for r in group),
            escalated=sum(len(r["trace"]) > 1 for r in group),
            helped=sum(not r["first"] and r["link"] for r in group),
            hurt=sum(r["first"] and not r["link"] for r in group),
            final_profiles=dict(Counter(r["trace"][-1]["profile"] for r in group)),
            tokens_per_success=round(counters["total_tokens"] / hits, 2)
            if hits
            else None,
        )
    return results


def evaluate(data):
    rows = replay(data)
    calls = data["calls"]
    return dict(
        total=usage(calls),
        all=summarize(rows, calls),
        holdout=summarize(
            [r for r in rows if r["wave"]], [r for r in calls if r["wave"]]
        ),
    ), rows


def score(folder, replay_calls=False):
    data = read(folder / "study.json")
    require(digest(data) == read(folder / "manifest.json")["study"], "study changed")
    result, rows = evaluate(data)
    require(result == read(folder / "results.json"), "scores changed")
    return result, rows
