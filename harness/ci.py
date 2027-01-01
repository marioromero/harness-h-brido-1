"""Exact-SHA CI observation and conservative regression classification."""
from __future__ import annotations

import os
import time
from urllib.parse import quote
from .common import *
from .handoff import gh_json
from .impact import admin_diff, independent_paths, full_jobs, decide, exact_run, exact_jobs, finished_by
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


def check_receipt_update(root,gid,e,prior):
    """One check for canonical files and the older inline roadmap layout."""
    from .policy import arch_review, verify_visual_carry, merge_reuse_receipt
    from .project import string_criteria
    if e==prior:
        return
    identity=("base","published_sha","integrated_sha","tree","risk","ci_runs","integration_receipt")
    unchanged=prior is not None and all(prior.get(k)==e.get(k) for k in identity)
    merge_reuse_receipt(e,required=not unchanged)
    arch=e.get("arch_ux") or {}
    if (e.get("owner_acceptance") or {}).get("decision")!="ACCEPTED" and arch.get("decision")!="APPROVED":
        return
    if arch.get("scenario_evidence") is None:
        arch_review(e)
        return
    pid=e.get("packet_id")
    need(isinstance(pid,str) and ID.fullmatch(pid),"incremental visual evidence requires packet identity")
    path=".harness/packets/"+pid+".json"
    raw=safe_file(root,path).read_bytes()
    q=json.loads(raw)
    need(q.get("id")==pid and q.get("status")=="APPROVED" and q.get("group_id",pid)==gid
         and e.get("group_id",gid)==gid and string_criteria(q.get("visual_scenarios")),
         "incremental visual scope missing or inconsistent")
    verify_visual_carry(root,e,q["visual_scenarios"],packet=q)


def check_visual_updates(root,before):
    """New ARCH approvals are checked even before OWNER is asked."""
    if not before or before=="0"*40:
        return
    need(SHA.fullmatch(before),"invalid acceptance comparison base")
    paths=names(git(root,"diff","--name-only","--no-renames","--diff-filter=AM","-z",
                    before,"HEAD","--",":(glob)docs/work/evidence/*/ACCEPTANCE.json",".harness/roadmap.json"))
    # Moving an unchanged historical inline receipt must not manufacture a
    # new approval or force a backfill, even on the first per-ID commit.
    index=".harness/roadmap.json"
    inline={}
    if index in paths and len(paths)>1 and git(root,"ls-tree",before,"--",index):
        old=json.loads(git(root,"show",before+":"+index))
        if old.get("schema")==1:
            inline={g["id"]:g["evidence"] for g in old["groups"]
                    if g.get("status")=="VERIFIED" and g.get("evidence")}
    for path in paths:
        if path==index:
            continue
        gid=Path(path).parent.name
        e=json.loads(safe_file(root,path).read_text(encoding="utf-8-sig"))
        prior=None
        if git(root,"ls-tree","-z",before,"--",":(literal)"+path):
            prior=json.loads(git(root,"show",before+":"+path))
        elif gid in inline:
            prior={"group_id":gid,**inline[gid]}
        check_receipt_update(root,gid,e,prior)


def check_budget_updates(root,before):
    """Compare changed group records, including index removals and inline migrations."""
    from .proof import validate_budget, budget_exhausted
    if not before or before=="0"*40:
        return
    need(SHA.fullmatch(before),"invalid budget comparison base")
    changes=names(git(root,"diff","--name-only","--no-renames","-z",before,"HEAD","--",
                      ".harness/roadmap.json",".harness/groups/"))
    if not changes:
        return

    def index(ref):
        path=".harness/roadmap.json"
        if path in changes and not git(root,"ls-tree",ref,"--",path):
            return {}
        data=json.loads(git(root,"show",ref+":"+path))
        rows=data["groups"]
        need(data.get("schema") in (1,2) and isinstance(rows,list),"invalid budget index")
        result={}
        for row in rows:
            gid=row.get("id") if isinstance(row,dict) else row
            need(isinstance(gid,str) and ID.fullmatch(gid) and gid not in result and
                 isinstance(row,dict if data["schema"]==1 else str),"invalid budget group identity")
            result[gid]=row if isinstance(row,dict) else None
        return result

    def record(ref,groups,gid):
        if gid not in groups:
            return {}
        if groups[gid] is not None:
            return groups[gid]
        row=json.loads(git(root,"show",ref+":.harness/groups/"+gid+".json"))
        need(row.get("id")==gid,"budget group mismatch: "+gid)
        return row

    previous=index(before)
    current=index("HEAD") if ".harness/roadmap.json" in changes else previous
    default={"epoch":0,"failures":[]}
    for gid in sorted(previous.keys()|current.keys()):
        if (gid in previous and gid in current and previous[gid]==current[gid]
                and ".harness/groups/"+gid+".json" not in changes):
            continue
        old,new=record(before,previous,gid),record("HEAD",current,gid)
        if new.get("evidence") and current[gid] is not None:
            check_receipt_update(root,gid,new["evidence"],old.get("evidence"))
        a=validate_budget(old.get("correction_budget",default),group=gid)
        b=validate_budget(new.get("correction_budget",default),group=gid)
        if gid not in current:
            need(not (a["failures"] or a["epoch"] or a.get("reconciliation")),
                 "preserve group correction history: "+gid)
            continue
        if b["epoch"]!=a["epoch"]:
            note=b.get("reconciliation")
            documented=(isinstance(note,str) and note.strip() or isinstance(note,dict)
                        and note.get("actor","ARCH")=="ARCH" and
                        any(isinstance(note.get(k),str) and note[k].strip()
                            for k in ("reason","cause","evidence","receipt","plan")))
            need(b["epoch"]==a["epoch"]+1 and documented and note!=a.get("reconciliation"),
                 "correction epoch change requires fresh ARCH reconciliation")
            a=default
        else:
            need(set(a["failures"])<=set(b["failures"]) and a.get("reconciliation")==b.get("reconciliation")
                 and all(b.get("resolved",{}).get(k)==v for k,v in a.get("resolved",{}).items()),
                 "correction history changed within epoch: "+gid)
        if budget_exhausted(dict(b,resolved=a.get("resolved",{}))):
            need(a.get("resolved",{})==b.get("resolved",{}),
                 "exhausted epoch requires explicit reconciliation before retry")


def control_policy(p):
    """Only reviewed project-specific independence, never a universal docs skip."""
    policy=p.get("ci",{}).get("control",{})
    allow=policy.get("paths",[])
    basis=policy.get("reviewed_basis")
    if (policy.get("enabled") is not True or not isinstance(basis,str) or not basis.strip()
            or not isinstance(allow,list) or not allow):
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
        if event not in ("push","pull_request"):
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
    if event not in ("push","pull_request") or not isinstance(before,str) or not SHA.fullmatch(before) or before=="0"*40:
        return False
    try:
        p=profile(root)
        allow=control_policy(p)
        if not allow or not independent_paths(root,p,allow):
            return False
        git(root,"merge-base","--is-ancestor",before,head(root))
        old=json.loads(git(root,"show",before+":.harness/state.json"))
        new=read(root,".harness/state.json")
        # Initial baseline and transition out of onboarding always run product.
        if "ONBOARDING" in (old["phase"],new["phase"]):
            return False
        raw=git(root,"diff","--raw","-z","--no-renames",before,head(root),"--")
        return admin_diff(raw,allow,control=True)
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
        return False


def merge_source(root,p,sha,event,ref,*,completed_before=None,before=None):
    try:
        basis=p["ci"].get("pr_merge_reviewed_basis")
        if (p["publication"]!="PR" or p["ci"].get("reuse_pr_merge") is not True
                or not isinstance(basis,str) or not basis.strip()):
            return None
        if event!="push" or ref!="refs/heads/"+p["branch"] or head(root)!=sha:
            return None
        parents=git(root,"show","-s","--format=%P",sha).decode().split()
        if len(parents)!=2 or (before is not None and before!=parents[0]):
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
            paths=paths+p.get("test_only_paths",[])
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
        if len(prs)>=100 or len(matches)!=1:
            return None
        topic=matches[0]["head"]["ref"]
        if p.get("schema")==2:
            from .publication import branch_name
            need(matches[0].get("base",{}).get("sha")==parents[0],"unproven exact PR base")
            need(topic==branch_name(p,pid,root),"wrong packet topic")
        endpoint=f"repos/{repo}/actions/workflows/project-ci.yml/runs?head_sha={candidate}&event=pull_request&branch={quote(topic,safe='')}&per_page=30"
        run=select_run(gh_json("api",endpoint).get("workflow_runs",[]),candidate,topic,"pull_request","project-ci.yml")
        if not run or run.get("status")!="completed" or run.get("conclusion")!="success":
            return None
        if p.get("schema")==2:
            need(exact_run(run,repo),"wrong original attempt or repository")
            need(finished_by(run,matches[0]["merged_at"]),"original attempt completed after merge")
            linked=run["pull_requests"]
            number=matches[0]["number"]
            need(type(number) is int and number>0 and len(linked)==1
                 and type(linked[0]["number"]) is int and linked[0]["number"]==number
                 and linked[0]["base"]["sha"]==parents[0] and linked[0]["head"]["sha"]==candidate,
                 "ambiguous PR run association")
        if completed_before is not None:
            need(finished_by(run,completed_before),"original attempt completed after integration began")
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
    before=os.environ.get("HH_BEFORE","")
    event=os.environ.get("GITHUB_EVENT_NAME","")
    ref=os.environ.get("GITHUB_REF","")
    p=profile(root)
    sha=head(root)
    exact=(event=="push" and os.environ.get("GITHUB_SHA")==sha and ref=="refs/heads/"+p["branch"])
    # GITHUB_SHA on pull_request names a synthetic merge. Only the event
    # payload identifies the real checked-out head and comparison base.
    if event=="pull_request":
        try:
            pr=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())["pull_request"]
            exact=(pr["head"]["sha"]==sha and pr["base"]["sha"]==before
                   and pr["base"]["ref"]==p["branch"]
                   and pr["head"]["repo"]["full_name"].lower()==p["repository"].lower())
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            exact=False
    exact=exact and os.environ.get("GITHUB_REPOSITORY","").lower()==p["repository"].lower()
    mode="CONTROL_ONLY" if exact and control_only(root,before,event) else "FULL"
    if exact and mode=="FULL":
        source=merge_source(root,p,sha,event,ref,before=before)
        if source:
            mode="MERGE_REUSED"
            print("Original PR execution: "+json.dumps(source))
    if mode=="CONTROL_ONLY":
        from .project import validate
        validate(root)
    if mode!="FULL" and os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a",encoding="utf-8") as stream:
            stream.write(f"{mode} candidate={sha} product_gates=NOT_RUN\n")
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
        if p.get("schema")==2 and (event=="push" or (event=="pull_request" and branch.startswith("hh/") and not branch.startswith("hh/setup-"))):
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
            impact_step=full_jobs(jobs,{"Full project gates":["Classify product changes","Administrative impact proof"]})
            started=run.get("run_started_at")
            if impact_step and (p.get("schema")!=2 or started):
                parents=git(root,"show","-s","--format=%P",sha).decode().split()
                if len(parents)==1:
                    source,_=decide(root,p,sha,parents[0],event,"refs/heads/"+branch,
                                    dt.datetime.now(dt.timezone.utc),completed_before=started,details=details)
                    if source:
                        return "REUSED_ADMIN_ONLY:"+str(source)
        return None
    required=p.get("ci",{}).get("required_jobs",{}).get(workflow,{})
    return "EXECUTED" if full_jobs(jobs,required) else None


def observed_jobs(p,run,sha):
    endpoint=f"repos/{p['repository']}/actions/runs/{run['id']}"
    suffix=f"/attempts/{run['run_attempt']}/jobs?per_page=100" if p.get("schema")==2 else "/jobs?filter=latest&per_page=100"
    response=gh_json("api",endpoint+suffix)
    if p.get("schema")==2:
        need(exact_jobs(response,run,sha),"ambiguous CI job identity")
    return response.get("jobs",[])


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
        runs=gh_json("api",endpoint).get("workflow_runs",[])
        run=select_run(runs,sha,branch,event,workflow)
        row={"workflow":workflow,"run_id":run.get("id") if run else None}
        if run and p["schema"]==2:
            need(exact_run(run,p["repository"]),"wrong CI attempt or repository")
            row["attempt"]=run["run_attempt"]
        if not run or run.get("status")!="completed":
            row["status"]="PENDING"
            if run:
                row["run_status"]=run.get("status")
            else:
                row["observation"]="NO_EXACT_MATCH" if runs else "AWAITING_RUN"
            pending=True
        elif run.get("conclusion")!="success":
            row["status"]=str(run.get("conclusion") or "unknown").upper()
            failed=True
            if workflow=="project-ci.yml" and row["status"]=="FAILURE":
                try:
                    # A different attempt or an infrastructure failure must not consume the correction budget.
                    jobs=[j for j in observed_jobs(p,run,sha) if j.get("name")=="Full project gates"]
                    steps=[s for j in jobs for s in j.get("steps",[])
                           if s.get("name")=="Execute full project gate plan"]
                    row["product_gate_failed"]=(len(jobs)==1 and jobs[0].get("conclusion")=="failure"
                                                and jobs[0].get("status","completed")=="completed"
                                                and len(steps)==1 and steps[0].get("conclusion")=="failure"
                                                and steps[0].get("status","completed")=="completed")
                except (Block,OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError):
                    row["product_gate_failed"]=False
        else:
            jobs=observed_jobs(p,run,sha)
            basis=job_proof(root,p,workflow,run,jobs,sha,branch,event,details=row)
            if workflow=="project-ci.yml" and basis and basis!="EXECUTED":
                row["product_gates"]="NOT_RUN"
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
    previous=None
    delay=15
    while True:
        observed=check(root,sha,branch,event,allow_control)
        remaining=deadline-time.monotonic()
        if observed["status"]!="PENDING" or remaining<=0:
            return observed
        # Back off only while the exact observation is unchanged. Never cache a verdict.
        delay=min(120,delay*2) if observed==previous else 15
        previous=observed
        time.sleep(min(delay,remaining))
