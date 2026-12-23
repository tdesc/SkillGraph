# SkillGraph Acceptance for Codex

Install from a trusted checkout in the Python environment that runs SkillGraph.
Pass the absolute path of a stable Python launcher. This creates a private
package snapshot, a local executable and one UserPromptSubmit command in
~/.codex/hooks.json. Back up the configuration first. The installer stores
the previous file beside the snapshot when one exists. On first install it creates the hooks file. It refuses to overwrite an installation.

```sh
python -m benchmarks.acceptance.install /absolute/path/to/python
```

Review only **SkillGraph Core acceptance** in Codex /hooks. Open a new
session after approval. No hook trust is set by the installer. To disable,
turn off this entry in /hooks. Remove just this entry before removing
~/.local/bin/skillgraph-accept and the printed release directory.

An explicit dollar-prefixed Core name in user text enters a local LangGraph.
Repeated names within a prompt are deduplicated. Quoted examples can also
trigger the hook. It does not intercept implicit model choices, later tool
calls, or other clients. With no structured evidence the graph returns
needs_input and field names. The agent should collect evidence and invoke
skillgraph-accept NAME with a JSON object on stdin. The original source
skill still governs semantic and authority checks.

For direct evaluation, put a single JSON map on a new line in the prompt.

```text
$nla-operator-critic
SG_INPUT={"nla-operator-critic":{"revision":"r1","review":"r1","expected":"a","received":"b","delivered":true}}
```

The example yields hold. The acceptance path checks a matching review
revision, positive delivery and matching receiver identity. Supply full
immutable identifiers from trusted observations in production. A ready
verdict means the supplied fields agree. It cannot authenticate the
source, prove independent witnesses, authorize work, enforce a release
gate or prevent an agent from making an unsupported claim. Never use
user text as the sole evidence of a real action.

The hook is local and sees the prompt. Its events.jsonl retains only
time, skill, hook flag, status and optional verdict. It sends compact
results back into model context. No model or network call is made by
the hook. Check events.jsonl before claiming a check ran. Oversize
input, timeout or disabled hooks can prevent execution. See the
[paired trial](benchmarks/acceptance/README.md).
