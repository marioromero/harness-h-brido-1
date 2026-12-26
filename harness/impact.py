"""Optional exact-parent CI inheritance; conservative full fallback."""
from __future__ import annotations

import datetime as dt
import os
import subprocess
from pathlib import Path

from .common import *


def admin_diff(raw,allow):
    parts=raw.split(b"\x00")
    if not parts or parts.pop()!=b"" or not parts or len(parts)%2:
        return False
    for i in range(0,len(parts),2):
        try:
            meta=parts[i].decode("ascii").split()
            path=parts[i+1].decode("utf-8")
        except UnicodeError:
            return False
        if len(meta)!=5 or not any(path_matches(path,a) for a in allow):
            return False
        old,new,_,_,status=meta
        if new!="100644" or not ((status=="M" and old==":100644") or (status=="A" and old==":000000")):
            return False
        # Only explicitly approved administrative documents, never state,
        # config, requirements, workflow or code changes.
        if not path.startswith("docs/work/") or not path.endswith((".md",".json")):
            return False
    return True


def api(endpoint):
    proc=subprocess.run(["gh","api",endpoint],capture_output=True,timeout=20,check=True)
    return json.loads(proc.stdout)


def full_parent(run,parent,branch,workflow,now):
    try:
        age=now-dt.datetime.fromisoformat(run["updated_at"].replace("Z","+00:00"))
        return (run["head_sha"]==parent and run["head_branch"]==branch and run["event"]=="push"
                and run["conclusion"]=="success" and run["status"]=="completed"
                and run["path"].split("@",1)[0]==".github/workflows/"+workflow
                and type(run["id"]) is int and dt.timedelta(0)<=age<=dt.timedelta(hours=24))
    except (KeyError,ValueError,TypeError):
        return False


def full_jobs(jobs,expected):
    if not expected:
        return False
    for name,steps in expected.items():
        found=[j for j in jobs if j.get("name")==name]
        if len(found)!=1 or found[0].get("conclusion")!="success" or not steps:
            return False
        for step in steps:
            observed=[s for s in found[0].get("steps",[]) if s.get("name")==step]
            if len(observed)!=1 or observed[0].get("conclusion")!="success":
                return False
    return True


def decide(root,p,head_sha,parent,event,ref,now):
    policy=p.get("ci",{}).get("impact",{})
    if policy.get("enabled") is not True or not policy.get("reviewed_basis") or not policy.get("paths"):
        return None,"impact reuse not approved"
    if event!="push" or ref!="refs/heads/"+p["branch"]:
        return None,"PR/manual/non-main event"
    if not SHA.fullmatch(head_sha) or not SHA.fullmatch(parent) or head(root)!=head_sha:
        return None,"exact checkout unavailable"
    if git(root,"show","-s","--format=%P",head_sha).decode().split()!=[parent]:
        return None,"not a direct single-parent push"
    for path in policy["paths"]:
        relative_path(path,prefix=True)
    if not admin_diff(git(root,"diff","--raw","-z","--no-renames",parent,head_sha,"--"),policy["paths"]):
        return None,"non-administrative or unrecognized change"
    workflow=policy.get("workflow","")
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.ya?ml",workflow):
        return None,"invalid workflow signature"
    repo=p["repository"]
    from urllib.parse import quote
    runs=api(f"repos/{repo}/actions/workflows/{workflow}/runs?head_sha={parent}&event=push&branch={quote(p['branch'],safe='')}&per_page=20")
    exact=[run for run in runs.get("workflow_runs",[]) if run.get("head_sha")==parent
           and run.get("head_branch")==p["branch"] and run.get("event")=="push"
           and run.get("path","").split("@",1)[0]==".github/workflows/"+workflow]
    run=max(exact,key=lambda x:(x.get("run_number",0),x.get("run_attempt",0),x.get("id",0)),default=None)
    if run and full_parent(run,parent,p["branch"],workflow,now):
        endpoint=f"repos/{repo}/actions/runs/{run['id']}"
        if p.get("schema")==2:
            attempt=run.get("run_attempt")
            if (type(attempt) is not int or attempt<1
                    or run.get("head_repository",{}).get("full_name")!=repo):
                return None,"unverified original run identity"
            jobs=api(endpoint+f"/attempts/{attempt}/jobs?per_page=100").get("jobs",[])
            if len(jobs)>=100 or any(j.get("head_sha")!=parent or j.get("run_id")!=run["id"]
                    or j.get("run_attempt",attempt)!=attempt for j in jobs):
                return None,"unverified original job identity"
        else:
            jobs=api(endpoint+"/jobs?filter=latest&per_page=100").get("jobs",[])
        required=({"Full project gates":["Execute full project gate plan"]} if p.get("schema")==2 else policy.get("jobs",{}))
        if full_jobs(jobs,required):
            return run["id"],"exact parent full product execution"
    return None,"no recent full parent execution / job signature mismatch"


def run(root):
    sha=os.environ.get("GITHUB_SHA","")
    parent=os.environ.get("HH_BEFORE","")
    run_id,reason=None,"proof unavailable"
    try:
        p=profile(root)
        if os.environ.get("GITHUB_REPOSITORY","").lower()==p["repository"].lower():
            run_id,reason=decide(root,p,sha,parent,os.environ.get("GITHUB_EVENT_NAME",""),
                                 os.environ.get("GITHUB_REF",""),dt.datetime.now(dt.timezone.utc))
    except (Block,OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        pass
    msg=(f"REUSED_ADMIN_ONLY candidate={sha} exact_parent={parent} source_run={run_id}; product gates not executed now."
         if run_id else "FULL_CI_REQUIRED: "+reason)
    print(msg)
    for key,value in (("GITHUB_OUTPUT","reuse="+("true" if run_id else "false")),
                      ("GITHUB_STEP_SUMMARY",msg)):
        if os.environ.get(key):
            with Path(os.environ[key]).open("a",encoding="utf-8") as f:
                f.write(value+"\n")
    return 0
