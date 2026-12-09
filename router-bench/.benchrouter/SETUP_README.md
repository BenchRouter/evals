# BenchRouter Setup

Version: 0.0.10
Repo: BenchRouter's agentic benchmark repository
Base branch: main

init registered the route, and it serves the incumbent now. Prepare one PR: the route declaration, its eval, and the GitHub Action. The setup request authorizes this work when the intended route and incumbent are clear. The owner decides whether the call-site switch goes in this PR or later; ask if unsaid. Results never block merge. The runtime key is needed for the call-site switch and the optional capture sidecar.

The confirmed incumbent is the route's starting model, not an evaluated best. Setup registers a route that serves it. BenchRouter records the original model for savings server-side at setup; do not add an original_model field to benchrouter.yml.
When a direct-provider target is shown below, preserve that exact provider and provider-native model reference. Do not replace it with a similar catalog model.

Prepare the smallest BenchRouter patch in the PR. Customer deployment and production traffic remain owner-controlled.

A route is one consume contract, not one HTTP client (ROUTE-007). If several tasks share one call site but have distinct output contracts or their own evals, or the owner wants a best model per task, register one route per task rather than folding their cases into one route. Partition an existing route only after the owner approves the split; do not hand-edit benchrouter.yml to invent routes.

## Routes
- Route: benchrouter-task-complexity-benchmark/json-field-extract
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/single-tool-call
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/multi-hop-qa
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/plan-then-answer
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/tiny-code-fix
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/table-reconcile
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/multi-tool-sequence
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/clarification-or-safe-default
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/needle-in-notes
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/single-file-repo-edit
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/ignore-injection
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/constrained-agent-mission
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/conflicting-schema-fill
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/multi-file-repo-patch
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/tool-error-recovery
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/long-needle-derive
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/table-prose-units
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/policy-gated-tools
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/adversarial-hierarchy
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay
- Route: benchrouter-task-complexity-benchmark/mission-v2-multi-sku
  Base URL env: OPENROUTER_BASE_URL
  Wire protocol: OpenAI Chat Completions
  Eval mode: isolated replay

## 1. Prepare The Evaluation PR

- Declare the selected route and point code_refs at the existing call site. A planned base_url_env does not need to appear in production code yet.
- Install the eval cases/scorer or wire the existing repository evaluator, plus the generated workflow. Do not create a new application evaluator as part of setup.
- Compare against the exact incumbent or an explicitly approved, evidence-backed replacement baseline. Do not present candidate scores as improvements when the baseline has not been measured.

## 2. Prepare Isolated Replay Evidence

Routes: benchrouter-task-complexity-benchmark/json-field-extract, benchrouter-task-complexity-benchmark/single-tool-call, benchrouter-task-complexity-benchmark/multi-hop-qa, benchrouter-task-complexity-benchmark/plan-then-answer, benchrouter-task-complexity-benchmark/tiny-code-fix, benchrouter-task-complexity-benchmark/table-reconcile, benchrouter-task-complexity-benchmark/multi-tool-sequence, benchrouter-task-complexity-benchmark/clarification-or-safe-default, benchrouter-task-complexity-benchmark/needle-in-notes, benchrouter-task-complexity-benchmark/single-file-repo-edit, benchrouter-task-complexity-benchmark/ignore-injection, benchrouter-task-complexity-benchmark/constrained-agent-mission, benchrouter-task-complexity-benchmark/conflicting-schema-fill, benchrouter-task-complexity-benchmark/multi-file-repo-patch, benchrouter-task-complexity-benchmark/tool-error-recovery, benchrouter-task-complexity-benchmark/long-needle-derive, benchrouter-task-complexity-benchmark/table-prose-units, benchrouter-task-complexity-benchmark/policy-gated-tools, benchrouter-task-complexity-benchmark/adversarial-hierarchy, benchrouter-task-complexity-benchmark/mission-v2-multi-sku

- Choose the source: test-derived, captured, or authored.
- test-derived: lift existing input scenarios and consumed-output assertions into declared cases and scorer metadata. Do not copy the whole test harness.
- captured: use existing captures or the application's existing local capture tools against its original provider. The exact request and incumbent response are calibration evidence, not truth. The shipped BenchRouter sidecar uses the runtime key and is optional for the first PR.
- authored: cite defensible product intent from code, schema, fixtures, docs, or user-stated intent.
- captured vs authored overlap: use authored intent as the oracle, and use capture for wire fidelity plus best-model calibration.
- If the intended decision is not defensible, mark the route neither-defensible and do not claim a cert.
- Customer app code and tests run locally only. CI replays cases; it never runs this repo's test suite.
- Build a coverage matrix first: request branches, prompt templates, response or tool schemas, input types, empty and error states, and routed variants.
- Cases live in .benchrouter/cases.<route>.json. The sibling README is only a shape guide; keep cases JSON data-only.
- The standalone deterministic scorer lives in .benchrouter/scorer.<route>.js.
- The scorer must not use app imports, filesystem, network, DB, clock, randomness, or a hidden test runner.
- Grade the output the product consumes. For code-consumed routes, compare parsed fields, tool args, enums, ids, or branches. For human-read routes, score hard constraints deterministically and use metadata.judge only for residual semantic quality.
- Cite a code ref for every check. For consumed-looking fields you ignore, state why downstream does not depend on them.
- Use isolated replay only when the captured request and response contain enough evidence to measure the intended product quality.
- If intended quality depends on app imports, network, filesystem, DB, clock, live services, another model, search, vector lookup, browser or media execution, or a payment or API call, do not turn the model-output layer into a proxy promotion metric. Wire an existing bounded repository executable evaluator or stop setup.
- Regex on prose is wrong unless the literal is exactly what the code consumes.
- Include an import audit in the PR.

## 3. Calibrate Isolated Replay

Run:

```sh
npm run benchrouter:calibrate
```

Record which known-good and deliberately broken fixtures passed or failed. Local calibration checks the scorer against those fixtures; it does not prove overall task quality, production eligibility, or a successful runtime request. If the evidence cannot measure the intended quality, wire an existing bounded executable evaluator or stop.

The mutation or fixture suite should cover malformed output, empty output, wrong field type, missing consumed field, invalid enum, violated invariant, invalid tool call, and one structurally-valid-but-semantically-wrong case. For judged routes, include a valid variation that must pass.

## 4. Keep Credentials

- Runtime host secret: BENCHROUTER_API_KEY
- Runtime base URL env: OPENROUTER_BASE_URL = https://api.benchrouter.com/v1
- GitHub Actions authenticates with GitHub OIDC; no eval API key is stored in the repo.
- If BenchRouter was installed here before, verify the BenchRouter Evals workflow is enabled.

Store the runtime key securely. Do not put it in source files, commits, or the PR body. It does not expire with the setup code. If it is lost, create a replacement under Account → API keys or use benchrouter login followed by benchrouter keys create --product-id <product-id>. Do not restart onboarding to recover a runtime key. Install it as a host secret when the call-site switch ships.

## 5. Verify And Open PR

```sh
npm run benchrouter:calibrate
npx --yes --package @benchrouter/cli benchrouter doctor --phase evaluation --repo <owner>/<repo>
```

After finalizing the .benchrouter files, commit them so the stored commit_sha matches the files, then open a PR. The BenchRouter Evals workflow reports the route snapshot with GitHub OIDC; do not run the snapshot reporter locally or supply a local API token. The workflow reports route declarations, fingerprints, path labels, and code_ref hashes. It does not upload app source or authored eval files, is informational, and is never required to merge.

The first isolated-replay PR evaluates inline in its own GitHub Actions run. If that run fails, rerun the PR workflow. Server-dispatched recovery, background, and catalog runs require the workflow to exist on the default branch. A 404 or 422 dispatch response also needs an installation-grant and workflow-state check; it is not a model-quality result. Merge the PR to enable that dispatch path.

If a live call fails with Cloudflare 1010, first check the raw HTTP client's User-Agent and retry with an explicit generic value. Do not change the route id, base URL, or key for a 1010.

PR body:

1. Call site evaluated + route ID; whether the call-site switch is in this PR
2. Eval mode + cases + scorer + calibration
3. Rollback steps
4. Verification results: passed, failed, and skipped checks. Local calibration is not proof of production readiness. A skipped runtime check is not a successful request.

## 6. Switch The Call Site

For isolated replay, the PR comparison is on the route dashboard. Repository-executable evaluation cannot run untrusted PR-head code: it runs from the frozen default-branch commit after merge. A PR noop in executable mode is not a failed evaluation or a quality result.

- Preserve the supported wire protocol: OpenAI Chat Completions or native Anthropic Messages, or OpenAI Responses when declared by a repository executable eval.
- Send the BenchRouter route id as the outbound model. If a wrapper needs a provider prefix to select the transport, use a value such as anthropic:<route-id> and verify that its outbound body model is the unprefixed route id.
- Source the call site's SDK API key from BENCHROUTER_API_KEY. Native Anthropic sends this value as x-api-key. OpenAI-compatible clients send it as Bearer.
- Use the call site's base URL env for https://api.benchrouter.com/v1 in the call-site switch. Reuse a shared BenchRouter endpoint variable when possible. Switch only this selected call site to read it; do not create a new environment variable for every route. ANTHROPIC_BASE_URL uses the API root because the SDK appends /v1/messages; OpenAI-compatible base URLs include /v1.
- Preserve production request shape, streaming, timeout, auth mechanism, and response parsing. Capture and eval calls currently require non-streaming. Use existing valid non-streaming evidence or an existing evaluator's non-streaming mode, or stop. Do not disable production streaming or redesign the evaluator for setup.
- Official OpenAI and Anthropic SDKs already send a User-Agent. If this call site uses raw HTTP (Python urllib, a generic HTTP library, or a hand-rolled client), set an explicit generic User-Agent such as http-client/1.0. Do not put the app, repo, account, or host name in the header. Cloudflare error 1010 ("banned based on browser signature") is an edge block on the request signature, not a BenchRouter route, key, or contract error; one observed cause was a Python-urllib default User-Agent.
- If the call site uses a hardcoded provider URL, introduce or reuse a runtime base URL env and keep the generated route metadata in sync by rerunning the setup CLI if the route changes.
- If this requires unrelated app refactors, stop and report the blocker.

Run `npx --yes --package @benchrouter/cli benchrouter doctor --phase activation --route-id <selected-route-id> --repo <owner>/<repo>`. This validates the selected route's local wiring; it makes no runtime request by default.

Only with owner approval, deploy the call-site change and enable its BenchRouter configuration. Then record whether an authenticated application request actually succeeded. Until that request is observed, report runtime verification as not performed, not as production-ready. Do not deploy the customer's app automatically.
