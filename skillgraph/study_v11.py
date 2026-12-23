"""Replay v10 controls and v11's separately charged paired exploration."""

from . import study_v10, v11
from .study import read, require, usage
from .study_v9 import local, OPTIONS
from .bench_v6 import digest


def evaluate(data):
    require(set(data) == {"cases", "calls"}, "unexpected fields")
    cases = data["cases"]
    calls = data["calls"]
    controls = dict(cases=cases, calls=[r for r in calls if r["arm"] != "v11"])
    result, rows = study_v10.evaluate(controls)
    jobs = {}
    for call in calls:
        if call["arm"] != "v11":
            continue
        require(
            set(call) == {"wave", "arm", "batch", "profile", "answers", "usage"}
            and set(call["usage"])
            <= {"input_tokens", "output_tokens", "cached_input_tokens"},
            "receipt",
        )
        jobs.setdefault((call["wave"], call["batch"]), []).append(call)
    memory = v11.Memory()
    decisions = []
    for wave in range(3):
        feedback = []
        for b in range(4):
            group = cases[32 * wave : 32 * (wave + 1)][b::4]
            queue = jobs.pop((wave, b), [])

            def invoke(profile, batch):
                r = queue.pop(0)
                require(
                    profile == r["profile"] and set(batch) == set(r["answers"]),
                    "incorrect route",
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
            out = v11.route(items, invoke, memory=memory, calibrate=wave == 0)
            require(
                not queue and out["usage_complete"] and not out["stopped"],
                "route drift",
            )
            if wave == 0:
                feedback.append((out, {c["id"]: c["link"] for c in group}))
            else:
                decisions.append(
                    dict(
                        wave=wave,
                        batch=b,
                        split=len(set(out["initial"].values())) > 1,
                        followups=len(out["followup"]),
                        gain=out["expected_gain"],
                        cost=out["incremental_cost"],
                        calls=len(out["calls"]),
                    )
                )
            for c in group:
                r = out["results"][c["id"]]
                require(r["status"] == "answered", "missing choice")
                link = r["choice"] == c["link"]
                flags = local(c["remote"]) == c["flags"]
                rows.append(
                    dict(
                        id=c["id"],
                        group=c["group"],
                        ambiguous=c["ambiguous"],
                        wave=wave,
                        arm="v11",
                        trace=r["trace"],
                        first=r["trace"][0]["choice"] == c["link"],
                        link=link,
                        flags=flags,
                        joint=link and flags,
                    )
                )
        for out, truth in feedback:
            memory.observe(out, truth)
    require(not jobs, "orphan receipts")
    result.update(
        total=usage(calls),
        decisions=decisions,
        calibration=memory.model_dump()["stats"]["review"],
    )
    for sample in ("all", "holdout"):
        selected = [r for r in rows if sample == "all" or r["wave"]]
        counted = [c for c in calls if sample == "all" or c["wave"]]
        metrics = study_v10.summarize(selected, counted, ("v11",))["v11"]
        # The second calibration answer is a shadow review, never a replacement.
        metrics["escalated"] = sum(d["followups"] for d in decisions)
        metrics["final_profiles"] = {}
        for r in selected:
            if r["arm"] == "v11":
                p = r["trace"][-1 if r["wave"] else 0]["profile"]
                metrics["final_profiles"][p] = metrics["final_profiles"].get(p, 0) + 1
        result[sample]["v11"] = metrics
    return result, rows


def score(folder, replay_calls=False):
    data = read(folder / "study.json")
    require(digest(data) == read(folder / "manifest.json")["study"], "study changed")
    result, rows = evaluate(data)
    require(result == read(folder / "results.json"), "scores changed")
    return result, rows
