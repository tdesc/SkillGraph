---
name: playwright
description: "Check a UI flow in a real browser with an available Playwright host. Use for interaction and rendering evidence."
---

# Verify a browser interaction

1. Identify the target page, account, viewport and observable success condition. Use an existing Playwright interface or a project test runner. If neither exists, report that prerequisite and keep any static review separate.
2. Inspect the current page and frame. Prefer a locator by role and accessible name. Require one visible, enabled target. If names repeat, scope the locator to a dialog, row or landmark.
3. For an authorized interaction, wait for a specific URL, state or visible element. After navigation, modal changes or rerendering, inspect the new page state before reusing a target.
4. Capture the before and after state, browser errors and minimal reproduction. Redact personal content and secrets. Stop before a real submission, purchase or deletion unless specifically authorized.

## Check recorded observations

Local check: core/playwright

Supply snapshot and live revision counters from one browser session and the candidate names in the intended scope. A located target still needs an actionability check. This offline check never launches a browser.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/playwright`. Never invent a missing observation.

```sh
skillgraph run core/playwright --input '{"snapshot_revision":2,"page_revision":3,"target":"Save","matches":["Save"],"visible":true}'
```

Expect `refresh_snapshot` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
