# Install, update, uninstall and restore

Router runs on official Codex. It installs a Skill and ordinary custom-agent TOML files; it does not replace the executable, startup icon or parent model. Python 3.11+ with tomllib is needed for lifecycle scripts; normal task reads do not require Python.

## Install and update

Windows: set `CER_PYTHON` only if the normal Python is older than 3.11, then run:

```powershell
.\cer.ps1 install --scope user --set-subagent-defaults --dry-run
.\cer.ps1 install --scope user --set-subagent-defaults
.\cer.ps1 doctor --source-tree .
.\cer.ps1 doctor --scope user
```

Other platforms use `python3 -B scripts/install.py` with the same arguments. Project installations require `--scope project --project-root ABSOLUTE-PATH`; install only in a trusted checkout. `--dry-run` previews writes without applying them. The manifest records owned files and backup hashes. An update preserves additions and fails before overwriting modified owned files unless the user explicitly requests `--force` after reviewing them. Never use force to adopt unowned collisions. `--adopt-v01` is limited to exact known old contents.

`--set-subagent-defaults` adds missing `agents.default_subagent_model = "gpt-6.1-sol"` and `agents.default_subagent_reasoning_effort = "high"`. It preserves existing defaults, parent model, permissions and other configuration. A custom role's model/effort takes precedence over explicit spawn values; explicit values otherwise precede child defaults, which precede parent settings. Fixed roles pin effort. Auto aliases omit effort for explicit adjustment. Use no-history fork for routed work. Ordinary engineering and independent review use Sol61/high; the old Sol alias now has the same high default.

The normal mode is auto. Explicit fixed/adaptive modes remain supported. Legacy `host_mode` full/compat values only preserve installation metadata; neither requires a custom host, private tool, receipt, identity handshake or private completion service.

## Optional official Hook

A Skill install does not register a standalone Hook. The plugin distribution has only a narrow optional PreToolUse definition. Do not install both registrations for the same check.

```powershell
.\cer.ps1 guard install --scope user --boundary dispatch --dry-run
.\cer.ps1 guard install --scope user --boundary dispatch
.\cer.ps1 guard status --scope user --boundary dispatch --json
```

After a Hook command or bundle changes, inspect `/hooks` and trust that exact definition if intended. A changed Skill/role alone does not require Hook trust. Use a new chat to load role changes when needed; inspect the actual running executable and observed task identity instead of assuming a restart succeeded.

The Hook checks only visible explicit native spawn pins. Opaque or omitted parameters and unknown receiver identities are outside coverage, not grounds for locking parent reads or execution. Official tool validation and permissions continue to apply. Public chat sends remain under the official tool's explicit-user-authorization and archive behavior. Router grants no message, recipient, model or permission authority. Astra's current-task complexity and Sol61-unsuitability reasons remain parent workflow requirements where official Hooks cannot observe them. No absolute anti-bypass guarantee is claimed.

## Migration from custom-host installations

Stop only builds owned by the current task at safe boundaries. Preserve source changes, rollback records and data; never kill shared processes or erase databases. The historical host patch is not shipped as a required runtime or release input.

1. Inspect the actual process path/version, user `CODEX_CLI_PATH`, owned selector, installed Skill/roles and each Router-owned Hook independently.
2. Remove or update only an exact manifest-owned old Hook group using the existing lifecycle. Backups preserve the old group and scripts; other plugins, trust records and administrator policy are not reset.
3. If an old owned startup selector remains, `cer.ps1 host --restore --dry-run` previews it and `cer.ps1 host --restore` restores its saved prior value. The recovery command refuses changed external values, unowned records and links. Null means deleting the old user variable, not writing an empty string. There is no select/persist/custom-launch operation.
4. A top-level `agent_admission_hook` was a private custom-host setting. Remove it only after proving that exact value belongs to Router and saving a checked backup. The old guard manifest did not own arbitrary config fields; do not infer ownership from a similar name. Preserve all other configuration.
5. Open the existing data from the normal official icon at a safe boundary and verify actual official process identity. No database migration, checksum rewrite or custom binary is needed.

Legacy `--boundary writes` and `--boundary dispatch` identify separately owned registrations for recovery. Both now install the same spawn-only check; neither revives the old model-based write lock. Existing managed `hooks=true` is not ours to disable.

## Uninstall and recovery

```powershell
.\cer.ps1 uninstall --scope user --dry-run
.\cer.ps1 uninstall --scope user
.\cer.ps1 guard remove --scope user --boundary dispatch --dry-run
.\cer.ps1 guard remove --scope user --boundary dispatch
.\cer.ps1 install --scope user --restore 'ACTUAL-BACKUP-PATH' --dry-run
```

Uninstall removes only owned unchanged Skill/role files and reverses only the defaults recorded as owned. Additions, user customizations and backups remain. Hook registration is a separate lifecycle. Restore validates scope, journal hashes and current content; an old backup does not authorize overwriting later unrelated changes. Never remove all of `.codex` or other plugins. Check [acceptance](ACCEPTANCE.md) after migration.
