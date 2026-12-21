"""Check whether an agent's report agrees with its own local observation."""


def feedback(answer, observation):
    """No reference answer, routing oracle or model. Agreement is not correctness."""
    if not isinstance(answer, str) or not answer.strip():
        return "Missing or malformed answer. Return a valid label."
    if observation is None:
        return None
    if observation.get("status") != "ok":
        return "The selected graph did not finish. Do not claim a verified result."
    result = observation.get("facts", {}).get("result")
    if not isinstance(result, str) or not result:
        return "Missing graph result. Do not claim a verified result."
    if answer.strip().lower() != result.strip().lower():
        return "Your answer differs from facts.result. Recheck whether the graph addresses this question."
    return None
