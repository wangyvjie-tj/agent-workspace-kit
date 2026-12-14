"""Windows agent workspace starter. Python 3.12+."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys

DIRS = ("projects", "outputs", "conversations", "inbox", "tmp", "memory",
        "backups", "runtime", "runtime/profile", "runtime/cache",
        "runtime/roaming", "runtime/local", ".kimi-code")
RULES = ("AGENTS.md", "CLAUDE.md", ".kimi-code/AGENTS.md")
MARK = ".agent-workspace-v1"


def validate(path):
    if (os.name != "nt" or not path.is_absolute() or len(path.drive) != 2
            or path.drive.upper() == "C:" or path == Path(path.anchor)
            or not Path(path.anchor).is_dir()):
        raise ValueError("Choose an absolute subdirectory on a non-C local drive")
    for part in path.parts[1:]:
        if (part.endswith((" ", ".")) or any(c in part for c in ':*?"<>|')
                or (os.path.isreserved(part) if hasattr(os.path, "isreserved") else Path(part).is_reserved())):
            raise ValueError("Invalid path component")
    for item in [*reversed(path.parents), path]:
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Refusing reparse point: {item}")
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise ValueError(f"Refusing hard link: {item}")
    if path.resolve() != path:
        raise ValueError("Unexpected resolved path")


def check(root):
    validate(root)
    for name in (*DIRS, *RULES, MARK):
        validate(root / name)
    if root.exists():
        if not root.is_dir():
            raise ValueError("Root must be a directory")
        if any(root.iterdir()) and not (root / MARK).is_file():
            raise ValueError("Use a new directory. Existing workspace is unmanaged.")
    for name in DIRS:
        if (root / name).exists() and not (root / name).is_dir():
            raise ValueError(f"Expected directory: {name}")
    for name in RULES:
        if (root / name).exists() and not (root / name).is_file():
            raise ValueError(f"Expected rule file: {name}")


def setup(root, apply):
    check(root)
    template = Path(__file__).with_name("RULES.md").read_text(encoding="utf8")
    if not apply:
        for name in (MARK, *DIRS, *RULES):
            print("KEEP" if (root / name).exists() else "CREATE", root / name)
        return
    root.mkdir(parents=True, exist_ok=True)
    if not (root / MARK).exists():
        (root / MARK).touch(exist_ok=False)
    for name in DIRS:
        (root / name).mkdir(exist_ok=True)
    for name in RULES:
        dest = root / name
        if not dest.exists():
            with dest.open("x", encoding="utf8") as f:
                f.write(template.replace("{{ROOT}}", str(root)))


def audit(root):
    check(root)
    missing = [x for x in DIRS if not (root / x).is_dir()]
    missing.extend(x for x in (*RULES, MARK) if not (root / x).is_file())
    print("MISSING " + ", ".join(missing) if missing else "PASS workspace layout")
    return not missing


def launch(root, exe):
    if not audit(root):
        raise ValueError("Incomplete layout")
    if not exe.is_absolute() or exe.name.lower() != "kimi code.exe" or not exe.is_file():
        raise ValueError("Supply the absolute path to the trusted Kimi Code.exe")
    env = os.environ.copy()
    for key, name in {"KIMI_CODE_HOME": ".kimi-code", "KIMI_HOME": ".kimi-code",
                      "KIMI_CODE_OPEN_IN_DIR": "projects", "TEMP": "tmp", "TMP": "tmp",
                      "TMPDIR": "tmp", "APPDATA": "runtime/roaming",
                      "LOCALAPPDATA": "runtime/local", "XDG_CACHE_HOME": "runtime/cache",
                      "HOME": "."}.items():
        env[key] = str(root / name)
    subprocess.Popen([str(exe), "--user-data-dir=" + str(root / "runtime/profile"),
                      "--disk-cache-dir=" + str(root / "runtime/cache")],
                     env=env, cwd=root / "projects")
    print("Launch requested. Verify the running process and new files.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--audit", action="store_true")
    modes.add_argument("--kimi", type=Path, metavar="EXE")
    a = cli.parse_args()
    if a.audit:
        return 0 if audit(a.root) else 1
    if a.kimi:
        launch(a.root, a.kimi)
    else:
        setup(a.root, a.apply)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as e:
        sys.exit(f"STOP: {e}")
