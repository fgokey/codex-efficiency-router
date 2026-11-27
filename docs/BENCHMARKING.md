# Benchmarking: do not confuse route tests with model performance

This release includes offline regression tests and a **descriptive paired-run comparator**. Native observations must be recorded with their exact variant and evidence; offline tests do not establish model performance. There is no automatic online learning, hidden telemetry or per-turn ledger.

## Evaluation design

Use representative tasks from more than one repository: small edits, settled implementation, ambiguous bugs, difficult design, migration strategy and negative controls such as missing permissions or a broken build environment. Include tests for explicit and implicit Skill triggering, irrelevant requests, disabled routing, actual model selection, handoff correctness and complete-task outcomes.

Compare a fixed baseline configuration to the router on the same repository revision, dirty-state policy, environment, tools, task input and externally defined acceptance. Run multiple trials; model output is nondeterministic. Isolate variants so one run's edits do not leak into the other; alternate execution order or control warm/cold-cache conditions. Keep reviewer/grader independence for important judgment not covered by tests.

Measure regressions first. A lower success rate or an important newly failing case is not rescued by cheaper tokens. Aggregate success alone can hide a regression in a critical task. For a quality claim, predefine a tolerable non-inferiority margin, sample size and uncertainty analysis; this simple comparator does not perform that statistical analysis.

## Whole-task accounting

For each trial capture actual parent and child model/effort, total input/output/reasoning usage with the provider's counting semantics, cached input, all retries, verification work, tool duration, task start/end and remaining unknowns. Do not double-count reasoning tokens if already included in output totals. Do not sum repeated cumulative `thread/tokenUsage/updated` totals: take each thread's final total or deduplicated deltas, then aggregate all owned threads. Record `model/rerouted` when exposed.

Include fixture preparation, scoped dispatch, reads, implementation, parent review, retries and waits in the whole-task totals. Keep task execution and orchestration subtotals so either can be inspected without presenting a child-only number as the total. Prefer deterministic local fixture setup, frozen oracles and metric aggregation; extra model calls are not prerequisites for an evaluation. Dispatch an official worker only after its scoped task and prerequisites are ready; do not precreate idle workers. Record observed model/effort when available and otherwise keep that evidence unknown. Missing metadata does not block already authorized work or grant new permissions.

Define expensive-model tokens consistently across both variants. Cost and tokens are different; API list pricing must not be converted to Codex subscription quota. Cache discounts are not zero tokens. Use full task elapsed time, not first-token latency or the sum of concurrent child durations.

## Normalized input for the optional comparator

`runs.json` is an array of paired records. One row represents the **entire task** after correct accounting. Example below is synthetic, for format demonstration only:

```json
[
  {"task_id":"sample", "trial_id":"1", "environment_id":"revision-and-env-v1", "acceptance_id":"checks-v1", "variant":"baseline", "outcome":"pass", "total_tokens":100, "expensive_model_tokens":80, "elapsed_seconds":20},
  {"task_id":"sample", "trial_id":"1", "environment_id":"revision-and-env-v1", "acceptance_id":"checks-v1", "variant":"router", "outcome":"pass", "total_tokens":70, "expensive_model_tokens":20, "elapsed_seconds":15}
]
```

```sh
python3 scripts/compare_runs.py runs.json
```

Use `outcome` = `pass`, `fail` or `unknown`. Omitted/null metrics mean unknown, not zero. Token fields must be nonnegative integers; elapsed seconds must be finite and nonnegative. Both variants must share environment and acceptance IDs. Duplicate or incomplete pairs are rejected.

The report identifies baseline-pass/router-fail regressions, unknown outcomes, both pass counts, and sums of comparable metrics. If any value of a metric is missing, its aggregate is unknown. Zero baseline has no percentage reduction. `no_observed_regression` means only that this sample showed no paired pass-to-fail case: **both variants could still have failed**. Check pass counts and failure severity before interpreting it.

Legacy CLI exit: 0 only for no observed regression AND every Router outcome passing; 1 for any incomplete Router acceptance, regression or unknown outcome; 2 for invalid input. `router_acceptance` distinguishes completion from relative regression. Legacy `efficiency_claim_eligible` is always false because this format lacks per-call monetary provenance. Exit 0 is not a production rollout certificate. Samples are not automatically accumulated, used to tune thresholds, or uploaded.

The three-variant format (`baseline`, `policy-only`, `guarded`) returns schema 3. Its CLI exits 0 when `quality_status` is `pass`, 1 for incomplete quality and 2 for invalid input; efficiency eligibility has additional accounting, sampling and boundary requirements. Per-model rows mark `calls_complete`, `usage_status`, `price_status` and counted `cost_basis` values (`actual`, `rate-card-estimate`, `UNKNOWN`). Missing calls make token totals null; missing prices or mixed currencies make `costs` null. Complete mixed actual/estimated costs remain estimates and retain both basis counts. UNKNOWN never means zero or savings.

## Release acceptance

Offline tests guard shipped policy, packaging, install/uninstall/restore and measurement semantics. Live model suitability, actual dispatch and verified task outcomes need a separate user-host evaluation. Only after those trials can real token or latency improvements be reported. See [evaluation sources](PRIOR-ART.md).

## v0.3 behavioral acceptance

The [20-case corpus](../evaluation/behavior_cases.json) includes natural user prompts, fixture setup, required observations and forbidden behavior. CI checks its shape only; all live results remain null. A human constructs isolated fixtures and presents prompt/setup without exposing grader answers. Grade actual changes, traces and requirement evidence; do not infer triggering or correctness by scanning output for model names. Completion, handoff and recovery helpers test declared conditions, not natural-language inference. No online calibrator or automatic model trial is included. [Protocol](QUALITY-PROTOCOL.md).

## v0.7 candidate extension

See [three-arm per-call accounting and subprocess measurements](BENCHMARKING-v0.7.md).
The original paired format remains supported, but without attributable per-call money
and all descendants it cannot establish monetary efficiency. No live savings are claimed.

## Off/on per-call pairs

The same `scripts/compare_runs.py runs.json` command also accepts `off` and `on` rows
(schema 4 output). Keep the legacy three-arm format separate; neither format permits
silently dropping a failed or incomplete trial. Freeze at least three task families,
three pairs per family, and their independent acceptance before execution. Randomize
the first order, then alternate; each task's orders must be balanced within one pair.
Record `randomized_order=true` for that randomized-start schedule and `run_order=1|2`.

Each row retains `task_id`, `trial_id`, `environment_id`, `input_id`, `acceptance_id`,
`outcome`, whole-task `elapsed_seconds`, and the existing per-call usage/cost fields.
Add observed `skills_enabled` (false for off, true for on), `isolation_evidence`,
`parent_call_id`, and `owned_scope_ids`. Every call needs its actual `scope_id`,
model, effort (including `ultra`), attempt and status. The parent model/effort and
task/environment/input/acceptance controls must match across all repetitions.
Isolation evidence must identify the verified loaded Skill/role/Hook/config state;
a nonempty reference is supplied evidence, not a comparator or live-host attestation.
Do not call a run off when it only omitted additional Skill activation.

Owned scopes must match the observed calls exactly and cannot be counted in another
run. Distinct `call_id` invocations may share a scope and each have `attempt=1`;
`attempt` is a call's retry ordinal, not a unique sequence within its scope.
Duplicate call IDs remain errors. Include failed/retried attempts once each. Attribute shared preparation/review
to one owned scope using `shared_parent_scope_ids` and `shared_parent_attribution`;
its calls remain in the totals. Unallocated/shared costs or missing descendants mean
`calls_complete=false`, never zero or a child-only whole-task claim. If a parent
cannot be allocated without biasing a pair, the affected comparison remains incomplete.

Optional per-call `usage_snapshots` hold cumulative counters with integer `sequence`
and a terminal `final=true`. Repeated identical sequence records count once;
conflicts, decreasing counters, or counters after final are errors. Only the final
counters count; no terminal snapshot leaves usage UNKNOWN. Explicit call counters
must agree with the final snapshot. Cached input is a subset of input; optional
reasoning is a subset of output and is never added again.
Each call declares `usage_semantics=per_call` for one attempt's counters or
`scope_cumulative` for the final cumulative scope counters. The latter requires
snapshots and cannot share its scope with other call records: do not add a thread
total to that thread's individual turns. The output retains final per-call counters,
attempt/status, scope ownership and task/control identifiers for independent audit.

`claim_eligibility` reports token, elapsed-time and monetary eligibility separately.
All require accepted tasks, complete ownership/identity, finite repeated sampling
and observed boundary checks. Missing usage invalidates token claims; incomplete
call coverage invalidates all efficiency claims. Missing money leaves monetary cost
UNKNOWN without suppressing independently complete token/time evidence. Rate cards
remain estimates and do not establish actual subscription spending. The old
three-arm `efficiency_claim_eligible` money gate is unchanged.

Executors and parents may use authorized bounded native reads in the same
task/root/link/output scope, avoiding unnecessary helper calls. Official read-only
roles and existing permissions still apply; unknown identity adds no restriction.
This grants no access and does not claim native tools implement Reader's contract. When using Reader,
for known physical paths reuse its CLI directly; help/list/locate is needed
only for missing syntax, unknown locations, stale evidence or an error. In PowerShell,
with verified `$python`, `$skill`, `$repo`, output budget and framing already known:

```powershell
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$cerRaw = '[{"op":"page","path":"VERSION"},{"op":"page","path":"AGENTS.md"}]' |
  & $python -I -B "$skill/scripts/readonly_reader.py" batch --root $repo --requests - --max-bytes $maxBytes --framing-bytes $framingBytes
if ($LASTEXITCODE -ne 0) { throw 'Reader failed; inspect the error before parsing' }
$cerResponse = $cerRaw | ConvertFrom-Json
```

Capture the response before parsing; retain every status/error/cursor and continue
only pending requests. Small complete page requests are captured first to free the
remaining batch budget; results retain request order. Full path/link preflight,
strict UTF-8/JSON, SHA-bound continuations and aggregate framing limits still apply.

## Official-host measurement boundary

Record the official process version/path, repository revision, configuration, task/acceptance and usage start/end for each parent and child. Use finite matched multiple rounds. Fresh trials start at zero; reused trials need real baseline counts. Cached input is a subset of input, and reasoning output is not added twice when included in output. Distinguish total input, cached input, output, wall time, waiting, tool overhead, completion/blockers, defect discovery, parent review coverage and rework. Missing counters are unknown, never zero.

A workflow-on/off comparison on the same managed official host is not a fully disabled-plugin control. Managed hooks=true and other plugins must not be bypassed; disclose this gap. Smaller instruction bytes or fewer calls are descriptive, not actual Token or fee savings. No general quality/speed claim follows from a small sample. Historical custom-host canaries are not acceptance for the official workflow.

## Limited official-host workflow observations (2026-11-27)

Observed official desktop CLI 0.171.0-alpha.13.2; all six fresh native tasks actually recorded gpt-6.1-sol/high. Two frozen tasks: cache coalescing (12 independent parent cases) and generation-aware cancellation cleanup (9 cases). Both tasks passed in every variant; independent review found no defect, so no artificial rework was introduced. Separate migration review did find real issues, returned them to owners and reviewed the corrections.

| Two-task variant | Input | Cached subset | Output | Input + output | Child wall seconds, task 1 / task 2 | Tool calls |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Direct baseline workflow | 118080 | 112384 | 1985 | 120065 | 28.773 / 26.881 | 2 |
| Router redundantly loaded by each child | 179503 | 171520 | 2436 | 181939 | 36.261 / 37.127 | 4 |
| Parent Router, scoped Sol61 role/task packet | 113881 | 97536 | 2359 | 116240 | 34.548 / 32.345 | 2 |

Every fresh thread starts at zero; final native cumulative counters were taken once, not summed across repeated events. Reasoning is already included in output. Per-task durations are task_started to task_complete, not the printed in-memory microtest times and not the sum of concurrent tasks presented as total elapsed time.

The compact role flow used 36.1% fewer child input+output tokens than redundant child loading and one fewer tool round trip per task. Against direct baseline it used 3.2% fewer child total tokens but the summed child durations were 20.2% higher; this small, nonrandomized sample does not establish a speed gain. Its uncached input was 16345 versus 7983 for redundant loading, so neither a fee reduction nor weekly-quota reduction follows. Cache conditions, distinct builtin/custom-role instruction context and scheduling were not held constant. The prior extra read was an explicitly requested child Skill load, not proof that normal automatic routing always does it.

Shared accounting was not omitted: the observed parent/reviewer/implementation-and-trials window was 06:44:03.662Z through the latest parent usage event at 06:51:52.206Z. Root cumulative input start/end: 2025277370 / 2033262671; cached start/end: 1987678848 / 1995648000; output start/end: 4580688 / 4598593. Parent delta: input7985301, cached7969152, output17905. Owned child deltas in that same window, including the independent reviewer and concurrent migration rework: input5269616, cached5218816, output17389. Combined observed window: input13254917, cached13187968, output35294, total13290211; uncached input66949. This mixed window includes integration work and cannot be allocated fairly to individual variants or called the final whole-project total. Large retained parent/reviewer contexts dominate it; child-only reductions are not whole-chain savings.

Both arms retained the official host, managed hooks=true and other plugins. Baseline explicitly omitted the Router workflow; it was not a fully disabled-plugin host. No administrator policy was bypassed. Token observations are native recorded counters, not an invoice, subscription quota measure or universal performance result. No standalone experiment ledger/service is required.

## CEF build-recovery guidance check (2026-11-27)

Three fresh official Sol61/high native tasks prepared, but never executed, a recovery command from the same existing CEF task index and three historical build logs. All recovered the four required environment variables and five targets, retained the failure history and labeled runtime results unknown. The parent checked the cause, successful-build evidence and required tool/SDK paths. This exercises read-only recovery preparation, not compilation, a production-task completion benchmark or all-plugin-off control.

| Guidance | Native start/end UTC | Seconds | Input | Cached subset | Output | Total | Tool rounds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous | 08:18:15.774 / 08:19:51.379 | 95.605 | 221051 | 171520 | 3785 | 224836 | 4 |
| Initial candidate | 08:18:30.988 / 08:20:29.273 | 118.285 | 275953 | 207232 | 4623 | 280576 | 5 |
| Candidate limited to required roots | 08:22:04.774 / 08:24:29.305 | 144.531 | 327734 | 295680 | 5006 | 332740 | 6 |

Fresh counters start at zero; final cumulative values are counted once. Cached input is included in input. These child-only observations exclude parent and review overhead, have no randomized/cache-matched repetitions and show no speed or Token gain. Both candidates overchecked generated environment paths. Consequently the final wording removes mandatory rechecking: reuse verified evidence and check changed or missing dependencies only. That final wording has contract tests and independent review, but no further native performance measurement; do not claim that its efficiency is proven. Ordinary new-unit handoffs and bounded reads remain workflow requirements, not host enforcement.
