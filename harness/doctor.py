"""Setup-only observations and safe fast-forward sync."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys

from .common import *
from .gates import valid_argv


def probe(argv,pattern,root):
    valid_argv(argv)
    argv=list(argv)
    argv[0]=shutil.which(argv[0]) or argv[0]
    p=subprocess.run(argv,cwd=root,capture_output=True,timeout=20,check=False)
    output=(p.stdout+p.stderr).decode("utf-8","replace")
    match=re.search(pattern,output)
    return {"status":"PASS" if p.returncode==0 and match else "FAIL",
            "observed":match.group(0)[:160] if match else None}


def doctor(root):
    p=profile(root)
    results={}
    for name,cmd,pattern in [
        ("git",["git","--version"],r"git version [0-9.]+"),
        ("gh",["gh","--version"],r"gh version [0-9.]+"),
        ("opencode",["opencode","--version"],r"\b[0-9]+\.[0-9]+\.[0-9]+\b")
    ]:
        try:
            results[name]=probe(cmd,pattern,root)
        except (OSError,Block,ValueError,subprocess.SubprocessError):
            results[name]={"status":"FAIL","observed":"unavailable"}
    results["python"]={"status":"PASS" if sys.version_info>=(3,11) else "FAIL",
                       "observed":".".join(map(str,sys.version_info[:3]))}
    oc=results["opencode"].get("observed")
    if results["opencode"]["status"]=="PASS" and int(oc.split(".")[0])!=p["opencode_major"]:
        results["opencode"]["status"]="FAIL"
        results["opencode"]["reason"]="configured major differs from installed"
    try:
        origin=check_origin(root,p)
        results["origin"]={"status":"PASS","observed":origin}
        remote=git(root,"ls-remote","--exit-code","origin","refs/heads/"+p["branch"],timeout=45).decode().split()[0]
        results["remote"]={"status":"PASS" if SHA.fullmatch(remote) else "FAIL","observed":remote,
                           "local_head":head(root)}
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        results["origin_or_remote"]={"status":"FAIL","observed":"wrong origin/branch or remote unavailable"}
    try:
        from .handoff import gh_json
        obj=gh_json("api","repos/"+p["repository"])
        results["github_api"]={"status":"PASS" if obj.get("full_name","").lower()==p["repository"].lower()
                              and obj.get("has_issues") else "FAIL","observed":obj.get("full_name")}
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        results["github_api"]={"status":"FAIL","observed":"GitHub CLI not connected"}
    for item in p.get("runtime_probes",[]):
        try:
            need(ID.fullmatch(item["id"]),"invalid runtime probe ID")
            results[item["id"]]=probe(item["argv"],item["pattern"],root)
        except (Block,OSError,ValueError,TypeError,KeyError,re.error,subprocess.SubprocessError):
            results[str(item.get("id","runtime"))]={"status":"FAIL","observed":"runtime check failed"}
    # Runtime proof alone cannot certify human review, GitHub write, or role
    # delegation. Those need the explicit onboarding round trip.
    return {"checks":results,"note":"Read-only observations; verify role delegation, write relay, locked installation and CI separately."}


def sync(root):
    p=profile(root)
    from .publication import origin_check, current_branch
    origin_check(root,p)
    branch=current_branch(root)
    need(branch==p["branch"] or (p["publication"]=="PR" and re.fullmatch(r"hh/[a-z0-9][a-z0-9-]{2,63}",branch)),
         "SYNC_BLOCKED: unexpected branch")
    need(not git(root,"status","--porcelain","--untracked-files=all").strip(),
         "SYNC_BLOCKED: dirty worktree; preserve existing work")
    before=head(root)
    git(root,"fetch","--no-tags","origin","refs/heads/"+p["branch"],timeout=120)
    remote=git(root,"rev-parse","FETCH_HEAD").decode().strip()
    need(SHA.fullmatch(remote),"SYNC_BLOCKED: remote SHA unknown")
    if branch!=p["branch"]:
        merged=subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",before,remote],capture_output=True,timeout=30,check=False)
        need(merged.returncode==0,"SYNC_BLOCKED: publication PR has not been merged with preserved ancestry")
        git(root,"switch",p["branch"])
        before=head(root)
    if before!=remote:
        # Git merge --ff-only refuses divergence; explicitly block local-ahead
        # so no pending local commit is accidentally treated as synced.
        ancestor=subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",before,remote],
                                capture_output=True,timeout=30,check=False)
        need(ancestor.returncode==0,"SYNC_BLOCKED: local ahead/diverged")
        git(root,"merge","--ff-only",remote,timeout=60)
    need(head(root)==remote,"SYNC_BLOCKED: exact SHA mismatch")
    return {"status":"SYNC_OK","before":before,"head":remote}
