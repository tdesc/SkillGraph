"""Source-bound, deterministic lowering of Markdown to a closed decision graph."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import v3
from .compiler import LIMIT, read, source_hash, validate
from .operators import Operator


@dataclass(frozen=True)
class Capability:
    # Each expression describes a necessary concept in the instructions.
    concepts: tuple[str, ...]
    pipeline: tuple[str, ...]
    requires: tuple[str, ...]


CAPABILITIES = {
    "definitions": Capability(
        (
            r"\bast\b|abstract syntax tree",
            r"function|functiondef",
            r"\bname|\bdefinition",
        ),
        ("scan",),
        ("source", "name"),
    ),
    "delivery": Capability(
        (
            r"hypothes|competing mechanisms",
            r"adapter|transport",
            r"consum",
            r"probe|falsif",
        ),
        ("probe",),
        ("requested",),
    ),
    "differential": Capability(
        (r"differential|paired comparison", r"provider|tool arg", r"compar|contrast"),
        ("observe",),
        ("a", "b"),
    ),
}
# A provider can be inserted only if its prerequisites are themselves satisfiable.
REQUIRES = {
    "scan": "parse",
    "probe": "trace",
    "trace": "hypothesize",
    "observe": "compare",
    "compare": "control",
}
EVENTS = {
    "authorize": ("next",),
    "reason": ("next",),
    "transform": ("next",),
    "branch": ("next",),
    "verify": ("next",),
    "resolve": ("complete", "pending"),
    "classify": ("check", "unavailable"),
    "check": ("valid", "invalid"),
    "retry": ("again", "stop"),
    "stop": ("done",),
    "return": ("done",),
}
NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def number(s):
    return int(s) if s.isdigit() else NUMBERS[s]


def split(md):
    """Preserve each nonblank body line, including examples and inert code."""
    lines = md.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        try:
            start = lines.index("---", 1) + 1
        except ValueError:
            raise ValueError("unclosed front matter") from None
    sections = []
    title = ""
    block = []
    fence = None
    prose = []

    def flush():
        if block:
            section = " ".join(lines[i - 1] for i in block)
            mode = "reason"
            if re.search(
                r"rewrite|transform|revis(e|ion)|draft|writing", section, re.I
            ):
                mode = "transform"
            if re.search(r"\b(if|when|otherwise|choose|unless)\b", section, re.I):
                mode = "branch"
            if re.search(
                r"\b(verify|verification|gate|safeguards?|must|never|do not|forbid|stop)\b",
                section,
                re.I,
            ):
                mode = "verify"
            sections.append(
                dict(title=title[:110], first=block[0], last=block[-1], mode=mode)
            )
            block.clear()

    for i, line in enumerate(lines[start:], start + 1):
        if not line.strip():
            continue
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = None
            block.append(i)
            continue
        if not fence:
            heading = re.match(r"^#{1,6}\s+(.+)", line)
            if heading:
                flush()
                title = heading[1]
                block.append(i)
                continue
            prose.append((i, line))
        block.append(i)
    flush()
    if fence:
        raise ValueError("unclosed code fence")
    if not prose:
        raise ValueError("no instruction prose")
    if len(sections) > 40:
        raise ValueError("more than 40 sections, split this procedure")
    return sections, prose


def extract(md, *, version=2):
    sections, prose = split(md)
    body = "\n".join(line for i, line in prose)
    rules = []
    external = []
    advisory = []
    bindings = []
    for i, line in prose:
        if re.search(
            r"\b(must|never|require[ds]?|should|only|avoid|do not|stop|unless)\b",
            line,
            re.I,
        ):
            rules.append(i)
        if re.search(
            r"\b(push|deploy|send|network|install|write|publish|restart|execute|shell)\b|https?://",
            line,
            re.I,
        ):
            external.append(i)
    if version == 3:
        for i, line in prose:
            if marker := re.fullmatch(r"Local check: (core/[a-z0-9-]+)", line.strip()):
                from .engineering import CHECKS

                name = marker[1]
                if name[5:] not in CHECKS or bindings:
                    raise ValueError("expected one known Engineering Core check")
                schema, _ = CHECKS[name[5:]]
                bindings.append(
                    dict(
                        kind=name,
                        lines=[i],
                        inputs=[
                            k
                            for k, field in schema.model_fields.items()
                            if field.is_required()
                        ],
                        ops=["engineering"],
                    )
                )
    for name, c in CAPABILITIES.items():
        witnesses = [
            next((i for i, line in prose if re.search(expr, line, re.I)), None)
            for expr in c.concepts
        ]
        if all(witnesses):
            bindings.append(
                dict(
                    kind=name,
                    lines=sorted(set(witnesses)),
                    inputs=list(c.requires),
                    ops=list(c.pipeline),
                )
            )
    times = re.search(
        r"(?:elapsed|duration|wall time)[^.\n]{0,60}?from\s+`?(\w+)`?\s+to\s+`?(\w+)",
        body,
        re.I,
    )
    if times and times[1] != times[2]:
        bindings.append(
            dict(
                kind="elapsed",
                lines=[next(i for i, s in prose if times[0] in s)],
                inputs=[times[1]],
                ops=["elapsed"],
                end=times[2],
            )
        )
    limits = {}
    num = r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
    for i, s in prose:
        for unit, pat in [
            ("minutes", num + r" minutes? (?:as (?:the )?(?:default )?budget|maximum)"),
            ("attempts", num + r" validation attempts?"),
            ("revisions", r"(?:at most|up to) " + num + r" revisions?"),
        ]:
            m = re.search(r"\b" + pat, s.lower())
            if m:
                if unit in limits and limits[unit]["value"] != number(m[1]):
                    raise ValueError(f"conflicting {unit} limits at line {i}")
                limits[unit] = dict(line=i, value=number(m[1]))
    anchored = {i for binding in bindings for i in binding["lines"]} | {
        v["line"] for v in limits.values()
    }
    for part in sections:
        if not any(part["first"] <= k <= part["last"] for k in anchored):
            advisory.append(part["first"])
    ir = dict(
        sections=sections,
        bindings=bindings,
        rules=rules,
        limits=limits,
        external_mentions=external,
        model_only_sections=advisory,
    )
    if version == 3:
        ir["policy"] = v3.policy(ir, prose)
    return ir


def repair(ir):
    """Complete data dependencies in at most four rounds. No model-written code."""
    changes = []
    for turn in range(4):
        again = False
        for binding in ir["bindings"]:
            ops = binding["ops"]
            for pos, op in enumerate(ops):
                missing = REQUIRES.get(op)
                if missing and missing not in ops[:pos]:
                    ops.insert(pos, missing)
                    changes.append(dict(round=turn + 1, before=op, inserted=missing))
                    again = True
                    break
        if not again:
            return changes
    raise ValueError("cannot close operator dependencies")


def lower(ir, *, version=2):
    # All edge targets and event names come from this compiler, never a document.
    stages = [("section_" + str(i), s["mode"]) for i, s in enumerate(ir["sections"])]
    if version == 3:
        stages.insert(0, ("authorize", "authorize"))
    for i, b in enumerate(ir["bindings"]):
        stages.extend((f"tool_{i}_{op}", op) for op in b["ops"])
    if ir["limits"]:
        stages.append(("budget", "budget"))
    nodes = {}
    for i, (name, op) in enumerate(stages):
        target = stages[i + 1][0] if i + 1 < len(stages) else "resolve"
        routes = {"next": target}
        if name.startswith("tool_"):
            routes["settled"] = "budget" if ir["limits"] else "resolve"
        nodes[name] = dict(op=op, routes=routes)
    nodes.update(
        {
            "resolve": dict(
                op="resolve", routes={"complete": "return", "pending": "classify"}
            ),
            "classify": dict(
                op="classify", routes={"check": "check", "unavailable": "stop"}
            ),
            "check": dict(op="check", routes={"valid": "return", "invalid": "retry"}),
            "retry": dict(op="retry", routes={"again": "classify", "stop": "stop"}),
            "return": dict(op="return", routes={"done": "END"}),
            "stop": dict(op="stop", routes={"done": "END"}),
        }
    )
    return dict(
        version=version, entry=stages[0][0], max_steps=len(stages) + 9, nodes=nodes
    )


def plan(md, *, version=2):
    if type(version) is not int or version not in (2, 3):
        raise ValueError("unsupported automatic plan version")
    ir = extract(md, version=version)
    changes = repair(ir)
    spec = lower(ir, version=version)
    spec.update(source_sha256=source_hash(md), ir=ir, repairs=changes)
    check(spec)
    return spec


def check(spec):
    """Also run the v1 strict graph validator against the lowered machine."""
    registry = {op: Operator(events, None) for op, events in EVENTS.items()}
    registry["budget"] = Operator(("next",), None)
    for op in {*REQUIRES, *REQUIRES.values(), "elapsed", "engineering"}:
        registry[op] = Operator(("next", "settled"), None)
    view = {k: v for k, v in spec.items() if k not in ("ir", "repairs")}
    view["version"] = 1
    validate(view, registry)


def load_auto(md, spec):
    canonical = plan(md, version=spec["version"])
    if json.dumps(spec, sort_keys=True) != json.dumps(canonical, sort_keys=True):
        raise ValueError(
            "automatic plan differs from source or compiler; regenerate in a fresh directory"
        )
    return canonical


def build(folder, *, version=2):
    """Write an immutable derived artifact only after successful compilation."""
    p = Path(folder)
    md = read(p / "SKILL.md")
    spec = plan(md, version=version)
    raw = yaml.safe_dump(spec, allow_unicode=True, sort_keys=False)
    if len(raw.encode()) > LIMIT:
        raise ValueError("plan exceeds 64 KiB")
    from .compiler import load_yaml
    from .runtime import assemble

    assemble(md, load_auto(md, load_yaml(raw)))
    out = p / "skill.graph.yaml"
    if out.exists():
        existing = load_yaml(read(out))
        if not isinstance(existing, dict) or existing.get("version") != version:
            raise ValueError("plan version differs; build in a fresh directory")
        load_auto(md, existing)
    else:
        with out.open("x", encoding="utf-8", newline="\n") as f:
            f.write(raw)
    return spec
