"""Local agent discovery, managed rules, skill sync and copy-only migration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BEGIN = "<!-- agent-workspace-kit:begin -->"
END = "<!-- agent-workspace-kit:end -->"
ENTRY = {"agent-workspace-kit": "SKILL.md", "find-skills": "FIND.md"}
SKIP = {".git", ".hg", ".svn", "node_modules", ".venv", "__pycache__", ".system"}
SECRET = re.compile(rb"\bsk-[a-zA-Z0-9_-]{28,}|ghp_\w{30}|-----BEGIN [A-Z ]*PRIVATE KEY|"
                    rb"(?i:[\"']?(?:api[_-]?key|password|access_token)[\"']?\s*[:=]\s*[\"'][\w+/.-]{16,})")
CLIENTS = {
    "codex": ("CODEX_HOME", ".codex", "codex|chatgpt"),
    "claude": ("CLAUDE_CONFIG_DIR", ".claude", "claude"),
    "kimi": ("KIMI_CODE_HOME", ".kimi-code", "kimi code|kimi"),
    "opencode": ("OPENCODE_CONFIG_DIR", ".config/opencode", "opencode|opencode-cli"),
    "dsh": ("DSH_HOME", ".dsh", "dsh next|dsh"),
    "gemini": ("GEMINI_CLI_HOME", ".gemini", "gemini"),
    "copilot": ("COPILOT_HOME", ".copilot", "copilot"),
    "cursor": ("CURSOR_CONFIG_DIR", ".cursor", "cursor"),
    "windsurf": ("WINDSURF_HOME", ".windsurf", "windsurf"),
    "cline": ("CLINE_HOME", ".cline", "cline"),
    "openclaw": ("OPENCLAW_HOME", ".openclaw", "openclaw"),
    "qwen": ("QWEN_HOME", ".qwen", "qwen"),
    "zcode": ("ZCODE_HOME", ".zcode", "zcode"),
}
SUPPORTED = {"codex", "claude", "kimi", "opencode", "dsh"}


def system_inventory():
    if os.name != "nt":
        return set(), set(), ""
    script = r"""
    [Console]::OutputEncoding=[Text.Encoding]::UTF8
    $apps=@(Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty DisplayName -ErrorAction SilentlyContinue)
    $apps+=@(Get-StartApps -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)
    @{process=@(Get-Process | Select-Object -ExpandProperty ProcessName);apps=$apps} | ConvertTo-Json -Compress
    """
    try:
        ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        raw = subprocess.check_output([str(ps), "-NoProfile", "-NonInteractive", "-Command", script],
                                      timeout=25, stderr=subprocess.DEVNULL)
        obj = json.loads(raw.decode("utf-8-sig"))
        return ({x.lower() for x in obj["process"]},
                {x.lower() for x in obj["apps"] if x}, "")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return set(), set(), "Windows inventory incomplete"


def paths(name, d):
    d = d.resolve()
    rule = d / ("CLAUDE.md" if name == "claude" else "AGENTS.md")
    skills = d / "skills"
    if name == "codex":
        override = d / "AGENTS.override.md"
        safe(override)
        if override.exists() and override.read_text("utf-8-sig").strip():
            rule = override
    if name == "opencode":
        # Accept a configured workspace only if the two explicit paths agree.
        for conf in (d / "opencode.jsonc", d / "opencode.json"):
            if not conf.is_file() or conf.stat().st_size > 2_000_000:
                continue
            try:
                cfg = json.loads(conf.read_text("utf-8-sig"))
            except ValueError:
                continue
            if not isinstance(cfg, dict):
                continue
            for r in cfg.get("instructions") or []:
                if not isinstance(r, str) or not Path(r).is_absolute():
                    continue
                rp = Path(r)
                sp = rp.parent / ".opencode/skills"
                if (rp.name == "AGENTS.md" and rp.is_file() and sp.is_dir()
                        and sp.as_posix() in (cfg.get("skills") or [])):
                    return rp, sp
    return rule, skills


def copilot_ide(env, code):
    # Locate the optional VS Code shim without running the editor.
    bins = [Path(code).parent] if code and Path(code).is_absolute() else []
    for var, suffix in (("ProgramFiles", "Microsoft VS Code/bin"),
                        ("ProgramFiles(x86)", "Microsoft VS Code/bin"),
                        ("LOCALAPPDATA", "Programs/Microsoft VS Code/bin")):
        if env.get(var) and Path(env[var]).is_absolute():
            bins.append(Path(env[var]) / suffix)
    return any((folder / "copilot-shim/copilot.exe").is_file() for folder in bins)


def discover(env=None, home=None, probe=True):
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    processes, apps, warning = system_inventory() if probe else (set(), set(), "")
    if warning:
        print(warning, file=sys.stderr)
    result = {}
    for name, (var, default, labels) in CLIENTS.items():
        d = Path(env.get(var) or home / default)
        if name == "opencode" and not env.get(var) and env.get("XDG_CONFIG_HOME"):
            d = Path(env["XDG_CONFIG_HOME"]) / "opencode"
        evidence = []
        if d.is_dir():
            evidence.append("config")
        if probe and shutil.which(name):
            evidence.append("PATH")
        if processes.intersection(labels.split("|")):
            evidence.append("running")
        if any(re.fullmatch("(?:" + labels + r")(?:\s+v?\d.*)?", a) for a in apps):
            evidence.append("app")
        if probe and os.name == "nt" and name == "copilot":
            if copilot_ide(env, shutil.which("code")):
                evidence.append("IDE")
        if evidence:
            result[name] = {"evidence": evidence, "config": str(d.resolve()) if d.is_dir() else None}
            if d.is_dir() and name in SUPPORTED:
                try:
                    rule, skills = paths(name, d)
                except (OSError, ValueError) as exc:
                    result[name]["error"] = type(exc).__name__
                    continue
                result[name].update(rule=str(rule), skills=str(skills))
    return result


def safe(p, write=False):
    if not p.is_absolute() or ".." in p.parts or not p.name:
        raise ValueError("Absolute local path required")
    if os.name == "nt" and (len(p.drive) != 2 or (write and p.drive.upper() == "C:")
                            or any(":" in part or part.endswith((" ", ".")) for part in p.parts[1:])):
        raise ValueError("Refusing system drive write or non-local path")
    for part in [*reversed(p.parents), p]:
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError("Linked path refused")
        if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise ValueError("Special file or hard link refused")
    if p.resolve() != p:
        raise ValueError("Unexpected path resolution")


def exclusions(names):
    result = set()
    for name in names:
        key = canonical(name.casefold())
        if (not name.strip() or name.startswith(".") or key in ENTRY
                or any(c in name for c in "\\/:*?[]")):
            raise ValueError("Exclude a top-level skill name, not a path, pattern or managed entry")
        result.add(key)
    return result


def catalog(folder, skip=(), *, source=False):
    safe(folder)
    result = {}
    if not source and not folder.exists():
        return result
    seen = set()
    for item in folder.iterdir():
        if item.name.startswith("."):
            continue
        safe(item)
        if item.is_dir() and (item / "SKILL.md").is_file():
            key = canonical(item.name.casefold())
            seen.add(key)
            if key not in skip:
                safe(item / "SKILL.md")
                result[item.name] = item
    if source and not seen:
        raise ValueError("No skills at source")
    if source and not seen.issuperset(skip):
        raise ValueError("Excluded skill not found at source. Check top-level names.")
    return result


def canonical(name):
    return "skill-creator" if name == "skill-creator-claude" else name


def managed(data):
    block = (BEGIN + "\n" + (HERE / "CORE.md").read_text("utf8").strip() + "\n" + END).encode()
    a, b = BEGIN.encode(), END.encode()
    data.decode("utf-8-sig")
    if a not in data and b not in data:
        return data + (b"\n\n" if data else b"") + block + b"\n"
    if data.count(a) != 1 or data.count(b) != 1 or data.index(a) >= data.index(b):
        raise ValueError("Invalid managed section")
    return data[:data.index(a)] + block + data[data.index(b) + len(b):]


def suspicious(data):
    for match in SECRET.finditer(data):
        if not re.fullmatch(rb'(?i)api_key"\s*:\s*"offline-test-[a-z-]{1,16}', match[0]):
            return True
    return False


def add(changes, dest, content):
    safe(dest, True)
    old = dest.read_bytes() if dest.exists() else None
    if old == content:
        return
    if suspicious(content) or (old and suspicious(old)):
        raise ValueError("Potential credential detected. No backup or copy made for this file.")
    if dest in changes and changes[dest][1] != content:
        raise ValueError("Conflicting plans")
    changes[dest] = old, content


def excluded(p):
    n = p.name.lower()
    return (n in SKIP or n.startswith(".env") or n in {"auth.json", "config.toml", "cookies",
            "credentials.json", ".npmrc", ".netrc", "id_rsa", "id_ed25519", "mcp.json"}
            or n.endswith((".pfx", ".p12", ".key", ".pem", ".token", ".pyc", ".log", ".sqlite")))


def copy_tree(src, dst, changes):
    safe(src)
    if excluded(src):
        return
    if src.is_dir():
        for child in src.iterdir():
            copy_tree(child, dst / child.name, changes)
    elif src.is_file():
        data = src.read_bytes()
        if dst.exists():
            safe(dst, True)
            if dst.read_bytes() != data:
                raise ValueError("Existing file differs; refusing migration overwrite")
        add(changes, dst, data)
    else:
        raise ValueError("Missing source")


def migrate(src, dst, items):
    safe(src)
    safe(dst, True)
    if src == dst or src in dst.parents or dst in src.parents:
        raise ValueError("Source and target must be separate")
    changes = {}
    for item in items:
        p = Path(item)
        if not p.parts or p.anchor or ".." in p.parts or any(excluded(Path(k)) for k in p.parts):
            raise ValueError("Explicit relative data path required")
        copy_tree(src / p, dst / p, changes)
    return changes


def plan(clients, source=None, exclude=()):
    skip = exclusions(exclude)
    pool = catalog(source, skip, source=True) if source else {}
    changes = {}
    for rule, folder in clients.values():
        safe(rule, True)
        safe(folder, True)
        local = catalog(folder, skip) if pool else {}
        names = {canonical(k) for k in local}
        add(changes, rule, managed(rule.read_bytes() if rule.exists() else b""))
        for k, src in pool.items():
            if canonical(k) not in names and k not in ENTRY:
                copy_tree(src, folder / k, changes)
        for name, template in ENTRY.items():
            add(changes, folder / name / "SKILL.md", (HERE / template).read_bytes())
    return changes


def refresh_block(source, target, key):
    """Copy one named rule block while preserving the surrounding client rules."""
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", key):
        raise ValueError("Invalid rule block name")
    def sections(data):
        data.decode("utf-8-sig")
        spans = {}
        active = None
        for marker in re.finditer(rb"<!-- ([\w-]+):(begin|end) -->", data):
            name, side = marker.groups()
            if side == b"begin":
                if active is not None or name in spans:
                    raise ValueError("Nested or duplicate rule block")
                active = name
                start = marker.start()
            else:
                if name != active:
                    raise ValueError("Unmatched rule block end")
                spans[name] = (start, marker.end())
                active = None
        if active is not None:
            raise ValueError("Unclosed rule block")
        return spans

    name = key.encode()
    source_spans = sections(source)
    if name not in source_spans:
        raise ValueError("Missing source rule block")
    i, j = source_spans[name]
    block = source[i:j]
    target_spans = sections(target)
    if name not in target_spans:
        return target + (b"\n\n" if target else b"") + block + b"\n"
    i, j = target_spans[name]
    return target[:i] + block + target[j:]


def refresh(clients, source, source_rule, names, blocks):
    """Refresh only explicitly selected, existing entries. No bundled templates."""
    if not names and not blocks:
        raise ValueError("Specify --skill or --block")
    changes = {}
    if blocks:
        safe(source_rule)
        rules = source_rule.read_bytes()
    for rule, folder in clients.values():
        if names and source == folder:
            raise ValueError("Source and target skills must differ")
        for name in names:
            if not re.fullmatch(r"[\w-][\w.-]*", name) or name.endswith("."):
                raise ValueError("Expected a single top-level skill name")
            src, dst = (root / name / "SKILL.md" for root in (source, folder))
            safe(src)
            safe(dst, True)
            if not src.is_file() or not dst.is_file():
                raise ValueError("Refresh requires an existing skill on both sides")
            data = src.read_bytes()
            if not data.decode("utf-8-sig").strip():
                raise ValueError("Refusing empty skill")
            add(changes, dst, data)
        if blocks:
            safe(rule, True)
            if rule == source_rule:
                raise ValueError("Source and target rules must differ")
            data = rule.read_bytes() if rule.exists() else b""
            for key in blocks:
                data = refresh_block(rules, data, key)
            add(changes, rule, data)
    return changes


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace(dest, data):
    safe(dest, True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    safe(dest, True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()


def apply(changes, backup):
    if not changes:
        return
    safe(backup, True)
    if backup.exists():
        raise ValueError("Backup path must be new")
    records = []
    for p, (old, new) in changes.items():
        safe(p, True)
        if (p.read_bytes() if p.exists() else None) != old:
            raise ValueError("Destination changed during preview")
        records.append(dict(file=str(p), before=digest(old) if old is not None else None,
                            after=digest(new)))
    backup.mkdir(parents=True)
    for i, (old, new) in enumerate(changes.values()):
        if old is not None:
            f = backup / str(i)
            f.write_bytes(old)
            if f.read_bytes() != old:
                raise ValueError("Backup verification failed")
    (backup / "manifest.json").write_text(json.dumps(records, ensure_ascii=False), "utf8")
    for p, (old, new) in changes.items():
        if old is None:
            p.parent.mkdir(parents=True, exist_ok=True)
            safe(p, True)
            with p.open("xb") as f:
                f.write(new)
        else:
            safe(p, True)
            if p.read_bytes() != old:
                raise ValueError("Destination changed during apply")
            replace(p, new)
        if p.read_bytes() != new:
            raise ValueError("Post-write verification failed")


def verify_manifest(backup):
    safe(backup / "manifest.json")
    records = json.loads((backup / "manifest.json").read_text("utf8"))
    for i, rec in enumerate(records):
        p = Path(rec["file"])
        safe(p)
        if digest(p.read_bytes()) != rec["after"]:
            raise ValueError("Changed file since sync")
        if rec["before"] is not None:
            safe(backup / str(i))
            if digest((backup / str(i)).read_bytes()) != rec["before"]:
                raise ValueError("Backup checksum mismatch")
    return len(records)


def doctor(clients, source=None, exclude=()):
    skip = exclusions(exclude)
    pool = {canonical(k) for k in catalog(source, skip, source=True)} if source else set()
    report = {}
    for name, (rule, folder) in clients.items():
        try:
            safe(rule)
            skills = catalog(folder, skip)
            names = {canonical(k) for k in skills}
            core = rule.is_file() and managed(rule.read_bytes()) == rule.read_bytes()
            entries = all(k in skills and (skills[k] / "SKILL.md").read_bytes()
                          == (HERE / f).read_bytes() for k, f in ENTRY.items())
            report[name] = dict(count=len(skills),
                                has_rule=rule.is_file(),
                                os_write_hint=all(os.access(p, os.W_OK) for p in
                                                  (folder, rule if rule.exists() else rule.parent)),
                                top_level_names=sorted(skills) if source is None else None,
                                common_rules=core, entry_skills=entries,
                                missing=sorted(pool - names), extra=sorted(names - pool) if source else [],
                                writable_policy="blocked" if folder.drive.upper() == "C:" or
                                rule.drive.upper() == "C:" else "eligible")
        except (ValueError, OSError) as e:
            report[name] = {"error": type(e).__name__}
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("discover")
    for name in ("doctor", "verify", "sync", "refresh", "init", "migrate"):
        cmd = commands.add_parser(name)
        if name == "refresh":
            cmd.add_argument("--source", choices=sorted(SUPPORTED), required=True)
            cmd.add_argument("--targets", nargs="+", choices=sorted(SUPPORTED), required=True)
            cmd.add_argument("--skill", action="append", default=[], metavar="NAME",
                             help="refresh an existing SKILL.md by exact folder name (repeatable)")
            cmd.add_argument("--block", action="append", default=[], metavar="KEY",
                             help="copy only a named rule block (repeatable)")
        if name in ("doctor", "verify", "sync"):
            cmd.add_argument("--targets", nargs="+", choices=sorted(SUPPORTED),
                             required=name == "sync")
            cmd.add_argument("--source", choices=sorted(SUPPORTED),
                             help="also compare or copy missing skills from this client")
            cmd.add_argument("--exclude-skill", action="append", default=[], metavar="NAME",
                             help="omit a top-level skill from checks and sync (repeatable)")
        if name == "verify":
            cmd.add_argument("--manifest", type=Path)
            cmd.add_argument("--manifest-only", type=Path, help="verify file hashes without client discovery")
            cmd.add_argument("--running", action="store_true",
                             help="also require matching process names on Windows")
        if name in ("sync", "refresh", "migrate", "init"):
            cmd.add_argument("--apply", action="store_true")
        if name in ("sync", "refresh", "migrate"):
            cmd.add_argument("--backup", type=Path)
        if name == "init":
            cmd.add_argument("root", type=Path)
        if name == "migrate":
            cmd.add_argument("src", type=Path)
            cmd.add_argument("dst", type=Path)
            cmd.add_argument("--include", nargs="+", required=True)
    args = cli.parse_args()
    if args.action == "verify" and args.manifest_only:
        if args.manifest or args.targets or args.source or args.running or args.exclude_skill:
            cli.error("--manifest-only cannot be combined with other checks")
        print("Verified manifest entries", verify_manifest(args.manifest_only))
        return 0
    if args.action == "init":
        import runpy
        kit = runpy.run_path(str(HERE / "kit.py"))
        kit["setup"](args.root, args.apply)
        return int(args.apply and not kit["audit"](args.root))
    if args.action == "migrate":
        protected = [args.src, args.dst]
        changes = migrate(args.src, args.dst, args.include)
    else:
        found = discover()
        if args.action == "discover":
            print(json.dumps(found, ensure_ascii=False, indent=2))
            return 0
        if any(v.get("error") and (not args.targets or k in args.targets)
               for k, v in found.items()):
            raise ValueError("Cannot resolve requested rules safely. Check discover output.")
        clients = {k: (Path(v["rule"]), Path(v["skills"])) for k, v in found.items()
                   if "rule" in v and (not args.targets or k in args.targets)}
        if not clients or set(args.targets or []) - clients.keys():
            raise ValueError("Missing requested client configuration")
        source = None
        if args.source:
            if "skills" not in found.get(args.source, {}):
                raise ValueError("Missing source configuration")
            source = Path(found[args.source]["skills"])
        if args.action in ("doctor", "verify"):
            report = doctor(clients, source, args.exclude_skill)
            for name, status in report.items():
                status["process_seen"] = "running" in found[name]["evidence"]
                if args.action == "verify":
                    status.pop("top_level_names", None)
                    status.pop("extra", None)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if args.action == "verify":
                if args.running and not all(r["process_seen"] for r in report.values()):
                    return 1
                if args.manifest:
                    print("Verified manifest entries", verify_manifest(args.manifest))
                return int(any(not (r.get("common_rules") and r.get("entry_skills"))
                               or r.get("missing") for r in report.values()))
            return 0
        for name, pair in clients.items():
            print(name, *pair, flush=True)
        print("Source", source or "built-in rules and entry skills only", flush=True)
        protected = [folder for _, folder in clients.values()]
        if source:
            protected.append(source)
        if args.action == "refresh":
            source_rule = Path(found[args.source]["rule"])
            protected.extend([source_rule.parent, *(rule.parent for rule, _ in clients.values())])
            changes = refresh(clients, source, source_rule, args.skill, args.block)
        else:
            changes = plan(clients, source, args.exclude_skill)
    if args.action == "sync":
        for name, (rule, folder) in clients.items():
            print(name, "new skills", sorted({p.relative_to(folder).parts[0] for p, (old, _) in changes.items()
                if old is None and p.is_relative_to(folder) and p.name == "SKILL.md"
                and len(p.relative_to(folder).parts) == 2}))
    print("Files", len(changes), "overwrites", sum(old is not None for old, _ in changes.values()),
          "bytes", sum(len(new) for old, new in changes.values()), flush=True)
    for p, (old, new) in changes.items():
        if old is not None:
            print("UPDATE", p)
    if args.apply and changes:
        if not args.backup:
            raise ValueError("--backup NEW_PATH required")
        if any(d == args.backup or d in args.backup.parents or args.backup in d.parents
               for d in protected):
            raise ValueError("Keep backups outside managed directories")
        apply(changes, args.backup)
        print("Verified writes", len(changes))
    else:
        print("No writes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    try:
        sys.exit(main())
    except (ValueError, OSError) as err:
        sys.exit("STOP " + str(err))
