# Codex Efficiency Router

基于官方 Codex 的配置、自定义 Agent、Skill 和可选 Hook。目标是任务完成质量高、执行快、Token 开销低；不替换宿主，不新增控制服务。

## 路由与质量

普通工程和独立审查默认 **GPT-6.1-sol/high**，父模型不变；简单且已授权的事情可由父直接做。按难度调整 effort：固定角色锁定等级，自动角色接受显式等级。

官方逐字段优先级：角色文件 > 显式派发参数 > `[agents]` 默认值 > 父值。角色继承已有权限，不授予新权限。完整历史 fork 会继承父身份；路由任务使用无历史 fork 的精简任务包。

Astra 仅在父说明“当前任务非常复杂”及“Sol61 不适合的具体原因”时使用；旧 Astra 接新任务也要重判，“继续”或旧凭据不豁免。官方未暴露接收方身份或理由时，这是流程要求，不能声称强制保护。

实现前明确主线、失败与清理链、范围和验收。子任务只传必要事实、文件与检查。稳定部分尽早独立审查，与无冲突实现并行。父必须阅读实际生产差异、关键调用链和适用测试，发现问题明确返工，并复核修正。子 PASS、绿色测试、任务结束不等于原始目标完成；独立问答不清空历史未完成工作。

直接批量搜索、定向读取，只有大输出才用 Reader。规则和证据未变就复用，续作只传变化。父先推进独立工作，无事可做时正常等待，避免轮询、重复进度和完成清单。无需私有准入工具、HOLD/RELEASE、私有完成检查或反复 Stop 提示。

## 安装更新

需要 Python 3.11+ 及 tomllib。Windows 先验证解释器，再更改文件：

```powershell
$env:CER_PYTHON = 'C:/absolute/path/to/python.exe'
.\cer.ps1 install --scope user --set-subagent-defaults --dry-run
.\cer.ps1 install --scope user --set-subagent-defaults
.\cer.ps1 doctor --source-tree .
```

其他平台：`python3 -B scripts/install.py --scope user --set-subagent-defaults`，先加 `--dry-run` 核查。

只更新清单拥有的内容，先备份，保留用户新增和定制。`--set-subagent-defaults` 只补缺失的子任务默认模型/等级，不改父模型、不覆盖用户已有默认。相同命令用于更新。正常使用 auto；fixed/adaptive 是明确覆盖。旧 full/compat 名称仅保留安装迁移元数据，两者都使用官方流程。

## Hook 的实际边界

可选 PreToolUse Hook 只检查明确暴露的原生派发参数是否有已知无效的直接请求模型/等级。不会查询内部数据库、解密、要求身份握手，也不因身份未知锁死父查询或执行。省略或不透明参数不在可检查范围；没有 Stop Hook。

公共聊天消息不属于子任务准入：明确用户授权、指定收件人和内容、归档行为仍由官方工具处理。Router 不因此允许联系无关聊天、不授权接收方工作或更改其模型权限、不自动解档。Hook 不猜自然语言授权。

未暴露的旧 Astra 复用与理由只能由流程约束，不能宣称绝对无法绕过。注册、信任、运行覆盖、实际流程合规是不同事实。

```powershell
.\cer.ps1 guard install --scope user --boundary dispatch --dry-run
.\cer.ps1 guard install --scope user --boundary dispatch
```

Hook 定义变化后在 `/hooks` 核对并信任；只改 Skill/角色不需要重新信任 Hook。新聊天加载新角色，是否重启必须以实际加载证据判断。

## 迁移、卸载与验证

旧定制宿主仅保留历史施工和恢复信息，不参与正常安装、派发、验收或打包。启动器仅保留 `cer.ps1 host --restore [--dry-run]` 安全恢复自有旧选择；不再选择或启动定制二进制。独立旧 Hook 用已有 guard remove 卸载，不能删其他插件或管理员策略。

```powershell
.\cer.ps1 uninstall --scope user --dry-run
.\cer.ps1 uninstall --scope user
.\cer.ps1 install --scope user --restore 'ACTUAL-BACKUP-PATH' --dry-run
```

卸载保留备份和用户新增，只移除清单拥有的文件与默认配置。实际任务链和全链路 Token、耗时必须实测，不能用字符数、哈希或静态测试冒充。缓存输入是输入的子集，缺失不是零；受管理策略不能关闭全部 Hook 时保留对照缺口。

[安装迁移](docs/INSTALL.md) · [验收](docs/ACCEPTANCE.md) · [测量](docs/BENCHMARKING.md) · [架构](docs/ARCHITECTURE.md) · [Hook 边界](docs/WRITE-GATE.md) · [变更记录](CHANGELOG.md)
