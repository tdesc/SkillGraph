"""Public recomputation of effort, exact task outcomes and governor routing."""

from itertools import product
from . import v9, transfer
from .study import read, require, usage
from .bench_v6 import digest

ARMS = ("plain-medium", "plain-high", "v9-medium", "v9-high")
OPTIONS = tuple("ABCD")


def local(counts):
    return "".join(sorted(transfer.truth(counts)))


def check(data):
    require(set(data) == {"cases", "usage"} and len(data["cases"]) == 48, "corpus")
    ids = set()
    for i, c in enumerate(data["cases"]):
        require(
            set(c)
            == {"id", "link", "local", "remote", "answers", "group", "ambiguous"},
            "unexpected private fields",
        )
        ids.add(c["id"])
        require(
            c["group"] == i // 4
            and type(c["ambiguous"]) is bool
            and c["link"] in OPTIONS,
            "invalid key",
        )
        for counts in (c["local"], c["remote"]):
            require(
                set(counts) == set(OPTIONS)
                and len(counts["A"]) == 2
                and all(
                    type(n) is int and n >= 0
                    for n in [*counts["A"], counts["B"], counts["C"], counts["D"]]
                ),
                "counts",
            )
        require(set(c["answers"]) == set(ARMS), "unpaired arms")
        for arm, a in c["answers"].items():
            require(
                set(a) == {"link", "flags"} and a["link"] in OPTIONS,
                "malformed response",
            )
            require(
                a["flags"] == "".join(k for k in OPTIONS if k in a["flags"]),
                "invalid flags",
            )
            if arm.startswith("v9"):
                require(a["flags"] == local(c["local"]), "local drift")
    require(ids == {f"q{i:02}" for i in range(48)}, "episode ids")
    jobs = {
        f"{a}-{b}-{j}"
        for a in ARMS
        for b in range(8)
        for j in range(6 if a.startswith("plain") else 1)
    }
    for r in data["usage"]:
        require(
            set(r) == {"job", "arm", "usage"}
            and r["job"] in jobs
            and r["arm"] == r["job"].rsplit("-", 2)[0],
            "invalid receipt",
        )
        require(
            set(r["usage"]) == {"input_tokens", "output_tokens", "cached_input_tokens"}
            and usage([r])["total_tokens"] is not None,
            "usage",
        )
        jobs.remove(r["job"])
    require(not jobs, "missing calls")


def paired(rows, a, b, metric):
    diffs = [0] * 12
    wins = losses = 0
    for row in rows:
        delta = int(row[a][metric]) - int(row[b][metric])
        wins += delta > 0
        losses += delta < 0
        diffs[row["group"]] += delta
    extreme = sum(
        abs(sum(x * y for x, y in zip(signs, diffs))) >= abs(sum(diffs))
        for signs in product([-1, 1], repeat=12)
    )
    return dict(
        wins=wins, losses=losses, ties=len(rows) - wins - losses, group_p=extreme / 4096
    )


def evaluate(data):
    check(data)
    rows = []
    for c in data["cases"]:
        reference = local(c["remote"])
        r = dict(id=c["id"], group=c["group"], ambiguous=c["ambiguous"])
        for arm, a in c["answers"].items():
            link = a["link"] == c["link"]
            flags = a["flags"] == reference
            r[arm] = dict(link=link, flags=flags, joint=link and flags)
        rows.append(r)
    metrics = ("link", "flags", "joint")
    scores = {}
    for arm in ARMS:
        u = usage(r for r in data["usage"] if r["arm"] == arm)
        scores[arm] = dict(
            **{m: sum(r[arm][m] for r in rows) for m in metrics},
            distinct_link=sum(r[arm]["link"] and not r["ambiguous"] for r in rows),
            distinct_joint=sum(r[arm]["joint"] and not r["ambiguous"] for r in rows),
            usage=u,
        )
    pairs = {}
    for a, b in (
        ("v9-medium", "plain-medium"),
        ("v9-high", "plain-high"),
        ("v9-medium", "v9-high"),
        ("plain-medium", "plain-high"),
    ):
        pairs[a + "/" + b] = {m: paired(rows, a, b, m) for m in ("link", "joint")}
    return dict(
        n=len(rows),
        distinct=sum(not r["ambiguous"] for r in rows),
        arms=scores,
        paired=pairs,
        flags_equal=sum(local(c["local"]) == local(c["remote"]) for c in data["cases"]),
        total=usage(data["usage"]),
    ), rows


def replay(data):
    """Replay scheduling with opaque semantic inputs, never reconstruct private text."""
    from random import Random

    rng = Random(92113)
    blocks = []
    for j in range(4):
        indices = list(range(j, 48, 4))
        rng.shuffle(indices)
        blocks.extend((indices[:6], indices[6:]))
    rng.shuffle(blocks)
    counters = {r["job"]: r["usage"] for r in data["usage"]}
    for i, block in enumerate(blocks):
        cases = {data["cases"][n]["id"]: data["cases"][n] for n in block}
        for arm in ARMS:
            plain = arm.startswith("plain")
            effort = arm.split("-")[1]
            items = []
            for key, c in cases.items():
                items.append(
                    dict(
                        id=key,
                        scope="review",
                        data=dict(semantic=True, counts=c["local"]),
                    )
                )
                if not plain:
                    items.append(
                        dict(id="f" + key, scope="review", data=dict(counts=c["local"]))
                    )
            tags = iter(range(6 if plain else 1))

            def invoke(batch, level):
                require(level == effort, "effort")
                idx = next(tags)
                requested = list(cases)[idx : idx + 1] if plain else list(cases)
                require(list(batch) == requested, "wrong group")
                answers = {k: cases[k]["answers"][arm] for k in batch}
                if not plain:
                    require(
                        all("counts" not in v for v in batch.values()),
                        "unnecessary context",
                    )
                    answers = {k: v["link"] for k, v in answers.items()}
                return answers, counters[f"{arm}-{i}-{idx}"]

            out = v9.govern(
                items,
                local=lambda d: None if "semantic" in d else local(d["counts"]),
                project=lambda d: d if plain else {"semantic": True},
                invoke=invoke,
                validate=lambda x: x,
                policy=dict(
                    effort=effort,
                    batch_size=1 if plain else 6,
                    max_calls=6 if plain else 1,
                ),
            )
            require(
                not out["stopped"] and len(out["calls"]) == (6 if plain else 1),
                "scheduling drift",
            )
            for key, c in cases.items():
                value = out["results"][key]["value"]
                if not plain:
                    value = dict(link=value, flags=out["results"]["f" + key]["value"])
                require(value == c["answers"][arm], "answer drift")


def score(folder, replay_calls=False):
    data = read(folder / "study.json")
    require(digest(data) == read(folder / "manifest.json")["study"], "study changed")
    result, rows = evaluate(data)
    if replay_calls:
        replay(data)
    require(result == read(folder / "results.json"), "scores changed")
    return result, rows
