# Codex Efficiency Router

A small workflow for official Codex: complete the task well, use bounded parallel work when useful, and avoid repeated context and unnecessary tool calls. It does not replace Codex or enforce business intent.

## Routing and quality

Ordinary engineering and independent review use **GPT-6.1-sol/high**. The parent model stays unchanged. Simple authorized work can stay with the parent. Use a different effort only when the task warrants it; the automatic roles accept explicit effort, while fixed roles pin it.

Official precedence is per setting: custom role file > explicit spawn parameter > `[agents]` default > parent. Roles inherit existing permissions; they do not grant additional authority. A full-history fork inherits the parent, so use a compact task packet with no history fork for a routed task. See [dispatch](skills/codex-efficiency-router/references/dispatch.md).

Astra is exceptional: the parent must explain why the current task is very complex **and** why Sol61 is unsuitable. This also applies when an old Astra receives new work; “continue” and old conclusions do not waive it. This is a workflow obligation when official interfaces do not expose the receiver identity or rationale.

Before implementation, define the main causal gap, failure/cleanup chain, scope and acceptance. Send children only relevant facts, files and checks. Start independent review once a stable part can be reviewed, alongside unrelated implementation. The parent reads actual production differences, key call chains and applicable test results. Findings produce explicit rework and a review of the corrected differences. Child PASS and green tests alone do not complete the original objective. Standalone questions can be answered without discarding unfinished engineering work.

Batch targeted searches and reads. Use the optional Reader only for large output. Reuse unchanged evidence, send deltas to an existing owner, do useful independent work before waiting, and avoid repeated progress or completion-list calls. No model classifier, private completion service, Stop-prompt loop, credential system, background service or custom host is required.

## Install and update

Use Python 3.11+ (including `tomllib`). Windows checks the interpreter before mutation:

```powershell
$env:CER_PYTHON = 'C:/absolute/path/to/python.exe'
.\cer.ps1 install --scope user --set-subagent-defaults --dry-run
.\cer.ps1 install --scope user --set-subagent-defaults
.\cer.ps1 doctor --source-tree .
```

On other platforms:

```sh
python3 -B scripts/install.py --scope user --set-subagent-defaults --dry-run
python3 -B scripts/install.py --scope user --set-subagent-defaults
```

The installer backs up owned changes and preserves custom or unowned files. `--set-subagent-defaults` sets missing **child** model/effort defaults only; it does not change the parent's model or overwrite user defaults. Existing values win. Re-run the same command to update. `--mode auto` is the normal role setup; fixed/adaptive are explicit overrides. Legacy `--host-mode full|compat` values remain installation metadata; both use the official workflow.

[Installation, migration and recovery](docs/INSTALL.md) · [Native role presets](agents/sol61-engineer.toml)

## Optional official Hook and its limits

The optional PreToolUse Hook checks exposed native spawn pins for known invalid direct-request model/effort values. It does not inspect internal databases, decrypt opaque tool inputs, require HOLD/RELEASE, or block parent operations because model metadata is unknown. Omitted, opaque and otherwise unobservable parameters are outside its coverage. No Stop Hook is registered.

Public chat messaging is outside child admission. The official tool still requires explicit user authorization for the specified recipient and content and handles archived chats. Router does not authorize unrelated messages, change the recipient's permissions/model, or unarchive anything. It cannot infer natural-language authorization.

The Hook cannot prove Astra rationale or force reassessment on every unexposed native reuse path. Defaults, observed hook coverage and workflow compliance are distinct. Registered/trusted files are not evidence of runtime enforcement.

```powershell
.\cer.ps1 guard install --scope user --boundary dispatch --dry-run
.\cer.ps1 guard install --scope user --boundary dispatch
```

Review the changed definition in `/hooks` before trusting it. Skill/role changes do not require Hook trust; new chats may be needed to load updated roles. Never use a restart as proof that the right host loaded.

## Legacy migration

Retired custom-host work is historical, not a required runtime or release input. Only `cer.ps1 host --restore [--dry-run]` remains to recover an owned old startup selection. No command selects a custom binary or replaces the official icon. Separately remove owned old Hook registrations with the existing guard lifecycle; preserve all other hooks and managed policy. See [migration instructions](docs/INSTALL.md).

## Uninstall and validation

```powershell
.\cer.ps1 uninstall --scope user --dry-run
.\cer.ps1 uninstall --scope user
.\cer.ps1 install --scope user --restore 'ACTUAL-BACKUP-PATH' --dry-run
```

Uninstall removes only manifest-owned Skill/roles/defaults. Separately registered Hooks use their own removal. Backups and user additions remain. Do not reset `.codex` or remove administrator policy.

Run the unittest suite, source doctor, compileall and diff checks. Lifecycle tests cover isolated install/update, dry-run, collisions, edits, rollback and uninstall. Actual official-host implementation, independent review, parent acceptance and measured input/cached-input/output remain separate from static tests. [Acceptance](docs/ACCEPTANCE.md) · [Accounting](docs/BENCHMARKING.md)

[Architecture](docs/ARCHITECTURE.md) · [Hook boundary](docs/WRITE-GATE.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)
