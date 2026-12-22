"""One batch per profile, arm and skill group. The caller supplies live generation."""

import json
from types import FunctionType

from skillgraph import adaptive as router, v4


def obj(**d):
    return dict(
        type="object", additionalProperties=False, properties=d, required=list(d)
    )


def forced(mode):
    # private namespace per fixed arm; no shared monkeypatches
    fn = router.adaptive
    copy = FunctionType(
        fn.__code__, dict(fn.__globals__, _policy=lambda *args: (mode, "fixed", None))
    )
    copy.__kwdefaults__ = fn.__kwdefaults__
    return copy


def setup(t, labels):
    n = t["skill"]
    q = t["question"] + " Choose one decision label from " + ", ".join(labels[n]) + ". "
    if t["options"]:
        q += "Also choose the best interpretation. " + json.dumps(t["options"])
    else:
        q += "No interpretation. Use - for the option."
    sel = dict(
        version=4,
        steps=[dict(id="s", record="a", skill=n)],
        unanswered=False,
        explain=bool(t["options"]),
    )
    return dict(question=q, records=dict(a=t["data"])), sel


class NeedsGeneration(Exception):
    pass


def batch(job, tasks, plan, labels, stats, ask, baseline):
    models, skills = plan["profiles"], plan["skills"]
    s = dict(type="string")
    arm, k, j = job
    m = models[k]
    n = skills[j]
    name = arm + str(k) + str(j)
    group = {i: t for i, t in tasks.items() if int(i[1]) == j}
    execute = (
        forced({"T": "text", "H": "hybrid"}[arm])
        if arm in "TH"
        else baseline.adaptive
        if arm == "B"
        else router.adaptive
    )
    prompts = {}
    done = {}

    def once(i, t, answers=None):
        req, sel = setup(t, labels)
        if arm == "H":
            sel["explain"] = True
        if arm == "G":
            plan = router.select(req, lambda _: sel)
            return dict(
                mode="graph",
                reason="fixed",
                **v4.compose(plan.graph_plan(), req["records"]),
            )

        def generate(text):
            if answers is None:
                prompts[i] = text
                raise NeedsGeneration()
            assert prompts[i] == text
            return answers[i]["label"] + " " + answers[i]["option"]

        return execute(
            req,
            lambda _: sel,
            execute=True,
            generate=generate,
            model=m,
            calibration=stats if arm in "AB" else None,
        )

    for i, t in group.items():
        if arm == "B" and n not in baseline.v4.candidates({"a": t["data"]})["a"]:
            continue
        try:
            done[i] = once(i, t)
        except NeedsGeneration:
            pass
    answers = {}
    if prompts:
        packets = {i: json.loads(txt.split("\n", 1)[1]) for i, txt in prompts.items()}
        guides = [d.pop("instructions") for d in packets.values()]
        assert all(d == guides[0] for d in guides)
        instr = {txt.split("\n", 1)[0] for txt in prompts.values()}
        assert len(instr) == 1
        req = dict(
            request_id="decisions-" + str(j),
            system="No tools, files, delegation or external actions. Use only the given data. Each item is independent. Return the specified JSON with plain strings.",
            prompt=instr.pop()
            + " The shared instructions apply to each item separately. Give the exact requested label and the option letter A/B/C or - when no interpretation is requested. No other text.",
            instructions=guides[0],
            items=packets,
            response_schema=obj(**{i: obj(label=s, option=s) for i in packets}),
        )
        answers = ask(name, m, req)
        for i in prompts:
            done[i] = once(i, group[i], answers)
    rows = {}
    for i, r in done.items():
        assert "text_error" not in r and ("model_text" in r) == (i in prompts)
        a = answers.get(i, {})
        label = (
            r["results"]["s"].get("result", "<missing>")
            if "results" in r
            else a["label"]
        )
        rows[i] = dict(
            status=r["status"],
            mode=r["mode"],
            reason=r["reason"],
            label=label,
            option=a.get("option", "-"),
            generated_label=a.get("label"),
        )
    return rows
