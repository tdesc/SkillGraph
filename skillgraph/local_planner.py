"""Small deterministic baseline. No training data, model, network or installation ID."""

from math import log
import re


def terms(text):
    return {word[:5] for word in re.findall("[a-z]{4,}", text.lower())}


def propose(packet):
    query = terms(packet["question"])
    docs = {
        name: terms(" ".join([name, info["description"], *info["fields"]]))
        for name, info in packet["menu"].items()
    }
    weights = {
        w: log((1 + len(docs)) / (1 + sum(w in d for d in docs.values())))
        for w in query
    }
    scores = {
        name: sum(weights[w] for w in sorted(query & d)) for name, d in docs.items()
    }
    return dict(order=sorted(scores, key=lambda n: (-scores[n], n)), confident=False)
