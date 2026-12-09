"""Small deterministic primitives shared by the harness."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ID = re.compile(r"[A-Z0-9][A-Z0-9-]{2,63}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
SHA = re.compile(r"[0-9a-f]{40}")
HEX = re.compile(r"[0-9a-f]{64}")
PHASES = ("FRONTEND", "BACKEND", "INTEGRATION")
DOCS = ("PRODUCT", "DOMAIN", "ARCHITECTURE", "UX", "OPERATIONS", "DECISIONS")
CHECKS = ("repository", "specification", "architecture", "design", "roadmap",
          "chat_github", "opencode_github", "local_toolchain", "local_baseline",
          "ci_baseline", "harness_config")
PROTECTED = ("AGENTS.md", "START-HERE.md", "opencode.json", "opencode.jsonc",
             ".gitignore", ".gitattributes", "harness/", "templates/",
             ".opencode/", ".harness/", "docs/harness/", "docs/project/", "docs/work/evidence/",
             ".github/workflows/", "tests/harness/")


class Block(RuntimeError):
    """Expected, actionable workflow failure."""


def need(condition, message):
    if not condition:
        raise Block(message)


def read(root: Path, relative: str):
    return json.loads((root / relative).read_text(encoding="utf-8-sig"))


def write(root: Path, relative: str, value):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def hash_bytes(data: bytes):
    return hashlib.sha256(data).hexdigest()


def hash_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git(root: Path, *args, timeout=30):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=timeout)
    need(p.returncode == 0, "Git command failed: " + args[0])
    return p.stdout


def names(raw: bytes):
    return sorted({os.fsdecode(x) for x in raw.split(b"\x00") if x})


def head(root: Path):
    value = git(root, "rev-parse", "HEAD").decode("ascii").strip()
    need(SHA.fullmatch(value), "HEAD unavailable")
    return value


def path_matches(path: str, pattern: str):
    return path.startswith(pattern) if pattern.endswith("/") else path == pattern


def sensitive(path: str):
    for part in path.replace("\\", "/").lower().split("/"):
        if part == ".env.example":
            continue
        if (part == ".env" or part.startswith(".env.") or part.endswith((".pem", ".key", ".p12", ".pfx"))
                or part in {"credentials", "secrets", ".ssh", ".aws", ".gnupg"}):
            return True
    return False


def relative_path(value: str, *, prefix=False):
    need(isinstance(value, str) and value and len(value) <= 400, "invalid path")
    value2 = value[:-1] if prefix and value.endswith("/") else value
    parts = value2.split("/")
    need(all(p and p not in (".", "..") and not p.endswith((" ", ".")) and
             not any(ord(c) < 32 or c in '\\:*?"<>|' for c in p)
             and p.split(".")[0].lower() not in {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1,10)), *(f"lpt{i}" for i in range(1,10))}
             for p in parts), "unsafe relative path")
    need(not sensitive(value2), "sensitive path is forbidden")
    return value


def safe_file(root: Path, value: str):
    relative_path(value)
    root = root.resolve()
    path = root / value
    need(path.resolve() == path and not any(p.is_symlink() for p in [path, *path.parents]
         if p != root and root in p.parents), "redirected source path")
    return path


def source_names(root: Path):
    return names(git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z"))


def changed_names(root: Path):
    return sorted(set(names(git(root, "diff", "--no-renames", "--name-only", "-z", "HEAD", "--"))) |
                  set(names(git(root, "ls-files", "--others", "--exclude-standard", "-z"))))


def evidence_path(path: str, packet: str):
    prefix = "docs/work/evidence/" + packet + "/"
    if not path.startswith(prefix):
        return False
    suffix = path[len(prefix):]
    return suffix in {"VERIFY.json", "REVIEW.json"} or bool(re.fullmatch(r"ORIGINAL-[0-9a-f]{32}\.json", suffix))


def fingerprint(root: Path, packet: str, exclude=()):
    """Git-visible exact working candidate; stage does not change identity."""
    need(ID.fullmatch(packet), "invalid packet ID")
    h = hashlib.sha256()
    sha = head(root)
    h.update(b"HH1\0" + sha.encode() + b"\0")
    count = 0
    for name in source_names(root):
        if name.startswith(".harness/.run/") or evidence_path(name, packet):
            continue
        need(not sensitive(name), "sensitive Git-visible path; stop")
        path = safe_file(root, name)
        if any(path_matches(name, p) for p in exclude):
            continue
        h.update(os.fsencode(name) + b"\0")
        if path.is_file():
            executable = bool(path.stat().st_mode & 0o111) if os.name != "nt" else False
            h.update(b"X" if executable else b"F")
            h.update(bytes.fromhex(hash_file(path)))
        elif not path.exists():
            h.update(b"MISSING")
        else:
            raise Block("unsupported Git-visible file type")
        h.update(b"\0")
        count += 1
    return {"head":sha, "digest":h.hexdigest(), "files":count}


def repo_name(url: str):
    value = url.strip().rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    if value.startswith("git@github.com:"):
        value = value[len("git@github.com:"):]
    elif value.startswith("ssh://git@github.com/"):
        value = value[len("ssh://git@github.com/"):]
    elif value.startswith("https://github.com/"):
        value = value[len("https://github.com/"):]
    else:
        raise Block("origin must be a credential-free GitHub URL")
    need(REPO.fullmatch(value), "invalid GitHub origin")
    return value


def profile(root):
    p = read(root, ".harness/project.json")
    need(p.get("schema") == 1 and isinstance(p.get("name"),str) and p["name"].strip(), "project identity incomplete")
    need(REPO.fullmatch(p.get("repository","")), "invalid configured repository")
    need(isinstance(p.get("branch"),str) and p["branch"] and
         not p["branch"].startswith("-") and re.fullmatch(r"[A-Za-z0-9._/-]+",p["branch"]),
         "invalid branch")
    need(p.get("ui") in ("none","web","native") and type(p.get("database")) is bool, "project platform incomplete")
    need(p.get("opencode_major") in (1,2), "unsupported OpenCode configuration")
    need(p.get("publication") in ("AUTO_GIT","PR","OWNER_GATE"), "publication policy missing")
    return p


def check_origin(root, p):
    origin = repo_name(git(root, "remote", "get-url", "origin").decode("utf-8"))
    need(origin.lower() == p["repository"].lower(), "origin is not approved project repository")
    branch = git(root, "symbolic-ref", "--short", "HEAD").decode("utf-8").strip()
    need(branch == p["branch"], "not on approved working branch")
    return origin
