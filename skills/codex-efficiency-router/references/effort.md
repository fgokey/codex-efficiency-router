# Select capability once per work unit

|Role|Model/effort|
|---|---|
|`luna_worker`|gpt-6-luna/high|
|`terra_executor`|gpt-5.6-terra/medium|
|`sol61_engineer`|gpt-6.1-sol/high|
|`sol_engineer`|gpt-6.1-sol/high (migration alias)|
|`astra_architect`|gpt-6-astra/high|

Default engineering AND review use Sol61/high. Adjust effort reasonably to the task: confirmed simple work may use medium; stronger effort needs a reasoning bottleneck and expected benefit. Bounded Terra and mechanical Luna work require low risk and strong checks. Low remains opt-in for deterministic Luna tasks. Build duration or retries alone do not justify escalation.

Custom role model and effort overrides belong in explicit spawn arguments. Use `cer_auto_<role>` with explicit model, reasoning_effort and `fork_turns=none` when overriding inherited settings. Precedence: explicit spawn arguments > agents defaults > parent settings, before role overlay. Ordinary fixed `sol61_engineer` and `sol_engineer` pin high; auto aliases omit effort so explicit effort works. A role overlay can change settings: use an unpinned alias for adjusted effort. Requested settings do not prove actual execution; disclose unobservable host behavior without blocking authorized work. Respect explicit pins and supported effort limits; never silently remap.

Sol means GPT-6.1 Sol only. Never select gpt-6-sol or gpt-5.6-sol for new work, pins, fallback or owner reuse. The old role filename is a migration alias, not another model. Retired-model requests fail rather than silently remap.

Same-configuration delegation needs contextual value AND net benefit. Prefer one implementation owner plus an on-demand independent reviewer. Two writers max; parallelize independent units without shared write/build state. Reuse compatible owners at safe boundaries. Preserve attempts and user limits across owners and effort changes. Missing requirements, authority, environment or observations need repair, not escalation. No compulsory tier ladder or repeated model probes.
