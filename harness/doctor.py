"""Setup-only observations and safe fast-forward sync."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys

from .common import *
from urllib.parse import quote as quote_branch
from .gates import valid_argv


def probe(argv,pattern,root):
    valid_argv(argv)
    argv=list(argv)
    exe=shutil.which(argv[0])
    if not exe and os.name=="nt":
        exe=shutil.which(argv[0]+".cmd") or shutil.which(argv[0]+".bat")
    argv[0]=exe or argv[0]
    if argv[0].lower().endswith((".cmd",".bat")):
        need(not re.search(r'[&|<>^%!"\r\n]',argv[0]) and
             all(re.fullmatch(r"[-a-zA-Z0-9_./]+",x) for x in argv[1:]),"unsafe launcher")
    from .gates import adapter_env
    p=subprocess.run(argv,cwd=root,env=adapter_env({}),capture_output=True,timeout=20,check=False)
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
        ("opencode",["opencode","--version"],r"\bv?[0-9]+\.[0-9]+\.[0-9]+\b")
    ]:
        try:
            results[name]=probe(cmd,pattern,root)
        except (OSError,Block,ValueError,subprocess.SubprocessError):
            results[name]={"status":"FAIL","observed":"unavailable"}
    results["python"]={"status":"PASS" if sys.version_info>=(3,11) else "FAIL",
                       "observed":".".join(map(str,sys.version_info[:3]))}
    invocation=p.get("python_command",["python"])
    try:
        results["python_command"]=probe([*invocation,"--version"],r"Python 3\.(?:1[1-9]|[2-9][0-9])\.[0-9]+",root)
    except (OSError,Block,ValueError,subprocess.SubprocessError):
        results["python_command"]={"status":"FAIL","observed":"configured invocation unavailable"}
    results["python_command"]["invocation"]=invocation
    if results["python_command"]["status"]!="PASS":
        for alternative in (["py","-3"],["python3"],["python"]):
            if alternative==invocation:
                continue
            try:
                if probe([*alternative,"--version"],r"Python 3\.(?:1[1-9]|[2-9][0-9])\.[0-9]+",root)["status"]=="PASS":
                    results["python_command"]["available_alternative"]=alternative
                    break
            except (OSError,Block,subprocess.SubprocessError):
                continue
    oc=results["opencode"].get("observed")
    if results["opencode"]["status"]=="PASS" and int(oc.lstrip("v").split(".")[0])!=p["opencode_major"]:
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
    try:
        info=gh_json("api","repos/"+p["repository"]+"/branches/"+quote_branch(p["branch"],safe=""))
        plan=(obj.get("plan") or {}).get("name","UNKNOWN")
        results["branch"]={"status":"PASS","observed":{"protected":info.get("protected"),
            "permissions":obj.get("permissions"),"plan":plan,"quota":"UNKNOWN"}}
    except (Block,OSError,ValueError,KeyError,UnboundLocalError,subprocess.SubprocessError):
        results["branch"]={"status":"FAIL","observed":"verify permissions and rules separately"}
    from .vault import prepare
    prepare(root)
    for item in p.get("runtime_probes",[]):
        try:
            need(ID.fullmatch(item["id"]),"invalid runtime probe ID")
            results[item["id"]]=probe(item["argv"],item["pattern"],root)
        except (Block,OSError,ValueError,TypeError,KeyError,re.error,subprocess.SubprocessError):
            results[str(item.get("id","runtime"))]={"status":"FAIL","observed":"runtime check failed"}
    ignored=subprocess.run(["git","-C",str(root),"check-ignore","-q",".harness/.run/probe"],capture_output=True,timeout=20)
    results["local_artifacts_ignored"]={"status":"PASS" if ignored.returncode==0 else "FAIL",
                                         "observed":".harness/.run/ must remain ignored"}
    # Runtime proof alone cannot certify human review, GitHub write, or role
    # delegation. Those need the explicit onboarding round trip.
    return {"checks":results,"note":"Read-only observations; verify role delegation, write relay, locked installation and CI separately."}


def _published_predecessor(root,p,branch,before,remote):
    """Allow a clean switch only from the exact published predecessor of a live correction."""
    from . import handoff, publication
    new=json.loads(git(root,"show",remote+":.harness/state.json"))
    pid=new.get("active_packet")
    if new.get("status")!="ACTIVE" or not ID.fullmatch(pid or "") or branch=="hh/"+pid.lower():
        return False
    old=read(root,".harness/state.json")
    prior=old.get("active_packet")
    need(old.get("status")=="ACTIVE" and ID.fullmatch(prior or "") and branch=="hh/"+prior.lower()
         and old.get("issue")==new.get("issue"),"SYNC_BLOCKED: unrelated topic or issue")
    _,comments=handoff.live_comments(root)
    records=[r for r,_ in handoff.accepted_records(comments)]
    need(len(records)>=2,"SYNC_BLOCKED: incomplete relay")
    reply,task=records[-2:]
    need(task["kind"]=="CORRECTION" and task["id"]==pid and task["base"]==remote
         and reply["kind"] in ("RESULT","BLOCK") and reply["id"]==prior
         and new.get("last_consumed")==reply["i"] and reply.get("head",before)==before,
         "SYNC_BLOCKED: predecessor or correction mismatch")
    previous=read(root,reply["ref"])
    current=json.loads(git(root,"show",remote+":"+task["ref"]))
    need(previous["id"]==prior and current["id"]==pid
         and previous.get("group_id",prior)==current.get("group_id",pid)
         and publication.ancestor(root,reply["base"],before)
         and publication.ancestor(root,reply["base"],remote),
         "SYNC_BLOCKED: different group or history")
    need(publication.remote_head(root,branch)==before and publication.topic_pr(p,branch,before,remote)
         and publication.remote_head(root,p["branch"])==remote and head(root)==before
         and publication.current_branch(root)==branch
         and not git(root,"status","--porcelain","--untracked-files=all").strip(),
         "SYNC_BLOCKED: preserve unpublished, changed or unconfirmed work")
    return True


def sync(root,carry=False):
    p=profile(root)
    from .publication import origin_check, current_branch
    development_root(root)
    origin_check(root,p)
    branch=current_branch(root)
    need(branch==p["branch"] or ((p["publication"]=="PR" or branch.startswith("hh/setup-")) and re.fullmatch(r"hh/[a-z0-9][a-z0-9-]{2,63}",branch)),
         "SYNC_BLOCKED: unexpected branch")
    dirty=bool(git(root,"status","--porcelain","--untracked-files=all").strip())
    need(not dirty or carry,"SYNC_BLOCKED: dirty worktree; use sync --carry only with a directed correction")
    before=head(root)
    git(root,"fetch","--no-tags","origin","refs/heads/"+p["branch"],timeout=120)
    remote=git(root,"rev-parse","FETCH_HEAD").decode().strip()
    need(SHA.fullmatch(remote),"SYNC_BLOCKED: remote SHA unknown")
    if branch!=p["branch"]:
        merged=subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",before,remote],capture_output=True,timeout=30,check=False)
        if merged.returncode==0 or (merged.returncode==1 and not dirty and p["schema"]==2
                and p["publication"]=="PR" and not branch.startswith("hh/setup-")
                and _published_predecessor(root,p,branch,before,remote)):
            need(not dirty,"SYNC_BLOCKED: merged topic has local changes")
            from .publication import ancestor
            local=git(root,"rev-parse","--verify","refs/heads/"+p["branch"]).decode().strip()
            need(ancestor(root,local,remote),"SYNC_BLOCKED: default branch ahead/diverged")
            git(root,"switch","--no-guess","--no-overwrite-ignore",p["branch"])
            before=head(root)
        else:
            if p["schema"]==2 and not branch.startswith("hh/setup-"):
                state=json.loads(git(root,"show",remote+":.harness/state.json"))
                pid=state.get("active_packet")
                need(state.get("status")=="ACTIVE" and ID.fullmatch(pid or "")
                     and branch=="hh/"+pid.lower(),
                     "SYNC_BLOCKED: unmerged topic is not the active packet; preserve and reconcile with ARCH")
            # Corrections for an unmerged PR are committed by ARCH on its topic.
            git(root,"fetch","--no-tags","origin","refs/heads/"+branch,timeout=120)
            remote=git(root,"rev-parse","FETCH_HEAD").decode().strip()
    if before!=remote:
        # Git merge --ff-only refuses divergence; explicitly block local-ahead
        # so no pending local commit is accidentally treated as synced.
        ancestor=subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",before,remote],
                                capture_output=True,timeout=30,check=False)
        need(ancestor.returncode==0,"SYNC_BLOCKED: local ahead/diverged")
        if dirty:
            carry_forward(root,before,remote)
        git(root,"merge","--ff-only",remote,timeout=60)
    need(head(root)==remote,"SYNC_BLOCKED: exact SHA mismatch")
    return {"status":"SYNC_OK","branch":current_branch(root),"before":before,"head":remote,"carried":dirty and before!=remote}


def carry_forward(root,before,remote):
    """Allow Git's non-destructive FF only for an actual new task, disjoint from local work."""
    from .handoff import live_comments,latest_record
    old=read(root,".harness/state.json")
    new=json.loads(git(root,"show",remote+":.harness/state.json"))
    need(old.get("issue")==new.get("issue") and new.get("status")=="ACTIVE","carry requires same active issue")
    pid=old.get("active_packet")
    nxt=new.get("active_packet")
    need(ID.fullmatch(pid or "") and ID.fullmatch(nxt or ""),"carry requires packet identities")
    checkpoint=read(root,".harness/.run/"+pid+"/handoff.json")
    need(checkpoint["issue"]==old["issue"] and checkpoint["base"]==before and checkpoint["packet"]==pid,
         "carry requires claimed worktree")
    previous=read(root,".harness/packets/"+pid+".json")
    current=json.loads(git(root,"show",remote+":.harness/packets/"+nxt+".json"))
    need(previous.get("group_id",pid)==current.get("group_id",nxt),"carry cannot change group")
    _,comments=live_comments(root)
    task=latest_record(comments)
    need(task and task["kind"]=="CORRECTION" and task["id"]==nxt and task["base"]==remote,
         "carry requires exact new directed CORRECTION")
    local=changed_names(root)
    upstream=names(git(root,"diff","--no-renames","--name-only","-z",before,remote,"--"))
    need(not set(local)&set(upstream) and not any(path_matches(n,p) for n in upstream for p in previous["allowed_paths"]),
         "upstream overlaps product scope; preserve work and reconcile explicitly")
    need(all(any(path_matches(n,p) for p in current["allowed_paths"]) for n in local),
         "local changes outside corrective scope (including staged evidence); preserve and reconcile")
    # Do not mark previous verification valid for new HEAD. The ordinary
    # claim creates a new checkpoint, and fingerprint requires a new run.
    return None

