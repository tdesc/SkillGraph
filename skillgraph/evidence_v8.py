"""Constrained extraction from host-attested log lines or duration review notes."""

from hashlib import sha256
import json
import re
from typing import Annotated
from pydantic import Field
from . import v4, v5


class Source(v4.Strict):
    origin: v4.ID
    episode: v4.ID
    skill: v4.ID
    text: Annotated[str, Field(min_length=1, max_length=65536)]
    sha256: v5.Digest


def seal(origin, episode, skill, text):
    """For a trusted ingestion adapter, after authenticating the source."""
    return Source(
        origin=origin,
        episode=episode,
        skill=skill,
        text=text,
        sha256=sha256(text.encode()).hexdigest(),
    ).model_dump()


def _unique(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError("duplicate key")
        result[k] = v
    return result


def _duration(fields, quotes):
    request = re.fullmatch(
        r"([a-z][a-z0-9_-]*) ([a-z][a-z0-9_-]*) for ([1-9][0-9]{0,5}) min",
        fields.pop("request"),
    )
    grant = re.fullmatch(
        r"([a-z][a-z0-9_-]*) ([a-z][a-z0-9_-]*) up to ([1-9][0-9]{0,5}) min",
        fields.pop("limit"),
    )
    if not request or not grant or {"action", "allowed"} & fields.keys():
        raise ValueError("ambiguous request")
    token = request[0]
    ok = request.group(1, 2) == grant.group(1, 2) and int(request[3]) <= int(grant[3])
    fields.update(action=token, allowed=[token] if ok else [])
    quotes["action"] = quotes.pop("request")
    quotes["allowed"] = quotes["action"] + quotes.pop("limit")


def extract(raw, episode, skill):
    """Return exact character spans for each field. Never search arbitrary prose for approval."""
    s = Source.model_validate(raw)
    if (
        s.episode != episode
        or s.skill != skill
        or skill not in v4.CHECKS
        or sha256(s.text.encode()).hexdigest() != s.sha256
    ):
        raise ValueError("source binding mismatch")
    values = {}
    quotes = {}
    pos = 0
    for line in s.text.splitlines(keepends=True):
        text = line.rstrip("\r\n")
        match = re.fullmatch(r"([a-z][a-z0-9_]*): (.+)", text)
        if not match or match[1] in values:
            raise ValueError("unparsed or duplicate field")
        key, value = match.groups()
        values[key] = (
            value
            if key in ("request", "limit")
            else json.loads(value, object_pairs_hook=_unique)
        )
        quotes[key] = [dict(start=pos, end=pos + len(text), quote=text)]
        pos += len(line)
    if {"request", "limit"} & values.keys() and skill == "nla-operator-critic":
        _duration(values, quotes)
    json.dumps(values, allow_nan=False)
    v4.CHECKS[skill][0].model_validate(values)
    return dict(
        origin=s.origin,
        sha256=s.sha256,
        episode=episode,
        skill=skill,
        record=values,
        quotes=quotes,
    )


def check_pair(episode, skill, label, first, second):
    a = extract(first, episode, skill)
    b = extract(second, episode, skill)
    if a["origin"] == b["origin"] or a["sha256"] == b["sha256"]:
        return dict(status="inconclusive", reason="duplicate_source")
    records = dict(primary=a["record"], witness=b["record"])
    steps = [dict(id=k, skill=skill, record=k, claim="finding") for k in records]
    checked = v4.compose(dict(version=4, unanswered=False, steps=steps), records)
    if checked["conflicts"]:
        return dict(
            status="conflict", reason="contradiction", conflicts=checked["conflicts"]
        )
    if checked["status"] != "ok" or any(
        row["result"] != label for row in checked["results"].values()
    ):
        return dict(status="inconclusive", reason="unconfirmed")
    return dict(status="confirmed", sources=[a, b])


def extend(contract, records, skill, label, pair):
    """Build the exact v5 request the host must authorize independently."""
    base = v5.Contract.model_validate(contract)
    v5.binding(base.model_dump(), records)
    if {"primary", "witness"} & (set(records) | {c.id for c in base.checks}) or any(
        c.claim == "finding" for c in base.checks
    ):
        raise ValueError("reserved confirmation names")
    if pair.get("status") != "confirmed" or len(pair["sources"]) != 2:
        raise ValueError("no independent confirmation")
    data = dict(records)
    for name, evidence in zip(("primary", "witness"), pair["sources"], strict=True):
        if evidence["episode"] != base.run_id or evidence["skill"] != skill:
            raise ValueError("unrelated witness")
        base.required.append("source/" + evidence["origin"] + "/" + evidence["sha256"])
        data[name] = evidence["record"]
        base.checks.append(
            v5.Check(id=name, record=name, skill=skill, accept=[label], claim="finding")
        )
    spec = base.model_dump()
    v5.binding(spec, data)
    return spec, data
