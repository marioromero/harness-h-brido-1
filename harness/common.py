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
             ".gitignore", ".gitattributes", ".harness-base", "harness/", "templates/",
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
    path = safe_file(root,relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = safe_file(root,relative+".tmp")
    # Evidence hashes must match the committed LF JSON on Windows and Linux.
    tmp.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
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


def redact(raw):
    text=raw.decode("utf-8","replace") if isinstance(raw,bytes) else str(raw)
    # Preserve assertion messages such as "token: expected ..."; redact actual assignments.
    text=re.sub(r"(?m)\b([A-Z_]*(?:PASSWORD|SECRET|TOKEN|CREDENTIAL|API_KEY|PRIVATE_KEY)[A-Z_]*)[ \t]*=[ \t]*[^\r\n]+",
                r"\1=[redacted]",text)
    text=re.sub(r"(?i)\bBearer[ \t]+[A-Za-z0-9._~+/\-=]+","Bearer [redacted]",text)
    text=re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16})\b","[redacted]",text)
    text=re.sub(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----","[redacted]",text)
    return re.sub(r"(https?://)[^/\s@]+@",r"\1[redacted]@",text)


def diagnostic(raw, limit=300):
    return " ".join(redact(raw).split())[:limit]


def supported_opencode(root):
    versions=read(root,"templates/opencode-versions.json")
    need(isinstance(versions,dict) and versions and
         all(str(k).isdigit() and isinstance(v,str) and re.fullmatch(r"opencode-[A-Za-z0-9_-]+\.json",v)
             for k,v in versions.items()),"invalid OpenCode configuration catalog")
    return versions


class ResourceLimit(Block):
    """A local process limit cannot establish product failure or remote state."""


def run_command(command, *, read_only=False, **kwargs):
    import errno
    import time

    for delay in (1, 3, None):
        try:
            proc = subprocess.run(command, **kwargs)
        except OSError as exc:
            if exc.errno != errno.EAGAIN:
                raise
        else:
            if not proc.returncode or not re.search(
                rb"\bEAGAIN\b|pthread_create|resource temporarily unavailable|failed to create new OS thread",
                proc.stderr or b"", re.I
            ):
                return proc
        if not read_only or delay is None:
            raise ResourceLimit("RESOURCE_LIMIT: preserve work, check live relay and remote effects, then recover before resuming")
        time.sleep(delay)


def git(root: Path, *args, timeout=30):
    safe = args[0] in {"rev-parse","status","ls-remote","ls-files","cat-file","merge-base","rev-list"}
    p = run_command(["git", "-C", str(root), *args], read_only=safe,
                    capture_output=True, timeout=timeout)
    need(p.returncode == 0, "Git command failed: " + args[0] + (" — " + diagnostic(p.stderr) if p.stderr else ""))
    return p.stdout



def development_root(root):
    """Honor the local checkout binding shared by linked worktrees."""
    if root is None or not (root / ".git").exists():
        return  # origin validation remains mandatory for repository writes
    result=run_command(["git","-C",str(root),"config","--local","--get-all","harness.devRoot"],read_only=True,
                          capture_output=True,timeout=15)
    if result.returncode==1 and not result.stdout:
        return  # pre-existing installations without a binding
    paths=os.fsdecode(result.stdout).splitlines()
    need(result.returncode==0 and len(paths)==1 and Path(paths[0]).is_absolute()
         and root.resolve()==Path(paths[0]).resolve(),
         "CHECKOUT_BLOCKED: use the registered development root; preserve this worktree")

def names(raw: bytes):
    return sorted({os.fsdecode(x) for x in raw.split(b"\x00") if x})


def head(root: Path):
    value = git(root, "rev-parse", "HEAD").decode("ascii").strip()
    need(SHA.fullmatch(value), "HEAD unavailable")
    return value


def path_matches(path: str, pattern: str):
    return path.startswith(pattern) if pattern.endswith("/") else path == pattern


def sensitive(path: str):
    name=path.replace("\\","/").lower().split("/")[-1]
    if name.startswith("scr.env") or name.endswith((".pem",".p12",".pfx")):
        return name!="scr.env.example"
    if name.endswith((".example",".sample",".template")):
        return False
    return name==".env" or name.startswith(".env.") or name in ("id_rsa","id_ed25519")


def relative_path(value: str, *, prefix=False):
    need(isinstance(value, str) and value and len(value) <= 400, "invalid path")
    value2 = value[:-1] if prefix and value.endswith("/") else value
    parts = value2.split("/")
    need(all(p and p not in (".", "..") and not p.endswith((" ", ".")) and
             not any(ord(c) < 32 or c in '\\:*?"<>|' for c in p)
             and p.lower()!=".git"
             for p in parts), "unsafe relative path")
    need(not sensitive(value2),"sensitive path blocked")
    return value


def safe_file(root: Path, value: str):
    relative_path(value)
    root = root.resolve()
    path = root / value
    need(path.resolve() == path and not any(p.is_symlink() for p in [path, *path.parents]
         if p != root and root in p.parents), "redirected source path")
    return path


def source_names(root: Path):
    # HEAD retains deleted paths even after staging; identity is independent of index placement.
    return sorted(set(names(git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z"))) |
                  set(names(git(root,"ls-tree","-r","--name-only","-z","HEAD"))))


def changed_names(root: Path):
    return sorted(set(names(git(root, "diff", "--no-renames", "--name-only", "-z", "HEAD", "--"))) |
                  set(names(git(root, "ls-files", "--others", "--exclude-standard", "-z"))))


def index_entries(root):
    """Read canonical Git index entries (mode/blob), reject conflicted paths."""
    result = {}
    for record in git(root,"ls-files","--stage","-z").split(b"\x00"):
        if not record:
            continue
        meta,sep,name=record.partition(b"\t")
        need(sep,"invalid Git index record")
        mode,blob,stage=meta.decode("ascii").split()
        need(stage=="0" and mode in ("100644","100755","120000","160000"),"conflicted or unsupported Git index file")
        result[os.fsdecode(name)]={"mode":mode,"blob":blob}
    return result


def effective_mode(path,entry):
    # On Windows the Git index, not NTFS permission bits, carries executable mode.
    if os.name=="nt":
        return entry["mode"] if entry else "100644"
    return "100755" if path.stat().st_mode & 0o111 else "100644"


def visible_entry(root,name,entry):
    """Represent Git links without following them; submodule pointer only."""
    relative_path(name)
    root=root.resolve()
    path=root/name
    # Ancestors must be within the repo. A final symlink is itself source.
    need(path.parent.resolve()==path.parent,"redirected ancestor path")
    if path.is_symlink():
        data=os.fsencode(os.readlink(path))
        return path,"120000",data
    if entry and entry["mode"]=="120000" and path.is_file():
        # Windows checkout with core.symlinks=false uses a plain link-target file.
        return path,"120000",path.read_bytes()
    if entry and entry["mode"]=="160000" and path.is_dir():
        if not any(path.iterdir()):
            return path,"160000",entry["blob"].encode("ascii")
        need((path/".git").exists(),"uninitialized nonempty submodule")
        need(not git(path,"status","--porcelain","--untracked-files=all").strip(),"submodule has uncommitted work; resolve it separately")
        return path,"160000",head(path).encode("ascii")
    if path.is_file():
        return path,effective_mode(path,entry),None
    need(not path.exists(),"unsupported Git-visible directory: "+name)
    return path,None,None


def changed_blobs(root,manifest):
    """Record the canonical blobs Git would commit, only for changed paths."""
    index=index_entries(root)
    result={}
    for name in manifest:
        path,mode,data=visible_entry(root,name,index.get(name))
        if mode is None:
            result[name]=None
            continue
        if mode=="160000":
            blob=data.decode("ascii")
        elif mode=="120000":
            proc=subprocess.run(["git","-C",str(root),"hash-object","--stdin"],input=data,capture_output=True,check=True)
            blob=proc.stdout.decode().strip()
        else:
            blob=git(root,"hash-object","--path="+name,"--",name).decode("ascii").strip()
        need(re.fullmatch(r"[0-9a-f]{40,64}",blob),"invalid Git blob")
        result[name]={"mode":mode,"blob":blob}
    return result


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
    index=index_entries(root)
    for name in source_names(root):
        need(not sensitive(name),"credential path in Git; stop and rotate")
        if name.startswith(".harness/.run/") or evidence_path(name, packet):
            continue
        if any(path_matches(name, p) for p in exclude):
            continue
        path,mode,data=visible_entry(root,name,index.get(name))
        h.update(os.fsencode(name) + b"\0")
        if mode is None:
            h.update(b"MISSING")
        else:
            h.update(mode.encode("ascii"))
            h.update(bytes.fromhex(hash_bytes(data) if data is not None else hash_file(path)))
        h.update(b"\0")
        count += 1
    return {"head":sha, "digest":h.hexdigest(), "files":count}


def repo_name(url: str, aliases=()):
    value = url.strip().rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    # SSH aliases are legitimate (multiple GitHub accounts). Verify actual
    # alias host separately at the project boundary, not by weakening HTTPS.
    ssh=re.fullmatch(r"(?:git@([A-Za-z0-9_.-]+):|ssh://git@([A-Za-z0-9_.-]+)(?::[0-9]+)?/)(.+)",value)
    if ssh:
        host=ssh.group(1) or ssh.group(2)
        need(host in ("github.com","ssh.github.com") or host in aliases,
             "SSH alias must be observed during onboarding and recorded in github_ssh_aliases")
        value=ssh.group(3)
    else:
        match=re.fullmatch(r"https://(?:[A-Za-z0-9_.-]+@)?github\.com/(.+)",value)
        need(match,"origin must be a GitHub HTTPS or SSH URL")
        value=match.group(1)
    need(REPO.fullmatch(value), "invalid GitHub origin")
    return value


def template_repository(root):
    marker=root/".harness-base"
    if not marker.is_file():
        return None
    value=read(root,".harness-base")
    need(value.get("kind")=="TEMPLATE" and REPO.fullmatch(value.get("repository","")),"invalid base marker")
    return value["repository"]


def profile(root):
    p = read(root, ".harness/project.json")
    need(p.get("schema") in (1,2) and isinstance(p.get("name"),str) and p["name"].strip(), "project identity incomplete")
    need(REPO.fullmatch(p.get("repository","")), "invalid configured repository")
    need(isinstance(p.get("branch"),str) and p["branch"] and
         not p["branch"].startswith("-") and re.fullmatch(r"[A-Za-z0-9._/-]+",p["branch"]),
         "invalid branch")
    need(p.get("ui") in ("none","web","native") and type(p.get("database")) is bool, "project platform incomplete")
    if "frontend_mode" in p:
        need(p["schema"] == 2 and p["frontend_mode"] == "VISUAL" and p.get("ux_direction") == "ARCH",
             "frontend_mode VISUAL requires profile 2 and ux_direction ARCH")
    need(p.get("ux_direction") in (None,"ARCH"),"unknown UX direction policy")
    need(str(p.get("opencode_major")) in supported_opencode(root), "unsupported OpenCode configuration; review an adapter for the installed major")
    need(p.get("publication") in ("AUTO_GIT","PR"), "publication policy must be AUTO_GIT or PR; OWNER_GATE was never implemented")
    need(p.get("python_command",["python"]) in (["python"],["python3"],["py","-3"]),"choose actual Python invocation during onboarding")
    if p["schema"]==2:
        need(p["publication"]=="PR" and not p["branch"].startswith("hh/"),"isolated PR required")
    workflows=p.get("ci",{}).get("workflows")
    need(isinstance(workflows,list) and {"harness.yml","project-ci.yml"}<=set(workflows) and
         len(set(workflows))==len(workflows) and all(isinstance(x,str) and re.fullmatch(r"[A-Za-z0-9_-]+\.ya?ml",x) for x in workflows), "CI workflows missing or invalid")
    return p


def check_origin(root, p):
    origin = repo_name(git(root, "remote", "get-url", "origin").decode("utf-8"),p.get("github_ssh_aliases",[]))
    need(origin.lower() == p["repository"].lower(), "origin is not approved project repository")
    branch = git(root, "symbolic-ref", "--short", "HEAD").decode("utf-8").strip()
    need(branch == p["branch"], "not on approved working branch")
    return origin
