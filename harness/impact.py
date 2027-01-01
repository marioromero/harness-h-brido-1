"""Optional exact-parent CI inheritance; conservative full fallback."""
from __future__ import annotations

import datetime as dt
import os
import subprocess
from pathlib import Path

from .common import *


def independent_paths(root,p,allow):
    """A reviewed administrative prefix must still be disjoint at classification."""
    for path in allow:
        relative_path(path,prefix=True)
    if p.get("schema")!=2:
        return True
    inputs=read(root,".harness/delivery.json")["build_inputs"]
    if not isinstance(inputs,list) or not inputs:
        return False
    checks=p["ci"].get("equivalence",{}).get("recheck_paths",[])
    critical=[path for path,risk in p["risk_paths"].items() if risk==3]
    for name in inputs+p.get("test_only_paths",[])+checks+critical:
        relative_path(name,prefix=True)
        if any(path_matches(name,a) or path_matches(a,name) for a in allow):
            return False
    return True


def admin_diff(raw,allow,*,control=False,strict=False):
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
        if strict or control:
            relative_path(path)
            if (path.casefold().startswith("docs/work/evidence/") or
                    re.search(r"/(?:VERIFY|REVIEW|ORIGINAL-[0-9a-f]+)\.json$",path,re.I)):
                return False
        if control and path.startswith(".harness/") and path.endswith(".json"):
            continue
        if control and path.startswith("docs/project/") and path.endswith(".md"):
            # A broad administrative prefix cannot make an approved rule independent.
            document=path.removeprefix("docs/project/").removesuffix(".md")
            if document.casefold().startswith("architecture/") or document.upper() in DOCS:
                return False
            continue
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
                and type(run["id"]) is int and run["id"]>0 and dt.timedelta(0)<=age<=dt.timedelta(hours=24))
    except (KeyError,ValueError,TypeError,AttributeError):
        return False


def exact_run(run,repo):
    return (all(type(run.get(k)) is int and run[k]>0 for k in ("id","run_attempt"))
            and (run.get("head_repository") or {}).get("full_name")==repo)


def exact_jobs(response,run,sha):
    """Reject ambiguous, incomplete or mixed attempts, even on the attempt endpoint."""
    jobs=response.get("jobs")
    return (isinstance(jobs,list) and 0<len(jobs)<100 and response.get("total_count",len(jobs))==len(jobs)
            and all(isinstance(j,dict) and j.get("head_sha")==sha
                    and type(j.get("run_id")) is int and j["run_id"]==run["id"]
                    and type(j.get("run_attempt")) is int and j["run_attempt"]==run["run_attempt"]
                    for j in jobs))


def finished_by(run,before):
    completed=dt.datetime.fromisoformat(run["updated_at"].replace("Z","+00:00"))
    started=dt.datetime.fromisoformat(before.replace("Z","+00:00"))
    return completed.tzinfo is not None and started.tzinfo is not None and completed<=started


def full_jobs(jobs,expected):
    if not expected or not isinstance(expected,dict) or not isinstance(jobs,list):
        return False
    for name,steps in expected.items():
        found=[j for j in jobs if j.get("name")==name]
        if (len(found)!=1 or found[0].get("conclusion")!="success" or not steps
                or found[0].get("status","completed")!="completed" or not isinstance(steps,list)):
            return False
        for step in steps:
            observed=[s for s in found[0].get("steps",[]) if s.get("name")==step]
            if (len(observed)!=1 or observed[0].get("conclusion")!="success"
                    or observed[0].get("status","completed")!="completed"):
                return False
    return True


def decide(root,p,head_sha,parent,event,ref,now,*,completed_before=None,details=None):
    try:
        return _decide(root,p,head_sha,parent,event,ref,now,completed_before,details)
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
        return None,"impact proof unavailable"


def _decide(root,p,head_sha,parent,event,ref,now,completed_before,details):
    policy=p.get("ci",{}).get("impact",{})
    basis=policy.get("reviewed_basis")
    if (policy.get("enabled") is not True or not isinstance(basis,str) or not basis.strip()
            or not isinstance(policy.get("paths"),list) or not policy["paths"]):
        return None,"impact reuse not approved"
    if event!="push" or ref!="refs/heads/"+p["branch"]:
        return None,"PR/manual/non-main event"
    if not SHA.fullmatch(head_sha) or not SHA.fullmatch(parent) or head(root)!=head_sha:
        return None,"exact checkout unavailable"
    if git(root,"show","-s","--format=%P",head_sha).decode().split()!=[parent]:
        return None,"not a direct single-parent push"
    strict=p.get("schema")==2
    if (not all(path.startswith("docs/work/") for path in policy["paths"])
            or not independent_paths(root,p,policy["paths"])):
        return None,"unverified administrative boundaries"
    if not admin_diff(git(root,"diff","--raw","-z","--no-renames",parent,head_sha,"--"),
                      policy["paths"],strict=strict):
        return None,"non-administrative or unrecognized change"
    workflow=policy.get("workflow","")
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.ya?ml",workflow):
        return None,"invalid workflow signature"
    if strict and (workflow!="project-ci.yml" or p["ci"].get("required_jobs",{}).get(workflow)):
        return None,"custom project workflow requires full CI"
    repo=p["repository"]
    from urllib.parse import quote
    runs=api(f"repos/{repo}/actions/workflows/{workflow}/runs?head_sha={parent}&event=push&branch={quote(p['branch'],safe='')}&per_page=20")
    exact=[run for run in runs.get("workflow_runs",[]) if run.get("head_sha")==parent
           and run.get("head_branch")==p["branch"] and run.get("event")=="push"
           and run.get("path","").split("@",1)[0]==".github/workflows/"+workflow]
    run=max(exact,key=lambda x:(x.get("run_number",0),x.get("run_attempt",0),x.get("id",0)),default=None)
    if run and full_parent(run,parent,p["branch"],workflow,now):
        endpoint=f"repos/{repo}/actions/runs/{run['id']}"
        if strict:
            if not exact_run(run,repo) or (completed_before is not None and not finished_by(run,completed_before)):
                return None,"unverified original run identity or timing"
            response=api(endpoint+f"/attempts/{run['run_attempt']}/jobs?per_page=100")
            if not exact_jobs(response,run,parent):
                return None,"unverified original job identity"
            jobs=response["jobs"]
        else:
            jobs=api(endpoint+"/jobs?filter=latest&per_page=100").get("jobs",[])
        required=policy.get("jobs",{})
        if full_jobs(jobs,required) and (not strict or full_jobs(jobs,{"Full project gates":["Execute full project gate plan"]})):
            if strict and details is not None:
                details["source"]=dict(run=run["id"],attempt=run["run_attempt"],sha=parent)
            return run["id"],"exact parent full product execution"
    return None,"no recent full parent execution / job signature mismatch"


def run(root):
    sha=os.environ.get("GITHUB_SHA","")
    parent=os.environ.get("HH_BEFORE","")
    run_id,reason=None,"proof unavailable"
    details={}
    try:
        p=profile(root)
        if os.environ.get("GITHUB_REPOSITORY","").lower()==p["repository"].lower():
            run_id,reason=decide(root,p,sha,parent,os.environ.get("GITHUB_EVENT_NAME",""),
                                 os.environ.get("GITHUB_REF",""),dt.datetime.now(dt.timezone.utc),details=details)
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
        pass
    attempt=f" source_attempt={details['source']['attempt']}" if "source" in details else ""
    msg=(f"REUSED_ADMIN_ONLY candidate={sha} exact_parent={parent} source_run={run_id}{attempt} product_gates=NOT_RUN"
         if run_id else "FULL_CI_REQUIRED: "+reason)
    print(msg)
    for key,value in (("GITHUB_OUTPUT","reuse="+("true" if run_id else "false")),
                      ("GITHUB_STEP_SUMMARY",msg)):
        if os.environ.get(key):
            with Path(os.environ[key]).open("a",encoding="utf-8") as f:
                f.write(value+"\n")
    return 0
