"""Small, closed-world YAML compiler. No dynamic imports or code from a spec."""

import json
from hashlib import sha256
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from .operators import OPS

LIMIT = 65536
SCHEMA = Draft202012Validator(
    json.loads(Path(__file__).with_name("schema.json").read_text())
)


class StrictLoader(yaml.SafeLoader):
    depth = 0

    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor or event.tag or self.depth >= 20:
            raise ValueError(
                f"line {event.start_mark.line + 1}: anchors, explicit tags or excessive depth"
            )
        self.depth += 1
        node = super().compose_node(parent, index)
        self.depth -= 1
        return node

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value in node.value:
            key = self.construct_object(key_node, deep=True)
            if type(key) is not str or key in result:
                raise ValueError(
                    f"line {key_node.start_mark.line + 1}: duplicate or non-string key {key!r}"
                )
            result[key] = self.construct_object(value, deep=True)
        return result


def load_yaml(raw):
    if len(raw) > LIMIT:
        raise ValueError("spec exceeds 64 KiB")
    obj = yaml.load(raw, Loader=StrictLoader)

    def check(v):
        if type(v) is dict:
            for x in v.values():
                check(x)
        elif type(v) is list:
            for x in v:
                check(x)
        elif type(v) not in (str, int, bool, type(None)):
            raise ValueError("unsupported YAML type")

    check(obj)
    return obj


def read(path):
    with Path(path).open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError(f"{path} exceeds 64 KiB")
    return data.decode("utf-8")


def source_hash(md):
    return sha256(md.encode()).hexdigest()


def validate(spec, registry):
    err = next(SCHEMA.iter_errors(spec), None)
    if err:
        raise ValueError(f"{err.json_path}: {err.message}")
    nodes = spec["nodes"]
    edges = {}
    for name, n in nodes.items():
        op = n["op"]
        if op not in registry:
            raise ValueError(f"{name}: unknown operation {op}")
        if set(n["routes"]) != set(registry[op].events):
            raise ValueError(f"{name}: expected routes {registry[op].events}")
        edges[name] = set(n["routes"].values())
        if "on_exhausted" in n:
            edges[name].add(n["on_exhausted"])
        unknown = edges[name] - set(nodes) - {"END"}
        if unknown:
            raise ValueError(f"{name}: unknown target {sorted(unknown)}")
    if spec["entry"] not in nodes:
        raise ValueError("unknown entry")
    seen = set()
    todo = [spec["entry"]]
    while todo:
        key = todo.pop()
        if key in seen or key == "END":
            continue
        seen.add(key)
        todo.extend(edges[key])
    if set(nodes) - seen:
        raise ValueError(f"unreachable nodes: {sorted(set(nodes) - seen)}")
    exits = {"END"}
    for _ in nodes:
        exits.update(k for k, v in edges.items() if v & exits)
    if set(nodes) - exits:
        raise ValueError("node has no path to END")
    return spec


def load_spec(folder, registry=None):
    p = Path(folder)
    raw = load_yaml(read(p / "skill.graph.yaml"))
    if isinstance(raw, dict) and raw.get("version") in (2, 3):
        if registry is not None:
            raise ValueError("automatic plans have a closed registry")
        from .planner import load_auto

        return load_auto(read(p / "SKILL.md"), raw)
    spec = validate(raw, OPS if registry is None else registry)
    if spec["source_sha256"] != source_hash(read(p / "SKILL.md")):
        raise ValueError("SKILL.md changed: review the graph and refresh source_sha256")
    return spec


class Input(TypedDict):
    input: dict


class State(Input, total=False):
    facts: dict
    visits: dict
    steps: int
    trace: list
    target: str
    status: str


def compile_skill(folder, registry=None, *, model=None, operation=None):
    spec = load_spec(folder, registry)
    if operation is not None and spec["version"] != 3:
        raise ValueError("explicit operation requires a v3 plan")
    if spec["version"] in (2, 3):
        from .runtime import assemble

        md = read(Path(folder) / "SKILL.md")
        if source_hash(md) != spec["source_sha256"]:
            raise ValueError("source changed during compile")
        return assemble(md, spec, model, operation=operation)
    registry = dict(OPS if registry is None else registry)
    builder = StateGraph(State, input_schema=Input)

    def step(name, n):
        def execute(state):
            facts = state.get("facts", {})
            visits = dict(state.get("visits", {}))
            steps = state.get("steps", 0)
            history = state.get("trace", [])
            if steps >= spec["max_steps"]:
                return dict(status="limit", target="END", trace=history, facts=facts)
            if visits.get(name, 0) >= n.get("max_visits", 65):
                return dict(target=n["on_exhausted"], steps=steps + 1, status="ok")
            visits[name] = visits.get(name, 0) + 1
            event, delta = registry[n["op"]].run(state["input"], facts)
            if event not in n["routes"]:
                raise ValueError(f"{name}: unexpected event {event}")
            record = dict(
                op=n["op"],
                event=event,
                facts={k: v for k, v in delta.items() if k != "result"},
            )
            return dict(
                target=n["routes"][event],
                facts={**facts, **delta},
                trace=history + [record],
                status="ok",
                steps=steps + 1,
                visits=visits,
            )

        return execute

    for name, n in spec["nodes"].items():
        builder.add_node("node_" + name, step(name, n))
        targets = set(n["routes"].values()) | {"END"}
        if "on_exhausted" in n:
            targets.add(n["on_exhausted"])
        builder.add_conditional_edges(
            "node_" + name,
            lambda s: s["target"],
            {t: END if t == "END" else "node_" + t for t in sorted(targets)},
        )
    builder.add_edge(START, "node_" + spec["entry"])
    return builder.compile().with_config(recursion_limit=spec["max_steps"] + 4)
