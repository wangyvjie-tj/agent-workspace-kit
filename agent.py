"""Read-only task review for local workspaces. Python 3.10+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

IGNORE = {".git", ".hg", ".svn", "node_modules", ".venv", "__pycache__"}
RULES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "GEMINI.md", ".kimi-code/AGENTS.md",
         ".github/copilot-instructions.md", ".cursorrules"}
LIMIT = 64 * 1024 * 1024


def scope(value):
    value = value.replace("\\", "/")
    if value == ".":
        return value
    if any(x in ("", ".", "..") for x in value.split("/")) or any(
            ch in value for ch in ':*?[]\n\r'):
        raise ValueError("Use a relative path without .. or wildcards, or . for all")
    return value


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024))


def sensitive(name):
    name = name.lower()
    return (name in {".env", "id_rsa", "id_ed25519", "credentials.json", ".npmrc",
                     ".netrc", "auth.json", "server.token", "cookies"}
            or name.startswith(".env.") or name.endswith((".key", ".pem", ".pfx", ".p12")))


def fingerprint(path, info, metadata):
    stamp = (info.st_size, info.st_mtime_ns, info.st_mode)
    if metadata:
        return stamp
    with path.open("rb") as stream:
        current = os.fstat(stream.fileno())
        if not os.path.samestat(info, current) or current.st_nlink != 1:
            raise ValueError("File replaced during scan. Retry with a quiet workspace.")
        digest = hashlib.sha256()
        remaining = info.st_size
        while remaining:
            block = stream.read(min(remaining, 1024 * 256))
            if not block:
                raise ValueError("File truncated during scan.")
            digest.update(block)
            remaining -= len(block)
        end = os.fstat(stream.fileno())
        if (end.st_size, end.st_mtime_ns) != stamp[:2]:
            raise ValueError("File changed during scan. Retry.")
    return digest.digest(), info.st_mode


def scan(root, content=True):
    root = Path(os.path.abspath(root))
    if not root.is_dir() or root == Path(root.anchor) or root == Path.home():
        raise ValueError("Select one project, not a disk root or home directory.")
    for part in [*reversed(root.parents), root]:
        if linked(part.lstat()):
            raise ValueError("Use the real project path, without linked ancestors.")
    result = dict(files={}, skipped=0, ignored=0, sensitive=0, metadata=0, rules=[])
    pending = [root]
    while pending:
        folder = pending.pop()
        for p in folder.iterdir():
            info = p.lstat()
            rel = p.relative_to(root).as_posix()
            if linked(info):
                result["skipped"] += 1
            elif stat.S_ISDIR(info.st_mode):
                if p.name in IGNORE:
                    result["ignored"] += 1
                else:
                    pending.append(p)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                private = sensitive(p.name)
                result["sensitive"] += int(private)
                if rel in RULES:
                    result["rules"].append(rel)
                metadata = private or info.st_size > LIMIT or not content
                result["metadata"] += int(metadata)
                result["files"][rel] = fingerprint(p, info, metadata)
            else:
                result["skipped"] += 1
    result["rules"].sort()
    return result


def summary(state):
    return {**state, "files": len(state["files"])}


def compare(start, end, allowed):
    a, b = start["files"], end["files"]
    changes = []
    for name in sorted(a.keys() | b.keys()):
        if a.get(name) == b.get(name):
            continue
        kind = "added" if name not in a else "deleted" if name not in b else "modified"
        ok = any(x == "." or name == x or name.startswith(x + "/") for x in allowed)
        changes.append(dict(path=name, change=kind, outside=not ok))
    return changes


def display(state):
    print(f"文件 {state['files']}  常见敏感文件名 {state['sensitive']}  "
          f"跳过链接等 {state['skipped']}  忽略目录 {state['ignored']}  "
          f"仅元数据 {state['metadata']}")
    print("发现规则入口", ", ".join(state["rules"]) or "未发现常见入口，建议用 --brief")
    if state["sensitive"]:
        print("请核对凭据是否独立保存，分享前检查文件名。")
    if state["skipped"] or state["ignored"]:
        print("存在未检查范围。")


START = """先核对当前会话实际可用的技能与工具。如有 find-skills，按其说明盘点本地能力；否则使用平台清单，无法查看时说明限制。按执行、辅助、保留分类，不自动安装或运行。再检查已有材料、规则与验收方法。代码任务先看实现和测试，文档任务先看原稿和来源。用一句话说明准备使用的能力、要核对的证据、改进方向和要保留的行为。任务能拆成互不依赖的部分、并行确有收益且平台允许时，主动分派给子代理，无需另等用户提出。按需启动，同一任务各层同时运行的子代理合计最多 128 个，并遵守平台和用户设定的更低上限。子代理沿用原任务的授权和数据边界，避免同时修改同一文件。主代理负责整合与验证，不为提速牺牲质量。无法并行时按顺序完成。执行后报告验证结果与未验证项。"""


def inventory(state):
    skills = []
    evidence = []
    tests = 0
    for name in state["files"]:
        p = Path(name)
        if p.name == "SKILL.md":
            skills.append(p.parent.as_posix())
        if name in {"README.md", "CONTRIBUTING.md", "pyproject.toml", "package.json",
                    "Makefile", "Cargo.toml", "go.mod", "pom.xml", "requirements.txt"}:
            evidence.append(name)
        n = p.name.lower()
        if (n.startswith("test_") or n.endswith(("_test.py", "_test.go", "test.java"))
                or ".test." in n or ".spec." in n or "tests" in p.parts[:-1]):
            tests += 1
    return dict(**summary(state), skills=sorted(skills), evidence=sorted(evidence),
                test_candidates=tests, prompt=START)


def show_start(data):
    print("项目技能目录（未加载）", json.dumps(data["skills"], ensure_ascii=False)
          if data["skills"] else "未发现 SKILL.md")
    print("项目线索", ", ".join(data["evidence"]) or "未发现常见根文件",
          "  候选测试文件", data["test_candidates"])
    display(data)
    print("可复制给助手的开工说明")
    print(START)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--start", action="store_true", help="inventory local skills and test hints")
    mode.add_argument("--brief", action="store_true", help="print a task prompt")
    mode.add_argument("--review", action="store_true", help="compare before and after Enter")
    parser.add_argument("--allow", action="append", type=scope, default=[], metavar="PATH")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if bool(args.allow) != (args.brief or args.review):
        parser.error("Supply --allow PATH only with --brief or --review; use . for all.")
    if args.brief:
        if not args.root.is_dir():
            raise ValueError("Select an existing project.")
        paths = json.dumps(args.allow, ensure_ascii=False)
        brief = (START + "\n以本次选定项目为根目录，仅允许写入以下相对路径及其子项 " + paths +
                 "。点号表示整个项目。先说明计划和预计修改文件，按需读取。"
                 "禁止沿链接写出范围。删除、外发、读取凭据或扩大范围前先询问。"
                 "将这些限制传递给脚本、插件和子任务。完成后列出变动、验证命令和未验证项。")
        print(json.dumps({"brief": brief}, ensure_ascii=False) if args.json else brief)
        return 0
    start = scan(args.root, args.review)
    if args.start:
        data = inventory(start)
        if args.json:
            print(json.dumps(data, ensure_ascii=False))
        else:
            show_start(data)
        return 0
    if not args.review:
        if args.json:
            print(json.dumps(summary(start), ensure_ascii=False))
        else:
            display(summary(start))
        return 0
    print("基线已就绪。现在交给助手执行任务，结束后回此终端按 Enter。", file=sys.stderr)
    if not sys.stdin.readline():
        raise ValueError("Review cancelled: no confirmation.")
    end = scan(args.root)
    changes = compare(start, end, args.allow)
    outside = sum(row["outside"] for row in changes)
    if args.json:
        print(json.dumps(dict(before=summary(start), after=summary(end),
                              changes=changes, outside=outside), ensure_ascii=False))
    else:
        display(summary(end))
        for row in changes:
            print("范围外" if row["outside"] else "范围内", row["change"],
                  json.dumps(row["path"], ensure_ascii=False))
        print(f"观察到 {len(changes)} 项文件变化，其中范围外 {outside} 项。")
        if start["skipped"] or start["ignored"]:
            print("基线中也有未检查范围。")
    return int(outside > 0)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyboardInterrupt) as error:
        print("STOP", type(error).__name__ if isinstance(error, OSError) else str(error),
              file=sys.stderr)
        sys.exit(2)
