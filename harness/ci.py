"""Exact-SHA CI observation and conservative regression classification."""
from __future__ import annotations

import os
import time
from urllib.parse import quote
from .common import *
from .handoff import gh_json
from .impact import full_jobs, decide
import datetime as dt

CORE_PREFIXES=("harness/","templates/","tests/harness/","docs/harness/",".opencode/",
               ".github/workflows/harness.yml","AGENTS.md","START-HERE.md",".harness-base",".gitattributes")


def core_changed(root,before,event):
    if not (root/".harness/project.json").is_file() or event=="workflow_dispatch":
        return True
    try:
        need(SHA.fullmatch(before) and before!="0"*40,"unknown base")
        git(root,"cat-file","-e",before+"^{commit}")
        changes=names(git(root,"diff","--name-only","-z",before,head(root),"--"))
        if any(path_matches(n,p) for n in changes for p in CORE_PREFIXES):
            return True
        if ".harness/project.json" in changes:
            # First initialized project must test the core too.
            git(root,"cat-file","-e",before+":.harness/project.json")
        return False
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        return True


def classify(root):
    value=core_changed(root,os.environ.get("HH_BEFORE",""),os.environ.get("GITHUB_EVENT_NAME",""))
    print("CORE_REGRESSION_REQUIRED" if value else "CORE_UNCHANGED")
    if os.environ.get("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a",encoding="utf-8") as stream:
            stream.write("core="+str(value).lower()+"\n")
    return 0


def select_run(runs,sha,branch,event,workflow):
    exact=[r for r in runs if r.get("head_sha")==sha and r.get("head_branch")==branch
           and r.get("event")==event and r.get("path","").split("@",1)[0]==".github/workflows/"+workflow]
    return max(exact,key=lambda r:(r.get("run_number",0),r.get("run_attempt",0),r.get("id",0))) if exact else None


def job_proof(root,p,workflow,run,jobs,sha,branch,event):
    if workflow=="harness.yml":
        return ("EXECUTED" if full_jobs(jobs,{"Validate project contracts":["Validate project contracts"]}) else None)
    if workflow=="project-ci.yml":
        expected=p.get("ci",{}).get("impact",{}).get("jobs",{"Full project gates":["Execute full project gate plan"]})
        if full_jobs(jobs,expected):
            return "EXECUTED"
        # Only the reviewed opt-in impact path can explain a skipped product
        # gate; reconstruct the original fully executed parent proof.
        policy=p.get("ci",{}).get("impact",{})
        if policy.get("enabled") is True and event=="push" and head(root)==sha:
            impact_step=full_jobs(jobs,{"Full project gates":["Administrative impact proof"]})
            if impact_step:
                parents=git(root,"show","-s","--format=%P",sha).decode().split()
                if len(parents)==1:
                    source,_=decide(root,p,sha,parents[0],event,"refs/heads/"+branch,dt.datetime.now(dt.timezone.utc))
                    if source:
                        return "REUSED_ADMIN_ONLY:"+str(source)
        return None
    required=p.get("ci",{}).get("required_jobs",{}).get(workflow,{})
    return "EXECUTED" if full_jobs(jobs,required) else None


def check(root,sha,branch=None,event="push"):
    p=profile(root)
    branch=branch or p["branch"]
    need(isinstance(sha,str) and SHA.fullmatch(sha),"exact CI SHA required")
    need(event in ("push","pull_request"),"CI event must be push or pull_request")
    need(re.fullmatch(r"[A-Za-z0-9._/-]+",branch),"invalid CI branch")
    result={"sha":sha,"branch":branch,"event":event,"status":"SUCCESS","workflows":[]}
    pending=False
    failed=False
    for workflow in p["ci"]["workflows"]:
        endpoint=f"repos/{p['repository']}/actions/workflows/{workflow}/runs?head_sha={sha}&event={event}&branch={quote(branch,safe='')}&per_page=30"
        run=select_run(gh_json("api",endpoint).get("workflow_runs",[]),sha,branch,event,workflow)
        row={"workflow":workflow,"run_id":run.get("id") if run else None}
        if not run or run.get("status")!="completed":
            row["status"]="PENDING"
            pending=True
        elif run.get("conclusion")!="success":
            row["status"]=str(run.get("conclusion") or "unknown").upper()
            failed=True
        else:
            jobs=gh_json("api",f"repos/{p['repository']}/actions/runs/{run['id']}/jobs?filter=latest&per_page=100").get("jobs",[])
            basis=job_proof(root,p,workflow,run,jobs,sha,branch,event)
            row["status"]="SUCCESS" if basis else "PROOF_MISSING"
            if basis:
                row["basis"]=basis
            else:
                failed=True
        result["workflows"].append(row)
    result["status"]="FAILURE" if failed else "PENDING" if pending else "SUCCESS"
    return result


def wait(root,sha,branch,event,timeout=600):
    need(type(timeout) is int and 0<=timeout<=1800,"CI wait timeout must be 0–1800 seconds")
    deadline=time.monotonic()+timeout
    while True:
        observed=check(root,sha,branch,event)
        if observed["status"]!="PENDING" or time.monotonic()>=deadline:
            return observed
        time.sleep(min(15,max(0,deadline-time.monotonic())))
