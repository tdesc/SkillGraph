"""The same evidence limits apply to direct checks, routing, and composition."""

from copy import deepcopy
from unittest.mock import Mock

import pytest
from jsonschema import Draft202012Validator

from skillgraph import adaptive, core, v4

WIRING = "silent-unwired"
HYP = "hypothesis-driven-closed-loop"
EXAMPLE = core.describe("core/" + WIRING)["example"]
PRIOR = {
    "core": {
        "m": {
            "arms": {"T": {"items": 1, "correct": 1}, "V": {"items": 1, "correct": 0}}
        }
    }
}


def plan(*steps):
    return dict(version=4, steps=list(steps), unanswered=False)


def step(i="s", skill=WIRING, **kw):
    return dict(id=i, record=i, skill=skill, **kw)


@pytest.mark.parametrize(
    "contrast,argument,effect,label,reason",
    [
        (True, "default", None, "unwired", None),
        (True, None, "changed", "inconclusive", "unobserved_argument"),
        (True, "different", None, "inconclusive", "unobserved_effect"),
        (False, "default", "slow", "unsupported", "no_expected_contrast"),
        (None, "default", "slow", "inconclusive", "unknown_contrast"),
        (True, "different", "changed", "effect_observed", None),
    ],
)
def test_contract_and_route(contrast, argument, effect, label, reason):
    pair = deepcopy(EXAMPLE)
    pair.update(expected_change=contrast)
    pair["b"].update(argument=argument, effect=effect)
    schema = core.describe("core/" + WIRING)["schema"]
    Draft202012Validator(schema).validate(pair)
    req = dict(question="Did the setting reach the call?", records={"s": pair})
    packet = v4.propose(req)
    assert packet["menu"][WIRING]["optional"] == ["expected_change"]
    assert packet["candidates"]["s"] == [WIRING]
    result = v4.compose(plan(step()), req["records"])["results"]["s"]
    assert result["result"] == label
    assert result["evidence"][0].get("reason") == reason
    if reason:
        out = adaptive.adaptive(
            req, lambda _: plan(step()), execute=True, calibration=PRIOR, model="m"
        )
        assert out["prior"] is None
        assert out["results"]["s"] == result


@pytest.mark.parametrize("bad", [0, "false", [], {}])
def test_optional_does_not_weaken_validation(bad):
    pair = dict(EXAMPLE, expected_change=bad)
    assert v4.candidates({"s": pair}) == {"s": []}
    with pytest.raises(ValueError, match="ineligible"):
        adaptive.adaptive(
            dict(question="Check", records={"s": pair}), lambda _: plan(step())
        )
    assert v4.compose(plan(step()), {"s": pair})["status"] == "failed"


def test_unobserved_is_not_equality_and_controls_come_first():
    pair = deepcopy(EXAMPLE)
    for run in pair.values():
        run["argument"] = None

    def check():
        return v4.compose(plan(step()), {"s": pair})["results"]["s"]["result"]

    assert check() == "inconclusive"
    pair["b"]["context"] = "other"
    assert check() == "incomparable"


def test_abstention_blocks_descendants_and_keeps_other_claims():
    steps = [
        step("s", HYP, claim="link"),
        step("t", when={"s": "unsupported"}),
        step("u", after=["t"]),
    ]
    records = dict(
        s={"predictions": {}, "observation": None}, t=EXAMPLE, u=EXAMPLE, ok=EXAMPLE
    )
    out = v4.compose(plan(*steps), records)
    assert out["status"] == "unsupported" and out["unanswered"]
    assert [r["status"] for r in out["results"].values()] == [
        "unsupported",
        "blocked",
        "blocked",
    ]
    out = v4.compose(plan(*steps, step("ok", claim="link")), records)
    assert out["status"] == "partial" and out["unanswered"]
    assert not out["conflicts"] and out["results"]["ok"]["result"] == "unwired"


def test_missing_proof_cannot_be_rescued_by_prior_or_failed_generation():
    req = dict(question="Explain", records={"s": dict(EXAMPLE, expected_change=False)})
    fail = Mock(side_effect=TimeoutError)
    out = adaptive.adaptive(
        req,
        lambda _: dict(plan(step()), explain=True),
        execute=True,
        generate=fail,
        model="m",
        calibration=PRIOR,
    )
    fail.assert_called_once()
    assert out["status"] == "unsupported" and out["unanswered"]
    assert out["text_error"] == "generation_failed"
    assert out["results"]["s"]["result"] == "unsupported"
