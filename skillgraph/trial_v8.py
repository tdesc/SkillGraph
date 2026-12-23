"""Matched first decisions and an independent live model-in-the-loop arm."""

from concurrent.futures import Future, ThreadPoolExecutor
from queue import Queue
from . import bench_v8 as bench, packets_v8 as packets
from .study import require
from .stream_v8 import scenarios, batches


def simulate(questions, plans, exchange):
    env = scenarios()
    arms = {}
    captured = {}
    for arm in (*bench.LEGACY, "fixed"):
        state = bench.memory(arm)
        arm_rows = arms[arm] = {}
        for k, t in env.items():

            def capture(packet):
                captured[k] = packet
                return packet["remaining"][0]

            arm_rows[k] = bench.run(
                k,
                t,
                questions[k]["ticket"],
                plans[k],
                arm,
                state,
                capture if arm == "fixed" else None,
            )
    jobs = []
    order = []
    for i, g in batches():
        subset = {k: captured[k] for k in g if k in captured}
        if not subset:
            continue
        for arm in ("blind", "note", "feedback"):
            tag = f"{arm}-{i:02}"
            jobs.append(packets.retry_job(tag, arm, subset, questions))
            order.append((tag, arm, subset))
    raw = exchange(jobs)
    answers = {a: {} for a in bench.MATCHED[1:]}
    for tag, arm, subset in order:
        answers[arm].update(packets.revised(raw, tag, subset))
    for arm in bench.MATCHED[1:]:
        state = bench.memory(arm)
        arms[arm] = {}
        for k, t in env.items():

            def revise(request):
                return answers[arm][k]

            r = bench.run(k, t, questions[k]["ticket"], plans[k], arm, state, revise)
            require(
                r["path"][0] == arms["fixed"][k]["path"][0], "unpaired first choice"
            )
            if k in captured:
                require(
                    r["revision"][0]["request"] == captured[k],
                    "feedback packet changed",
                )
                require(
                    r["revision"][0]["choice"] == answers[arm][k],
                    "revision not consumed",
                )
            arms[arm][k] = r
    arms["online"] = live(env, questions, plans, exchange)
    return arms


def live(env, questions, plans, exchange):
    """Suspend actual v6 probe callbacks until a fresh response arrives per round."""
    states = {t["site"]: bench.memory("online") for t in env.values()}
    output = {}

    def one(k, queue, future):
        sent = False

        def ask(request):
            nonlocal sent
            sent = True
            queue.put((k, request))
            return future.result(timeout=210)

        try:
            t = env[k]
            return bench.run(
                k, t, questions[k]["ticket"], plans[k], "online", states[t["site"]], ask
            )
        finally:
            if not sent:
                queue.put((k, None))

    with ThreadPoolExecutor(max_workers=len(states)) as pool:
        for i in sorted({t["round"] for t in env.values()}):
            ids = [k for k, t in env.items() if t["round"] == i]
            require(
                len({env[k]["site"] for k in ids}) == len(ids),
                "concurrent site updates",
            )
            queue = Queue()
            waiting = {k: Future() for k in ids}
            jobs = {k: pool.submit(one, k, queue, waiting[k]) for k in ids}
            try:
                requests = {
                    k: r
                    for k, r in (queue.get(timeout=60) for _ in ids)
                    if r is not None
                }
                if requests:
                    tag = f"online-{i:02}"
                    raw = exchange(
                        [packets.retry_job(tag, "online", requests, questions)]
                    )
                    for k, n in packets.revised(raw, tag, requests).items():
                        waiting[k].set_result(n)
            finally:
                for f in waiting.values():
                    if not f.done():
                        f.set_result(None)
            for k, job in jobs.items():
                output[k] = job.result()
                if k in requests:
                    require(
                        output[k]["revision"][0]["choice"] == waiting[k].result(),
                        "live choice not consumed",
                    )
    return output
