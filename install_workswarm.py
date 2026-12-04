#!/usr/bin/env python3
"""把本项目安装为 WorkSwarm 本地专家模板。

模板目录结构（WorkSwarm 约定）：
  <local>/<agent-id>/manifest.json
  <local>/<agent-id>/persona/<agent-id>.md
  <local>/<agent-id>/skills/uav-link-resilience/...

用法：
  python install_workswarm.py --list
  python install_workswarm.py --new
  python install_workswarm.py --target "<模板目录>"
  python install_workswarm.py --target "<模板目录>" --check
"""

import argparse
import json
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = "uav-link-resilience"
LOCAL = Path.home() / ".jiuwenswarm" / "agent" / "workspace" / "plugins" / "agent_templates" / "local"
GLOBAL_SKILLS = Path.home() / ".jiuwenswarm" / "agent" / "workspace" / "skills"
BACKUP_ROOT = ROOT / "backups"


def _manifest_name(path: Path) -> str:
    try:
        return json.loads((path / "manifest.json").read_text(encoding="utf-8")).get("name", "(未命名)")
    except (OSError, ValueError):
        return "(无法读取)"


def list_templates() -> list:
    if not LOCAL.is_dir():
        return []
    return [{"dir": p.name, "name": _manifest_name(p), "path": str(p)}
            for p in sorted(LOCAL.iterdir()) if p.is_dir()]


def _files(target: Path):
    pairs = [(ROOT / "workswarm_template" / "manifest.json", target / "manifest.json"),
             (ROOT / "expert-persona.md", target / "persona" / f"{target.name}.md")]
    source_skill = ROOT / "skills" / SKILL
    for src in source_skill.rglob("*"):
        if src.is_file() and "__pycache__" not in src.parts:
            pairs.append((src, target / "skills" / SKILL / src.relative_to(source_skill)))
    return pairs


def install(target: Path, global_skill: bool = True) -> dict:
    if not target.is_absolute():
        target = (LOCAL / target).resolve()
    if not (target / "manifest.json").exists() and target.exists() and any(target.iterdir()):
        raise ValueError(f"目标目录非空且没有 manifest.json，拒绝覆盖：{target}")
    target.mkdir(parents=True, exist_ok=True)

    backup = None
    if (target / "manifest.json").exists():
        backup = BACKUP_ROOT / f"backup-{target.name}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(target, backup)

    written = []
    for src, dst in _files(target):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        written.append(str(dst))

    global_dir = None
    if global_skill:
        global_dir = GLOBAL_SKILLS / SKILL
        if global_dir.exists():
            gbackup = BACKUP_ROOT / f"backup-skill-{SKILL}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
            gbackup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(global_dir, gbackup)
        for src in (ROOT / "skills" / SKILL).rglob("*"):
            if src.is_file() and "__pycache__" not in src.parts:
                dst = global_dir / src.relative_to(ROOT / "skills" / SKILL)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                written.append(str(dst))

    return {"target": str(target), "backup": str(backup) if backup else None,
            "global_skill": str(global_dir) if global_dir else None,
            "files": written, "restart_required": True}


def check(target: Path) -> dict:
    if not target.is_absolute():
        target = (LOCAL / target).resolve()
    rows = []
    for src, dst in _files(target):
        rows.append({"path": str(dst), "matches": dst.exists() and src.read_bytes() == dst.read_bytes()})
    return {"target": str(target), "all_match": all(r["matches"] for r in rows), "files": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="列出本机已有专家模板")
    parser.add_argument("--new", action="store_true", help="新建一个 agent-<uuid> 模板并安装")
    parser.add_argument("--target", help="已有或新建的模板目录（名称或绝对路径）")
    parser.add_argument("--check", action="store_true", help="只比对，不写入")
    parser.add_argument("--no-global", action="store_true", help="不安装到全局技能目录")
    args = parser.parse_args()

    try:
        if args.list:
            print(json.dumps(list_templates(), ensure_ascii=False, indent=2))
            return 0
        if args.new:
            target = LOCAL / f"agent-{uuid.uuid4()}"
        elif args.target:
            target = Path(args.target)
        else:
            print(json.dumps({"error": "需要 --list、--new 或 --target"}, ensure_ascii=False), file=sys.stderr)
            return 2
        result = check(target) if args.check else install(target, global_skill=not args.no_global)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
