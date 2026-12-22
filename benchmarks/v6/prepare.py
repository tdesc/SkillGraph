from benchmarks.v5.collect import STR, SYSTEM, obj, submit
from skillgraph.incidents import MENU, scenarios, records


def groups(items):
    keys = list(items)
    for i in range(0, len(keys), 10):
        yield i // 10, {k: items[k] for k in keys[i : i + 10]}


def jobs():
    for j, g in groups(scenarios()):
        yield (
            f"tickets-{j:02}",
            "gpt-6.3-astra",
            dict(
                system=SYSTEM,
                request_id=f"tickets-v6-{j}",
                prompt="Write a unique realistic incident ticket in English (12-24 words) per entry for this industry's software. For vague entries describe ONLY a downstream symptom compatible with several causes; for specific entries hint at the given failure in user language. No diagnoses, skill names, IDs, explanations, or commands. Use distinct concrete symptoms.",
                industry=next(iter(g.values()))["theme"],
                items={
                    k: ("vague" if t["vague"] else MENU[t["fault"]])
                    for k, t in g.items()
                },
                response_schema=obj(**dict.fromkeys(g, STR)),
            ),
        )
        yield (
            f"judge-{j:02}",
            "gpt-6.1-terra",
            dict(
                system=SYSTEM,
                request_id=f"review-v6-{j}",
                prompt="Independently identify the single anomalous check per incident from its five supplied records. Return the exact check name only as each value. The others are healthy.",
                checks=MENU,
                items={k: records(k, t["fault"]) for k, t in g.items()},
                response_schema=obj(**dict.fromkeys(g, STR)),
            ),
        )


if __name__ == "__main__":
    submit(list(jobs()))
