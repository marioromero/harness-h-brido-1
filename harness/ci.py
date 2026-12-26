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
        changes=names(git(root,"diff","--no-renames","--name-only","-z",before,head(root),"--"))
        if any(path_matches(n,p) for n in changes for p in CORE_PREFIXES):
            return True
        p=profile(root)
        if p["schema"]==2:
            known=[*CONTROL_PATHS,*(path for paths in p["phase_paths"].values() for path in paths)]
            return any(not any(path_matches(n,a) for a in known) for n in changes)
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


CONTROL_PATHS=(".harness/state.json",".harness/requirements.json",".harness/roadmap.json",
               ".harness/decisions.json",".harness/design.json",".harness/readiness.json",".harness/requirements/",".harness/groups/",
               ".harness/decisions/",".harness/packets/","docs/work/","docs/project/")


def check_visual_updates(root,before):
    """Check only newly recorded visual approvals. Keep unchanged history readable."""
    from .policy import arch_review, verify_visual_carry, merge_reuse_receipt
    if not before or before=="0"*40:
        return  # No comparison on initial import / manual run.
    need(SHA.fullmatch(before),"invalid acceptance comparison base")
    paths=names(git(root,"diff","--name-only","--no-renames","--diff-filter=AM","-z",
                    before,"HEAD","--",":(glob)docs/work/evidence/*/ACCEPTANCE.json"))
    for path in paths:
        e=json.loads(safe_file(root,path).read_text(encoding="utf-8-sig"))
        # Distinguish a new integration proof from a pending historical
        # integration whose owner/ARCH review is being recorded now.
        prior=None
        if git(root,"ls-tree","-z",before,"--",":(literal)"+path):
            prior=json.loads(git(root,"show",before+":"+path))
        identity=("base","published_sha","integrated_sha","tree","risk","ci_runs","integration_receipt")
        unchanged=prior is not None and all(prior.get(k)==e.get(k) for k in identity)
        merge_reuse_receipt(e,required=not unchanged)
        if (e.get("owner_acceptance") or {}).get("decision")=="ACCEPTED":
            arch_review(e)
            if e["arch_ux"].get("scenario_evidence") is not None:
                pid=e.get("packet_id","")
                need(isinstance(pid,str) and ID.fullmatch(pid),"incremental visual evidence requires packet identity")
                q=read(root,".harness/packets/"+pid+".json")
                need(q.get("id")==pid and q.get("visual_scenarios"),"incremental visual scope missing")
                verify_visual_carry(root,e,q["visual_scenarios"])


def check_budget_updates(root,before):
    """On actual control commits, no deletion or rewriting attempts within an epoch."""
    from .proof import validate_budget, budget_exhausted
    if not before or before=="0"*40:
        return
    need(SHA.fullmatch(before),"invalid budget comparison base")
    changes=names(git(root,"diff","--name-only","--no-renames","-z",before,"HEAD","--",
                      ".harness/roadmap.json",".harness/groups/"))
    if not changes:
        return
    # Prior onboarding/scaffold or legacy inline records may have no budgets.
    def collect(ref):
        try:
            index=json.loads(git(root,"show",ref+":.harness/roadmap.json"))
        except Block:
            # Do not swallow a missing comparison commit.
            git(root,"cat-file","-e",ref+"^{commit}")
            need(not git(root,"ls-tree",ref,"--",".harness/roadmap.json"),"prior budget index unavailable")
            return {}
        if index.get("schema")==1:
            return {g["id"]:g for g in index["groups"]}
        return {gid:json.loads(git(root,"show",ref+":.harness/groups/"+gid+".json"))
                for gid in index["groups"]
                if ".harness/roadmap.json" in changes or ".harness/groups/"+gid+".json" in changes}
    previous,current=collect(before),collect("HEAD")
    default={"epoch":0,"failures":[]}
    for row in current.values():
        validate_budget(row.get("correction_budget",default))
    for gid,old in previous.items():
        if gid not in current:
            need(not old.get("correction_budget",{}).get("failures"),
                 "preserve group correction history: "+gid)
            continue
        a=validate_budget(old.get("correction_budget",default))
        b=validate_budget(current[gid].get("correction_budget",default))
        if b["epoch"]!=a["epoch"]:
            need(b["epoch"]==a["epoch"]+1 and b.get("reconciliation"),
                 "correction epoch change requires ARCH reconciliation")
            continue
        need(set(a["failures"])<=set(b["failures"]) and a.get("reconciliation")==b.get("reconciliation") and
             all(b.get("resolved",{}).get(k)==v for k,v in a.get("resolved",{}).items()),
             "correction history changed within epoch: "+gid)
        if budget_exhausted(dict(b,resolved=a.get("resolved",{}))):
            need(a.get("resolved",{})==b.get("resolved",{}),
                 "exhausted epoch requires explicit reconciliation before retry")


def control_policy(p):
    """Only reviewed project-specific independence, never a universal docs skip."""
    policy=p.get("ci",{}).get("control",{})
    allow=policy.get("paths",[])
    if (policy.get("enabled") is not True or not policy.get("reviewed_basis") or
            not isinstance(allow,list) or not allow):
        return ()
    try:
        for path in allow:
            relative_path(path,prefix=True)
            need(any(path_matches(path,base) for base in CONTROL_PATHS),
                 "control-only path outside administrative scope")
    except (Block,TypeError,ValueError):
        return ()
    return tuple(allow)


def packet_checks_required(root,state,before="",event=""):
    """Classify actual changes separately from eligibility to skip full CI.

    A new packet may describe files that do not exist yet. Compare the
    candidate delta, not the presence of an old or missing VERIFY.json.
    Compare the full PR against its base when supplied. Manual runs inspect the tip.
    Unknown comparisons conservatively include active acceptance checks.
    """
    pid=state.get("active_packet")
    if not pid:
        return False
    try:
        sha=head(root)
        if event not in ("push","pull_request") or not before:
            parents=git(root,"show","-s","--format=%P",sha).decode().split()
            need(bool(parents),"comparison base unavailable")
            before=parents[0]
        need(SHA.fullmatch(before) and before!="0"*40,"comparison base unavailable")
        git(root,"cat-file","-e",before+"^{commit}")
        changed=names(git(root,"diff","--no-renames","--name-only","-z",before,sha,"--"))
        for path in changed:
            if evidence_path(path,pid):
                return True
            if not any(path_matches(path,base) for base in (*CONTROL_PATHS,*PROTECTED)):
                return True
        return False
    except (Block,OSError,ValueError,TypeError,subprocess.SubprocessError):
        return True


def control_only(root,before,event):
    if event not in ("push","pull_request") or not SHA.fullmatch(before) or before=="0"*40:
        return False
    try:
        p=profile(root)
        if p["schema"]==2:
            inputs=read(root,".harness/delivery.json")["build_inputs"]
            if not inputs or any(path_matches(a,b) or path_matches(b,a) for a in inputs for b in control_policy(p)):
                return False
        allow=control_policy(p)
        if not allow:
            return False
        git(root,"cat-file","-e",before+"^{commit}")
        old=json.loads(git(root,"show",before+":.harness/state.json"))
        new=read(root,".harness/state.json")
        # Initial baseline and transition out of onboarding always run product.
        if "ONBOARDING" in (old["phase"],new["phase"]):
            return False
        raw=git(root,"diff","--raw","-z","--no-renames",before,head(root),"--").split(b"\x00")
        if raw.pop()!=b"" or not raw or len(raw)%2:
            return False
        for i in range(0,len(raw),2):
            meta=raw[i].decode("ascii").split()
            name=os.fsdecode(raw[i+1])
            if len(meta)!=5 or meta[0] not in (":100644",":000000") or meta[1]!="100644" or meta[4] not in ("A","M"):
                return False
            if not any(path_matches(name,p) for p in allow):
                return False
            # Publication evidence is not an administrative transition.
            if re.search(r"/(?:VERIFY|REVIEW|ORIGINAL-[0-9a-f]+)\.json$",name):
                return False
        return True
    except (Block,OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        return False


def merge_source(root,p,sha,event,ref,*,completed_before=None):
    if (p["publication"]!="PR" or p.get("ci",{}).get("reuse_pr_merge") is not True
            or not p.get("ci",{}).get("pr_merge_reviewed_basis")):
        return None
    if event!="push" or ref!="refs/heads/"+p["branch"] or head(root)!=sha:
        return None
    try:
        parents=git(root,"show","-s","--format=%P",sha).decode().split()
        if len(parents)!=2:
            return None
        candidate=parents[1]
        need(git(root,"merge-base",*parents).decode().strip()==parents[0],"stale base")
        if p.get("schema")==2:
            policy=p["ci"].get("equivalence",{})
            need(all(policy.get(k) is True for k in ("pinned_environment","locked","event_independent",
                 "branch_independent","sha_independent")),"unproven equivalence")
            from .project import packet
            from .remote import inspect
            pid=read(root,".harness/state.json").get("active_packet")
            need(isinstance(pid,str) and ID.fullmatch(pid),"no exact active product contract")
            _,q,registry=packet(root,pid,execution=False,allow_inactive=True)
            scope=inspect(root,p,q,registry,parents[0],candidate)
            need(scope["risk"]<3,"critical change requires fresh full integration gates")
            paths=policy.get("recheck_paths",[])
            need(isinstance(paths,list) and paths,"review lock/toolchain/test configuration boundaries")
            for path in paths:
                relative_path(path,prefix=True)
            delta=names(git(root,"diff","--no-renames","--name-only","-z",parents[0],candidate,"--"))
            need(not any(path_matches(n,path) for n in delta for path in paths),
                 "changed CI input requires fresh full integration gates")
        if git(root,"rev-parse",sha+"^{tree}")!=git(root,"rev-parse",candidate+"^{tree}"):
            return None
        repo=p["repository"]
        prs=gh_json("api",f"repos/{repo}/commits/{sha}/pulls?per_page=100")
        matches=[x for x in prs if x.get("merged_at") and x.get("merge_commit_sha")==sha
                 and x.get("head",{}).get("sha")==candidate and x.get("base",{}).get("ref")==p["branch"]
                 and x.get("head",{}).get("repo",{}).get("full_name","").lower()==repo.lower()]
        if len(matches)!=1:
            return None
        if p.get("schema")==2:
            need(matches[0].get("base",{}).get("sha")==parents[0],"unproven exact PR base")
        topic=matches[0]["head"]["ref"]
        endpoint=f"repos/{repo}/actions/workflows/project-ci.yml/runs?head_sha={candidate}&event=pull_request&branch={quote(topic,safe='')}&per_page=30"
        run=select_run(gh_json("api",endpoint).get("workflow_runs",[]),candidate,topic,"pull_request","project-ci.yml")
        if run and p.get("schema")==2:
            need(run.get("head_repository",{}).get("full_name")==p["repository"],"wrong CI repository")
        if not run or run.get("status")!="completed" or run.get("conclusion")!="success":
            return None
        if completed_before is not None:
            completed=dt.datetime.fromisoformat(run["updated_at"].replace("Z","+00:00"))
            started=dt.datetime.fromisoformat(completed_before.replace("Z","+00:00"))
            need(completed.tzinfo is not None and started.tzinfo is not None and completed<=started,
                 "original PR attempt completed after integration run began")
        jobs=observed_jobs(p,run,candidate)
        expected={"Full project gates":["Execute full project gate plan"]}
        extra=p["ci"].get("required_jobs",{}).get("project-ci.yml",{})
        if full_jobs(jobs,expected) and (not extra or full_jobs(jobs,extra)):
            return {"run":run["id"],"attempt":run.get("run_attempt"),"base":parents[0],
                    "sha":candidate,"tree":git(root,"rev-parse",sha+"^{tree}").decode().strip()}
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
        pass
    return None


def product_mode(root):
    mode="CONTROL_ONLY" if control_only(root,os.environ.get("HH_BEFORE",""),os.environ.get("GITHUB_EVENT_NAME","")) else "FULL"
    source=None
    if mode=="FULL":
        source=merge_source(root,profile(root),head(root),os.environ.get("GITHUB_EVENT_NAME",""),os.environ.get("GITHUB_REF",""))
        if source:
            mode="MERGE_REUSED"
            print("Original PR execution: "+json.dumps(source))
    if mode=="CONTROL_ONLY":
        from .project import validate
        validate(root)
    print(mode)
    if os.environ.get("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a",encoding="utf-8") as stream:
            stream.write("mode="+mode+"\n")
    return 0


def select_run(runs,sha,branch,event,workflow):
    exact=[r for r in runs if r.get("head_sha")==sha and r.get("head_branch")==branch
           and r.get("event")==event and r.get("path","").split("@",1)[0]==".github/workflows/"+workflow]
    return max(exact,key=lambda r:(r.get("run_number",0),r.get("run_attempt",0),r.get("id",0))) if exact else None


def job_proof(root,p,workflow,run,jobs,sha,branch,event,details=None):
    extra=p.get("ci",{}).get("required_jobs",{}).get(workflow,{})
    if extra and not full_jobs(jobs,extra):
        return None
    if workflow=="harness.yml":
        if p.get("schema")==2 and event=="pull_request" and branch.startswith("hh/") and not branch.startswith("hh/setup-"):
            if not full_jobs(jobs,{"Validate project contracts":["Validate candidate scope"]}):
                return None
        return ("EXECUTED" if full_jobs(jobs,{"Validate project contracts":["Validate project contracts"]}) else None)
    if workflow=="project-ci.yml":
        expected=p.get("ci",{}).get("impact",{}).get("jobs",{"Full project gates":["Execute full project gate plan"]})
        if p.get("schema")==2:
            expected={"Full project gates":["Execute full project gate plan"]}
        if full_jobs(jobs,expected):
            return "EXECUTED"
        if full_jobs(jobs,{"Full project gates":["Classify product changes","Validate control transition"]}):
            return "CONTROL_ONLY"
        if full_jobs(jobs,{"Full project gates":["Classify product changes","Confirm equivalent PR tree"]}):
            started=run.get("run_started_at")
            if p.get("schema")==2 and not started:
                return None
            source=merge_source(root,p,sha,event,"refs/heads/"+branch,completed_before=started)
            if source:
                if details is not None:
                    details["source"]=source
                return "MERGE_REUSED:"+str(source["run"])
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


def observed_jobs(p,run,sha):
    endpoint=f"repos/{p['repository']}/actions/runs/{run['id']}"
    suffix=f"/attempts/{run['run_attempt']}/jobs?per_page=100" if p.get("schema")==2 else "/jobs?filter=latest&per_page=100"
    jobs=gh_json("api",endpoint+suffix).get("jobs",[])
    if p.get("schema")==2:
        need(len(jobs)<100 and all(j.get("head_sha")==sha and j.get("run_id")==run["id"]
             and j.get("run_attempt",run["run_attempt"])==run["run_attempt"] for j in jobs),"ambiguous CI job identity")
    return jobs


def check(root,sha,branch=None,event="push",allow_control=False):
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
        if run and p["schema"]==2:
            row["attempt"]=run["run_attempt"]
            need(run["head_repository"]["full_name"]==p["repository"],"wrong CI repository")
        if not run or run.get("status")!="completed":
            row["status"]="PENDING"
            pending=True
        elif run.get("conclusion")!="success":
            row["status"]=str(run.get("conclusion") or "unknown").upper()
            failed=True
            if workflow=="project-ci.yml" and row["status"]=="FAILURE":
                try:
                    # A different attempt or an infrastructure failure must not consume the correction budget.
                    jobs=[j for j in observed_jobs(p,run,sha) if j.get("name")=="Full project gates"]
                    steps=[s.get("conclusion") for j in jobs for s in j.get("steps",[])
                           if s.get("name")=="Execute full project gate plan"]
                    row["product_gate_failed"]=(len(jobs)==1 and jobs[0].get("conclusion")=="failure"
                                                and steps==["failure"])
                except (Block,OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError):
                    row["product_gate_failed"]=False
        else:
            jobs=observed_jobs(p,run,sha)
            basis=job_proof(root,p,workflow,run,jobs,sha,branch,event,details=row)
            if basis=="CONTROL_ONLY" and not allow_control:
                basis=None
            row["status"]="SUCCESS" if basis else "PROOF_MISSING"
            if basis:
                row["basis"]=basis
            else:
                failed=True
        result["workflows"].append(row)
    result["status"]="FAILURE" if failed else "PENDING" if pending else "SUCCESS"
    return result


def wait(root,sha,branch,event,timeout=600,allow_control=False):
    need(type(timeout) is int and 0<=timeout<=1800,"CI wait timeout must be 0–1800 seconds")
    deadline=time.monotonic()+timeout
    while True:
        observed=check(root,sha,branch,event,allow_control)
        if observed["status"]!="PENDING" or time.monotonic()>=deadline:
            return observed
        time.sleep(min(15,max(0,deadline-time.monotonic())))
