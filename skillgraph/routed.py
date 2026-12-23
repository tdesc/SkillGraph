"""One bounded v10 decision at the v8 diagnostic revision boundary."""

from . import v10


class Revision:
    """Create one per episode. v8 retains all confirmation and action checks."""

    def __init__(
        self, episode, scope, invoke, *, mode="adaptive", memory=None, limits=None
    ):
        self.episode = episode
        self.scope = scope
        self.invoke = invoke
        self.mode = mode
        self.memory = memory
        self.limits = limits
        self.result = None

    def __call__(self, packet):
        choices = packet["remaining"]
        if len(choices) == 1:
            return choices[0]
        if not choices or self.result is not None:
            return None
        item = dict(id=self.episode, scope=self.scope, choices=choices, evidence=packet)
        self.result = v10.route(
            [item], self.invoke, mode=self.mode, memory=self.memory, limits=self.limits
        )
        return self.result["results"][self.episode].get("choice")
