# Operating protocol

## Resolved defaults

Resolve these values from the current task before initialization:

| Value | Default |
|---|---|
| `work_root` | Canonical current Codex working directory |
| `tool_index` | `<work_root>/tool.md` |
| `task_goal` | Current user request; for a bare Inverx start, the generic inventory-and-analysis goal in `SKILL.md` |
| `input_paths` | Existing likely data, samples, source, or project material under `work_root`, excluding control and generated paths |
| `analysis_root` | `<work_root>/分析` |

Do not ask for values already supplied or safely inferred. Ask only when an unresolved choice materially changes scope, risk, or the intended result.

## Default output paths

```text
<work_root>/分析/
├── 00_配置/workspace-config.json
├── 10_源码与脚本/
├── 20_临时文件/
├── 30_构建与编译/
├── 40_中间产物/
├── 50_成品/
├── 60_日志/
└── 完整分析报告.md
```

Custom names are allowed only when every project write remains under `work_root`. Tool-owned data and caches already documented in `<work_root>/tool.md` keep their documented paths and are not project output directories.

## Initializer

Use the verified Python entry from `tool.md`. Pass each discovered input with a separate `--input`. Quote every path.

```powershell
& '<verified-python>' '<skill>\scripts\init_workspace.py' `
  --work-root '<current-work-root>' `
  --input '<current-work-root>\sample.bin' `
  --tool-index '<current-work-root>\tool.md' `
  --task-goal '分析已有资料并生成可恢复报告'
```

If the workspace contains no input material yet, omit `--input`; initialize the report with that fact and wait for data after recording the current state.

Optional overrides: `--analysis-root`, `--temp-dir`, `--source-dir`, `--build-dir`, `--intermediate-dir`, `--output-dir`, `--logs-dir`, and `--report`.

Do not blindly set process environment variables. Prefer the tool-specific launcher and cache policy in `tool.md`. Redirect a task-specific scratch path only when the local policy permits it and the tool behavior is understood.

## Report

Keep these sections current near the top:

```markdown
# 完整分析报告
## 当前状态摘要
## 目标与授权范围
## 路径与目录结构
## 输入资料清单
## 工具选择与环境
## 成品与关键中间产物清单
## 未解决问题与限制
## 新对话继续说明
## 进展日志（只追加）
```

Append one entry per meaningful unit:

```markdown
### STEP-0001 — <ISO 时间> — <标题>
- 目标/当前假设：
- 读取输入：
- 操作与命令：
- 写入/修改文件：
- 可观察结果：
- 证据解释：
- 否定或修正的路线：
- 风险/不确定性：
- 下一步：
```

Put verbose raw output in `logs_dir` and link it from the report. Redact secrets. If the report update fails, stop further analysis until reporting is repaired.

On resume, read the applicable workspace instructions, `tool.md`, configuration, status, inventories, unresolved questions, continuation section, and latest log entries. Verify claimed files exist, then append a resume entry before substantive work.