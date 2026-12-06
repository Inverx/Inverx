#!/usr/bin/env python3
"""Validate containment and initialize a traceable analysis workspace."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path


class GuardError(RuntimeError):
    pass


def canon(path: Path, *, exists: bool = False) -> Path:
    try:
        return path.expanduser().resolve(strict=exists)
    except (OSError, RuntimeError) as exc:
        raise GuardError(f"无法解析路径 {path}: {exc}") from exc


def contained(path: Path, root: Path) -> bool:
    try:
        common = os.path.commonpath(
            (os.path.normcase(str(path)), os.path.normcase(str(root)))
        )
    except ValueError:
        return False
    return common == os.path.normcase(str(root))


def same_or_parent(parent: Path, child: Path) -> bool:
    return parent == child or contained(child, parent)


def read_path(raw: str, root: Path, label: str) -> Path:
    path = Path(raw).expanduser()
    path = path if path.is_absolute() else root / path
    path = canon(path, exists=True)
    if not os.access(path, os.R_OK):
        raise GuardError(f"{label} 不可读: {path}")
    return path


def write_path(raw: str | None, default: Path, root: Path, label: str) -> Path:
    path = Path(raw).expanduser() if raw else default
    path = path if path.is_absolute() else root / path
    path = canon(path)
    if path == root or not contained(path, root):
        raise GuardError(f"{label} 越出或覆盖工作目录根，已拒绝: {path}")
    return path


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="初始化受控、可追溯的分析工作区")
    parser.add_argument("--work-root", required=True)
    parser.add_argument("--input", action="append", dest="inputs", default=[])
    parser.add_argument(
        "--task-goal",
        default=(
            "清点并分析工作目录中的已有资料，建立可恢复的工作状态，"
            "并推进到首个有证据支持的下一步。"
        ),
    )
    parser.add_argument("--tool-index")
    parser.add_argument("--analysis-root")
    parser.add_argument("--temp-dir")
    parser.add_argument("--source-dir")
    parser.add_argument("--build-dir")
    parser.add_argument("--intermediate-dir")
    parser.add_argument("--output-dir")
    parser.add_argument("--logs-dir")
    parser.add_argument("--report")
    return parser.parse_args()


def make_config(args: argparse.Namespace) -> dict[str, object]:
    raw_root = Path(args.work_root).expanduser()
    if not raw_root.is_absolute():
        raise GuardError("work_root 必须是绝对路径")
    root = canon(raw_root, exists=True)
    if not root.is_dir() or not os.access(root, os.W_OK):
        raise GuardError(f"work_root 不是可写目录: {root}")
    if not args.task_goal.strip():
        raise GuardError("task_goal 不能为空")

    inputs = [read_path(item, root, "input_path") for item in args.inputs]
    expected_tool = canon(root / "tool.md", exists=True)
    if not contained(expected_tool, root):
        raise GuardError(f"当前工作目录中的 tool.md 指向目录外，已拒绝: {expected_tool}")
    tool = read_path(args.tool_index or str(expected_tool), root, "tool_index")
    if not tool.is_file():
        raise GuardError(f"tool_index 不是文件: {tool}")
    if tool != expected_tool:
        raise GuardError(f"tool_index 必须是当前工作目录中的 tool.md: {expected_tool}")

    analysis = write_path(args.analysis_root, root / "分析", root, "analysis_root")
    paths = {
        "analysis_root": analysis,
        "config_dir": write_path(None, analysis / "00_配置", root, "config_dir"),
        "source_dir": write_path(args.source_dir, analysis / "10_源码与脚本", root, "source_dir"),
        "temp_dir": write_path(args.temp_dir, analysis / "20_临时文件", root, "temp_dir"),
        "build_dir": write_path(args.build_dir, analysis / "30_构建与编译", root, "build_dir"),
        "intermediate_dir": write_path(
            args.intermediate_dir, analysis / "40_中间产物", root, "intermediate_dir"
        ),
        "output_dir": write_path(args.output_dir, analysis / "50_成品", root, "output_dir"),
        "logs_dir": write_path(args.logs_dir, analysis / "60_日志", root, "logs_dir"),
        "report_path": write_path(args.report, analysis / "完整分析报告.md", root, "report_path"),
    }
    if paths["report_path"].exists() and paths["report_path"].is_dir():
        raise GuardError(f"report_path 不能是目录: {paths['report_path']}")

    directory_paths = {
        paths[key]
        for key in (
            "analysis_root", "config_dir", "source_dir", "temp_dir",
            "build_dir", "intermediate_dir", "output_dir", "logs_dir",
        )
    }
    config_path = paths["config_dir"] / "workspace-config.json"
    report_path = paths["report_path"]
    config_blocks_directory = any(
        same_or_parent(config_path, directory) for directory in directory_paths
    )
    report_blocks_directory = any(
        same_or_parent(report_path, directory) for directory in directory_paths
    )
    file_paths_overlap = (
        same_or_parent(config_path, report_path)
        or same_or_parent(report_path, config_path)
    )
    if config_blocks_directory or report_blocks_directory or file_paths_overlap:
        raise GuardError("配置文件、报告或目录路径互相冲突，已拒绝。")

    return {
        "schema_version": 1,
        "work_root": str(root),
        "input_paths": [str(item) for item in inputs],
        "tool_index": str(tool),
        **{key: str(value) for key, value in paths.items()},
        "task_goal": args.task_goal.strip(),
    }


def atomic_write(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def initial_report(config: dict[str, object], now: str) -> str:
    input_lines = "\n".join(f"- `{item}`" for item in config["input_paths"])
    if not input_lines:
        input_lines = "- 暂无；等待用户提供或指定资料。"
    keys = (
        "work_root", "tool_index", "analysis_root", "source_dir", "temp_dir",
        "build_dir", "intermediate_dir", "output_dir", "logs_dir", "report_path",
    )
    path_lines = "\n".join(f"- {key}: `{config[key]}`" for key in keys)
    return f"""# 完整分析报告

## 当前状态摘要
- 状态：进行中
- 当前阶段：初始化完成
- 最近完成：工具索引路径、输入路径、输出边界校验和目录创建
- 下一步：清点输入资料并记录本次工具选择
- 阻塞项：无
- 最后更新：{now}

## 目标与授权范围
{config['task_goal']}

## 路径与目录结构
{path_lines}

## 输入资料清单
{input_lines}

## 工具选择与环境
- 工具索引：`{config['tool_index']}`
- 执行智能体已按技能要求在初始化前读取该文件；具体工具选择待随任务进展补充。

## 成品与关键中间产物清单
- 暂无。

## 未解决问题与限制
- 宿主应用文件、系统日志、遥测、崩溃转储和对话附件不受本规则完全控制。

## 新对话继续说明
读取 `00_配置/workspace-config.json` 和本报告，核验路径后从“下一步”继续。

## 进展日志（只追加）

### STEP-0001 — {now} — 初始化受控分析工作区
- 目标/当前假设：所有生成性写入均可限制在工作目录内。
- 读取输入：工具索引已由执行智能体读取；脚本仅校验输入路径存在性和可读性，尚未分析输入内容。
- 操作与命令：运行 `init_workspace.py`；执行智能体应补录完整命令。
- 写入/修改文件：目录树、配置文件和本报告。
- 可观察结果：初始化成功。
- 证据解释：所有写入路径通过规范化包含关系校验。
- 否定或修正的路线：无。
- 风险/不确定性：第三方工具的外部写入行为仍需逐项核验。
- 下一步：清点输入资料并记录本次工具选择。
"""


def initialize(config: dict[str, object]) -> dict[str, str]:
    directory_keys = (
        "config_dir", "source_dir", "temp_dir", "build_dir",
        "intermediate_dir", "output_dir", "logs_dir",
    )
    config_path = Path(str(config["config_dir"])) / "workspace-config.json"
    report_path = Path(str(config["report_path"]))
    if report_path.exists() and not config_path.exists():
        raise GuardError("报告已存在但缺少配置文件；为避免误接续，已停止。")

    if config_path.exists():
        existing = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            raise GuardError("现有配置不是 JSON 对象；为避免误覆盖，已停止。")
        existing.pop("initialized_at", None)
        if existing != config:
            raise GuardError("现有配置与本次配置冲突，不会覆盖。")
        config_status = "unchanged"
    else:
        config_status = "created"

    report_status = "unchanged" if report_path.exists() else "created"

    for key in directory_keys:
        Path(str(config[key])).mkdir(parents=True, exist_ok=True)

    if config_status == "created":
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        saved = {**config, "initialized_at": now}
        atomic_write(config_path, json.dumps(saved, ensure_ascii=False, indent=2) + "\n")

    if report_status == "created":
        report_path.parent.mkdir(parents=True, exist_ok=True)
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        atomic_write(report_path, initial_report(config, now))

    return {
        "status": "ok",
        "write_root": str(config["work_root"]),
        "config": str(config_path),
        "config_status": config_status,
        "report": str(report_path),
        "report_status": report_status,
    }


def main() -> int:
    try:
        result = initialize(make_config(arguments()))
    except (GuardError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())