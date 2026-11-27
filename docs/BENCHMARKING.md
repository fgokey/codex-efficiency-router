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

## Candidate message/context guidance: promotion withheld (2026-11-27)

Four fresh official Sol61/high read-only tasks reviewed two identical temporary Python fixtures per pair: an LRU cache and a generation-aware request registry. The parent froze the specifications and checked the actual findings; both arms found all six cache violations and all three registry root causes, including exception/reentrant cleanup paths. No production writes or CEF messages occurred. Previous guidance was the installed 721fe5b dispatch; candidate guidance came from the working tree with its proposed role reporting sentence in the task packet. Candidate roles were not installed, so this is a prompt/workflow check, not installed-role activation acceptance.

| Pair / guidance | Native start/end UTC | Seconds | Input | Cached subset | Output | Total | Tool rounds / messages |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Cache / previous | 12:17:44.091 / 12:18:52.936 | 68.845 | 88640 | 73472 | 2869 | 91509 | 2 / 0 |
| Cache / initial candidate | 12:17:57.515 / 12:19:16.171 | 78.656 | 89401 | 84736 | 3272 | 92673 | 2 / 0 |
| Registry / previous | 12:19:49.984 / 12:20:57.300 | 67.316 | 88848 | 84480 | 2763 | 91611 | 2 / 0 |
| Registry / corrected candidate | 12:20:04.221 / 12:21:19.373 | 75.152 | 89410 | 84992 | 3176 | 92586 | 2 / 0 |

All fresh usage baselines were zero; input includes cached input and output includes reasoning. Actual native identities matched Sol61/high. The reporting rule was corrected between pairs after independent review: scope changes and review findings must remain prompt messages, alongside blockers/decisions. The same reviewer rechecked that correction. Pair results are not repetitions of an identical candidate version. Candidate totals were 185259 versus 183120 Token and summed child durations 153.808 versus 136.161 seconds: neither promotion requirement improved. Summed concurrent child durations are not whole-chain elapsed time, and parent/reviewer overhead is excluded. The small uncontrolled-cache sample has no general fee/performance interpretation. Both arms were already fresh and sent zero messages, so long-history reset and high-frequency-message benefits were untested at this checkpoint. The later continuous replay is recorded below; installed guidance remains 721fe5b.

## Continuous real-CEF tooling replay (2026-11-27)

This replaces the short-review proxy with two sequential real production-tool deliveries: configuration-header generation from resolved V8 JSON and target X11, then SDK binding rollback and early manifest/config alias rejection. The generator/BUILD/test baseline is actual CEF Git HEAD 23f1736e2d5e65155607a588e09ab3efd254dd38. The ignored local staging script has no Git history; its controlled preimage removes only two observed protection blocks from the frozen real script. It is not represented as original historical bytes or a reproduction of a complete runtime overwrite. Fixed checks execute generation, CLI, real file writes, failure injection and five real hardlink aliases; GN wiring is static only. No CEF compilation, PE or browser/runtime acceptance is claimed.

Each arm has its own fresh native Sol61/high experimental parent, production copies, Git baseline, test processes and frozen tests. All implementation/review children are actual Sol61/high, no-history forks. Retained mode explicitly replays the observed long-lived writer/reviewer path across both deliveries; it is not claimed to be mandated by the old Skill. Bounded mode uses separate owners for independent deliveries and keeps same-chain findings/rework with their original owners. Early review of the untouched second delivery overlaps first-delivery implementation. Experimental parents read actual production diffs and tests, independently run acceptance, return findings and re-review corrections. The outer evaluator also verifies results and unchanged frozen inputs. Filesystem scope is an instruction boundary, not an ACL claim. Candidate role reporting text is supplied in task packets alongside native roles; candidate installation is withheld until promotion criteria pass.

| First pair | Parent start/end UTC | End-to-end seconds | Input | Cached subset | Output | Parent + all child total | send_message / followup_task |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Retained owners | 12:40:07.558 / 12:47:49.850 | 462.292 | 4516384 | 4328704 | 26535 | 4542919 | 13 / 3 |
| Bounded owners | 12:48:23.933 / 12:58:24.771 | 600.838 | 4237413 | 4042368 | 25573 | 4262986 | 7 / 3 |

Both passed fixed config5 + updated upstream4 + binding4, with additional first/third publication/preparation failure checks. Both exercised genuine review findings, source fixes, parent review and correction. The outer evaluator rejected weakened CLI status assertions in retained mode and an unrequested production exit-status change in bounded mode; original owners corrected them and original reviewers rechecked. Bounded mode also encountered an official deletion-policy rejection for test bytecode cleanup, stopped equivalent retries and retained the artifacts. All continuation/idle time through final correction remains included. Token fell 6.16% and messages fell 13 to 7, but wall time rose 29.97%; this pair did not qualify for promotion. Late outer acceptance timing, differing rework and cleanup noise prevent attributing wall time solely to owner reuse. Uncached input rose from 187680 to 195045, so no fee/quota saving follows.

Counts are cumulative per native thread, each fresh baseline zero; cached input is a subset and reasoning is not added twice. Parent increments matched its own request usage (37/35 updates checked), so child usage is added separately without double counting. The experimental parent and every owned descendant are included; shared preparation and outer evaluation are separate experimental overhead, not free work or fairly assignable per arm. Both experimental parents are Sol61/high; the real CEF parent remains Astra/high and was not contacted or changed. This is workflow-on-workflow on the same official host, not an all-plugin-off control or a prediction of the complete CEF upgrade.

A single corrected paired replay was scheduled in reverse order. Both arms receive the same explicit existing CLI status contract and ignore *.pyc as the real CEF .gitignore does; they do not delete caches. Candidate guidance also makes caller/CLI contract preservation explicit before editing. Initial source trees and frozen tests are identical. This is a corrected protocol/candidate, not another unchanged repetition of the first pair; all results must be retained and promotion still requires quality, wall time and Token to pass together.

| Corrected pair, reverse order | Parent start/end UTC | End-to-end seconds | Input | Cached subset | Output | Parent + all child total | send_message / followup_task |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Bounded owners | 13:02:28.848 / 13:10:32.629 | 483.781 | 2848060 | 2689536 | 24490 | 2872550 | 4 / 1 |
| Retained owners | 13:11:26.755 / 13:18:53.113 | 446.358 | 3570848 | 3420032 | 26432 | 3597280 | 7 / 3 |

The corrected pair reduced total Token 20.15% and messages from 7 to 4, but increased wall time 8.38%. Both parents used eight native wait calls; bounded mode created four children instead of two. These observations do not isolate which change caused the timing difference. Uncached input increased from 150816 to 158524; lower total Token does not establish a fee or quota saving. Both arms passed the fixed config5/binding4 and first/third publication/preparation checks; retained mode also passed five updated upstream tests and bounded mode four. The outer parent read every production hunk, reran the fixed/upstream checks, verified the original Windows CLI status 4294967295 and confirmed frozen inputs were unchanged. Only the four authorized source files changed in each arm.

Additional real-file compound-failure checks then exposed a quality gap. When a published output was replaced by a directory before the third publication failed, bounded mode raised a secondary PermissionError instead of the original OSError and left the first, still-restorable output changed. When a pending temporary file was replaced by a directory before the second publication failed, bounded mode again masked the original error and left another removable temporary file. Retained mode preserved the original error and continued compensation of the other actionable paths in both checks. The checks do not prove blocked paths were restored/deleted, nor that secondary-error diagnostics were sufficient. Ordinary green regressions therefore did not establish equal quality. The candidate's late quality wording now explicitly covers existing CLI contracts and secondary rollback/cleanup failures; this wording has not undergone another native performance replay and is not evidence that the observed task defect is fixed.

At that checkpoint promotion was withheld: neither pair met the combined quality, wall-time and Token criteria. No commit, push, installation, CEF/V6 message, automation or host change was performed for that candidate. Those two long paired replays are the earlier bounded experiment. These are controlled production-tool workflow replays, not full CEF builds or an all-plugin-off comparison. Shared fixture preparation and outer evaluation remain additional, separately unallocated experiment overhead. The installed guidance remained 721fe5b; subsequent authorized repair and results follow below.

Final local rule regression: 705 tests, 700 passed and five skipped, 146.736 seconds; documented contracts 24/24, all three rendered instruction profiles within budget, role model/effort/permission metadata unchanged, and diff whitespace checks passed. These static/offline checks do not overturn the failed native quality/performance gate.

## Recovery and orchestration repair (2026-11-27)

The next authorized round retains the same two real production-tool deliveries. Binding acceptance now includes first/second/third preparation and publication failures, blocked restoration, blocked cleanup during an existing error, and cleanup failure after otherwise successful publication. Original error identity, secondary diagnostics, remaining actionable compensation and honest blocked-path reporting are checked with real files. Both previous artifacts failed the three added checks; the prior retained artifact also lacked secondary diagnostics and hid cleanup-only failure. It was not a perfect quality oracle.

The first new retained chain exposed an evaluator error: `str(exception.__notes__)` escapes Windows backslashes. The root corrected both arms' two diagnostic assertions to join individual notes instead, without changing production code or recovery assertions. Its initial failures, root messages, delay and counters remain recorded; this arm is quality/rework evidence, not the efficiency control. The corrected immutable regression SHA256 is `3782ba839ecc7d16775ae25059e19ea5b5f4f47bfbe333c082d4f6e90f63a7b9`. The candidate and clean retained arms start with identical full source/test/requirement trees `8eaca2d0e7f4b0db7c9739c33219182a380d2969`. The original 29 frozen inputs remain unchanged.

| Chain | Parent start/end UTC | Whole-chain seconds | Input | Cached subset | Output | Parent + all descendants |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| retained3, evaluator corrected during work | 13:55:31.365 / 14:02:18.087 | 406.722 | 3798517 | 3605504 | 17393 | 3815910 |
| candidate3 | 14:02:54.698 / 14:08:20.215 | 325.517 | 3493629 | 3336064 | 20121 | 3513750 |
| retained4, clean control | 14:08:47.986 / 14:14:16.583 | 328.597 | 3097586 | 2955008 | 15557 | 3113143 |

All three completed both deliveries with actual parent production-diff/source/test review, independent review and config5/upstream3/binding7 acceptance. The root independently reran config/binding on candidate3 and retained4 and inspected the recovery changes. Only the four authorized production files changed, apart from the explicitly root-owned evaluator correction in retained3. Candidate3 used two authors reviewing each other's stable changes; retained arms used one implementation owner and an independent reviewer across both deliveries. No manufactured rework was added. No full CEF/GN build, PE/SDK/native-launcher runtime acceptance is claimed.

Candidate3 versus the clean control was only 0.94% faster and consumed 12.87% more Token; it failed promotion. Comparing it against the interrupted evaluator-repair arm would falsely make both efficiency metrics look improved. Candidate3 parent had 30 model responses versus 23 and 1690666 input versus 1176105; child input fell 118518 but parent input rose 514561. Self-resolved query-error reporting and phased diagnostic/write dispatch contributed extra interactions; their exact individual Token effects are not isolated. The narrower candidate delegates diagnosis/fix/checks together and restricts routine messages to stable handoffs or actionable blockers/decisions, retaining scope/findings and full parent review. A final bounded candidate replay uses the same clean frozen input and acceptance; its result must pass the same gate before any delivery.

Native records identify every listed parent/descendant as official CLI `0.171.0-alpha.13.2`, actual `gpt-6.1-sol/high`. Per-request usage sums equal each fresh thread's final cumulative counter; cached input and reasoning are not counted twice. Experimental parents are not the live CEF parent, which remains unchanged and uncontacted. Fixture preparation, this controller and separate rule/timing reviews are additional experiment overhead, not zero or included in the per-arm values. These observations are not an all-plugin-off control or general cost/quota savings.

### Final narrowed candidate

| Chain | Parent start/end UTC | Whole-chain seconds | Input | Cached subset | Output | Parent + all descendants |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| candidate4 | 14:19:48.117 / 14:23:45.283 | 237.166 | 2551683 | 2362240 | 12925 | 2564608 |

Candidate4 and retained4 started from the identical corrected tree and used identical fixed acceptance. Against that clean control, wall time fell 91.431 seconds (27.82%) and total Token fell 548535 (17.62%). Cached input is included in input. Uncached input rose from 142578 to 189443; no billing/quota saving is established. This is one clean pair for the final wording, not a repeated estimate of a universal effect. Retained3 remains excluded from the efficiency comparison; candidate3's negative result remains above.

The final implementation owner received both already-authorized deliveries upfront, kept diagnosis/fix/checks in one turn and continued unit2 while stable unit1 received independent and parent review. The reviewer remained independent of the author. Only dependencies waited for acceptance. Parent model responses fell from 23 to 22; parent input fell 175186, and child input fell 370717. Owner implementation used one turn rather than two; no routine write-release handshake or extra worker was added. These observations support this bounded workflow choice; they do not isolate every word's causal effect or guarantee faster future tasks.

Both final arms passed config5, updated original3 and binding7. The outer parent opened all candidate production hunks and changed tests, independently reran all three check sets, verified fixed tests/requirements and the four-file scope, and confirmed original/secondary diagnostics plus continued compensation. External blocking directories remained honestly reported. No review finding was manufactured: actual failures/returns/rechecks remain in the earlier trials; the final independent reviews had no actionable remaining finding. No full CEF/GN build or real SDK/native-launcher runtime acceptance occurred.

Native parent IDs: retained3 `01a21d4a-2ae4-72a1-aab3-7d7a6401d8bc`, candidate3 `01a21d50-deab-7181-ae03-35b41644f9af`, retained4 `01a21d56-5317-79c3-aeab-3312d302ce7e`, candidate4 `01a21d60-5564-7ec1-9abe-382f5a919efb`. All final candidate contexts were actual Sol61/high, with per-request sums matching final cumulative counters and zero JSON parse errors. Running Codex processes were verified at the official `OpenAI/Codex/bin/05cc0fd428644ef6/codex.exe` path; user `CODEX_CLI_PATH` was unset. No CEF/V6 messages or automations were used.

The four new native chains consumed 13007411 total Token in aggregate, including the evaluator-repair arm and rejected candidate3; this experiment cost is not future savings. Controller and separate audit overhead remain additional. Do not extend the benchmark indefinitely or silently omit failed attempts.

The final candidate meets the bounded functional, quality and observed efficiency gate. Independent rule review and delta re-review passed. The full suite executed 705 tests in 147.240 seconds: 699 passed, five skipped and one old instruction-wording assertion failed. Both equivalent wording expectations in that test were updated; the entire affected quiet-coordination and documented-contract modules then passed 44/44 in 1.287 seconds. Together with the unchanged passing tests, final coverage is 700 passing and five skipped; this is a full run plus targeted correction/recheck, not a falsely reported second full run. Source doctor, all-profile budgets, release consistency, compileall (58 files) and diff checks passed. Delivery retains the existing normal user auto installation, models/effort/permissions and Hook implementation.
