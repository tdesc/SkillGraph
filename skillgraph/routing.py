"""Conservative, local intent selection for host-enabled v3 graphs."""

import re

from .v3 import elapsed_minutes, validate_item

# Intents refer to the public operator contracts. No skill names, answers,
# examples or input values participate in intent detection.
_LABELS = {
    "definitions": {"found", "clear", "invalid"},
    "delivery": {"adapter", "consumer", "preserved", "insufficient"},
    "differential": {"changed", "unwired", "inconclusive"},
}
_UNSUPPORTED = re.compile(
    r"\b(?:not|no|never|avoid|skip|instead|except|ignore|without|only|example|"
    r"explain|describe|translate|summarize|quote|return|print|output|report|"
    r"show|display|email|sort|send|write|ticket|count|list|hours?|seconds?|days|overnight|average|total|median|"
    r"не|нет|только|кроме|пропусти|вместо|пример|объясни|переведи|верни|"
    r"покажи|пришли|запиши|билет|выведи|список|час\w*|секунд\w*|средн\w*)\b|[;:/'\"«»“”\x60]"
)
# Accept extra sentences only when the selected operator guarantees them.
_QUALIFIERS = {
    "definitions": re.compile(
        r"use invalid (?:if|when) (?:the )?source has a syntax error"
    ),
    "delivery": re.compile(r"use insufficient (?:if|when) delivered is missing"),
    "differential": re.compile(
        r"use inconclusive (?:if|when) contexts differ|"
        r"(?:distinct|different) settings require different (?:provider|tool) arguments"
    ),
    "elapsed": re.compile(
        r"use unavailable (?:if|when) (?:the )?end time is missing|"
        r"(?:all )?(?:times|timestamps) (?:are )?(?:utc )?(?:on )?(?:the )?same day"
    ),
}
_ACTION = re.compile(
    r"\b(?:calculate|compute|measure|find|check|compare|locate|classify|label|"
    r"detect|identify|determine|scan|проверь|вычисли|сравни|найди|определи|посчитай)\b"
)


def _intent(clause):
    """Recognize a direct computation request, independently of available bindings."""
    if not (
        _ACTION.match(clause)
        or re.match(r"(?:how many|which|where|сколько|где)\b", clause)
    ):
        return set()
    if _UNSUPPORTED.search(clause) or len(_ACTION.findall(clause)) > 1:
        return set()
    if re.search(r"\b(?:then|also|or|затем|или|также)\b", clause):
        return set()
    found = set()

    def has(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", clause)

    if (
        has(r"calculate|compute|measure|how many|сколько|посчитай|вычисли|определи")
        and has(r"minutes?|минут\w*")
        and has(r"elapsed|duration|wall time|between|from|прош\w*|между|от")
    ):
        found.add("elapsed")
    if (
        has(r"find|check|scan|detect|locate|найди|проверь|определи")
        and has(r"function|функци\w*")
        and has(r"definitions?|defined|ast|определ\w*")
        and not has(
            r"methods?|classes|calls?|references?|top.level|async|lines?|names|locations?|вызов\w*|строк\w*"
        )
    ):
        found.add("definitions")
    if (
        has(r"which|where|identify|locate|classify|find|detect|где|найди|определи")
        and has(
            r"requested (?:value|setting|parameter)|запрошенн\w+ (?:значен\w*|параметр\w*)"
        )
        and has(
            r"boundary|break|lost|loss|mismatch|diverg\w*|границ\w*|потер\w*|расхожд\w*"
        )
    ):
        found.add("delivery")
    if (
        has(r"compare|classify|label|detect|check|сравни|проверь|определи")
        and has(r"arguments?|args|аргумент\w*")
        and has(r"paired|pair|differential|settings|пар\w*|настро\w*")
        and has(r"effects?|unwired|wiring|влияни\w*|эффект\w*")
    ):
        found.add("differential")
    return found


def _supports_choices(kind, choices):
    if choices is None:
        return True
    labels = set(choices) - {"stop"}
    if kind == "elapsed":
        return any(v.isascii() and v.isdigit() for v in labels) and all(
            re.fullmatch(r"[0-9]+|unavailable", v) for v in labels
        )
    return bool(labels) and labels <= _LABELS[kind]


def _clock_matches(clause, binding):
    start, end = binding["inputs"][0].casefold(), binding["end"].casefold()
    # If the user names the interval, it must agree with the source in order.
    # Strip only known time vocabulary. Other modifiers (e.g. another
    # interval, a percentage, rounding or a target identifier) are ambiguous.
    pair = re.search(
        r"\b(?:from|between|от|между) (\w+) (?:to|and|до|и) (\w+)\b", clause
    )
    if pair:
        if pair.groups() != (start, end):
            return False
    else:
        pair = re.search(r"\b(\w+)-to-(\w+)\b", clause)
        if pair and not all(
            token in field.split("_")
            for token, field in zip(pair.groups(), (start, end))
        ):
            return False
    if pair:
        clause = clause[: pair.start()] + clause[pair.end() :]
    return not re.sub(
        r"\b(?:calculate|compute|measure|how many|elapsed|duration|wall time|"
        r"time|in|the|minutes?|сколько|посчитай|вычисли|определи|прошло|"
        r"в|минут|минутах|время|длительность)\b",
        "",
        clause,
    ).strip()


_PROHIBITION = re.compile(
    r"\b(?:never|do not|must not|avoid|не)\s+(?:use |run )?"
    r"(?:calculate|compute|measure|check|scan|probe|compare|trace|find|parse|"
    r"ast|differential|elapsed|вычисля\w*|проверя\w*|сравнива\w*)\b",
    re.I,
)


def select(bindings, task, items, choices, lines):
    """Return one operation or a stable abstention reason for the whole batch."""
    if not isinstance(task, str) or not task.strip() or len(task) > 512:
        return None, "missing_or_unsupported_task"
    clauses = [
        " ".join(c.casefold().split()) for c in re.split(r"[.?!\n]+", task) if c.strip()
    ]
    requests = [(c, kinds) for c in clauses if (kinds := _intent(c))]
    if len(requests) != 1:
        return None, "ambiguous_task" if len(clauses) > 1 else "unsupported_intent"
    clause, intents = requests[0]
    if len(intents) != 1:
        return None, "unsupported_intent"
    matches = [b for b in bindings if b["kind"] in intents]
    if len(matches) != 1:
        return None, "no_unique_binding"
    binding = matches[0]
    kind = binding["kind"]
    # The definition grammar below explicitly allows "check if ...".
    if kind != "definitions" and re.search(r"\b(?:use|if|when|если|когда)\b", clause):
        return None, "unsupported_qualifier"
    for extra in clauses:
        if extra == clause:
            continue
        if not _QUALIFIERS[kind].fullmatch(extra):
            return None, "unsupported_qualifier"
        if (
            extra.startswith("use ")
            and choices is not None
            and extra.split()[1] not in choices
        ):
            return None, "incompatible_choices"
    if any(_PROHIBITION.search(lines[i]) for i in binding["lines"]):
        return None, "source_restriction"
    if not _supports_choices(kind, choices):
        return None, "incompatible_choices"
    if kind == "definitions":
        # The identifier is a data field. Reject a competing name in prose.
        if not re.fullmatch(
            r"(?:check|find|detect|scan|locate) (?:if |whether )?(?:the |a )?(?:named )?"
            r"(?:python )?function (?:definition|is defined)(?: by name| in (?:the )?source)?|"
            r"(?:найди|проверь|определи) (?:определение функции|определена ли функция)(?: по имени)?",
            clause,
        ):
            return None, "unsupported_target"
    if kind == "elapsed" and not _clock_matches(clause, binding):
        return None, "interval_mismatch"
    try:
        for item in items:
            validate_item(binding, item)
            if kind == "elapsed":
                elapsed_minutes(item, binding)
    except (ValueError, TypeError):
        return None, "invalid_inputs"
    return kind, "matched"
