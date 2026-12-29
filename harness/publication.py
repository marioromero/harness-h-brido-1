"""Deterministic reviewed publication and interruption recovery.

Only the existing publisher role calls publish. No deployment, force push,
implicit policy switch or additional owner approval.
"""
from __future__ import annotations

from urllib.parse import quote

from .common import *
from . import handoff, proof
from .project import packet, state_check
from .gates import plan_for_packet


def branch_name(p,pid,root=None):
    need(ID.fullmatch(pid),"invalid packet")
    group=read(root,".harness/packets/"+pid+".json").get("group_id",pid) if root is not None else pid
    need(ID.fullmatch(group),"invalid publication group")
    if p["schema"]==2:
        need(not pid.lower().startswith("setup-"),"reserved setup topic")
        return "hh/"+pid.lower()
    return p["branch"] if p["publication"]=="AUTO_GIT" else "hh/"+group.lower()


def current_branch(root):
    return git(root,"symbolic-ref","--short","HEAD").decode("utf-8").strip()


def origin_check(root,p,*,push=False):
    # A fetch URL does not establish where Git will push. Check the effective
    # push destination only at a write boundary so a BLOCK can still be relayed.
    options=("--push","--all") if push else ()
    urls=git(root,"remote","get-url",*options,"origin").decode("utf-8").splitlines()
    need(len(urls)==1 and repo_name(urls[0],p.get("github_ssh_aliases",[])).lower()==p["repository"].lower(),
         "wrong publication repository or multiple destinations")


def push_exact(root,p,target,sha):
    """Publish only this commit and reconcile a lost response by observation."""
    origin_check(root,p,push=True)
    need(current_branch(root)==target and head(root)==sha,"publication checkout changed before push")
    try:
        git(root,"push","--no-follow-tags","--recurse-submodules=no","origin",
            sha+":refs/heads/"+target,timeout=120)
    except (Block,OSError,subprocess.SubprocessError):
        if remote_head(root,target)!=sha:
            raise
        return
    need(remote_head(root,target)==sha,"publication readback mismatch")


def remote_head(root,branch):
    data=git(root,"ls-remote","origin","refs/heads/"+branch,timeout=45).decode("utf-8").splitlines()
    if not data:
        return None
    need(len(data)==1,"ambiguous remote branch")
    sha,ref=data[0].split()
    need(SHA.fullmatch(sha) and ref=="refs/heads/"+branch,"invalid remote branch response")
    return sha


def ancestor(root,old,new):
    return subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",old,new],
                          capture_output=True,timeout=30).returncode==0


def base_allowed(root,p,target,base,remote=None,tip=None):
    """Use one observation of the topic per check. Recheck before writing."""
    if tip is None:
        remote,tip=remote_head(root,target),base
    # Legacy ARCH corrections can advance the group topic itself.
    if target==p["branch"] or (p["schema"]==1 and remote==base):
        return remote==base
    if remote_head(root,p["branch"])!=base:
        return False
    if remote is None or remote==base:
        return True
    if p["schema"]==2:
        return ancestor(root,base,remote) and ancestor(root,remote,tip)
    return ancestor(root,remote,base)


def switch_topic(root,target,base):
    # After a merged PR, a visual correction can reuse its group branch.
    # Move only a local ancestor ref forward, never rewrite remote history.
    proc=subprocess.run(["git","-C",str(root),"rev-parse","--verify","refs/heads/"+target],
                        capture_output=True,timeout=30)
    if proc.returncode!=0:
        git(root,"switch","--no-overwrite-ignore","-c",target)
        return
    old=proc.stdout.decode().strip()
    need(ancestor(root,old,base),"topic has divergent local work")
    worktrees=git(root,"worktree","list","--porcelain").decode("utf-8","replace")
    need("branch refs/heads/"+target+"\n" not in worktrees,"topic checked out in another worktree")
    if old!=base:
        git(root,"update-ref","refs/heads/"+target,base,old)
    git(root,"switch","--no-overwrite-ignore",target)


def tree_entries(root,sha):
    entries={}
    for raw in git(root,"ls-tree","-r","-z",sha).split(b"\x00"):
        if not raw:
            continue
        meta,sep,name=raw.partition(b"\t")
        need(sep,"invalid committed tree entry")
        mode,kind,blob=meta.decode("ascii").split()
        entries[os.fsdecode(name)]={"mode":mode,"blob":blob}
    return entries


def committed_evidence(root,pid,sha,base):
    """Validate the already committed reviewed candidate, without rerunning QA."""
    p,q,registry=packet(root,pid,execution=False)
    if p["schema"]==2:
        from .remote import inspect
        return inspect(root,p,q,registry,base,sha)
    need(git(root,"show","-s","--format=%P",sha).decode().split()==[base],
         "publication must be a single exact child of the approved task")
    prefix="docs/work/evidence/"+pid+"/"
    raw=git(root,"show",sha+":"+prefix+"VERIFY.json")
    report=json.loads(raw.decode("utf-8-sig"))
    review=json.loads(git(root,"show",sha+":"+prefix+"REVIEW.json").decode("utf-8-sig"))
    need(report["packet"]==pid and report["candidate"]["head"]==base,"committed verification identity mismatch")
    proof.validate_result(report,plan_for_packet(root,p,q,registry))
    need(review.get("packet")==pid and review.get("verdict") in ("APPROVED","APROBADO")
         and review.get("reviewer")=="hh-reviewer" and review.get("independent") is True
         and review.get("candidate_digest")==report["candidate"]["digest"]
         and review.get("verify_sha256")==hash_bytes(raw) and review.get("checked") and review.get("observed_at")
         and (not review.get("run") or review["run"]==report["run"]),
         "committed independent review does not match verification")
    proof.check_review_criteria(q,review)
    manifest=report["manifest"]
    blobs=report["blobs"]
    need(isinstance(manifest,list) and len(manifest)==len(set(manifest)) and set(manifest)==set(blobs),
         "invalid committed manifest")
    for name in manifest:
        relative_path(name)
        need(not any(path_matches(name,a) for a in PROTECTED) and
             any(path_matches(name,a) for a in q["allowed_paths"]) and
             not any(path_matches(name,a) for a in p["phase_forbidden_paths"][q["stage"]]),
             "committed path outside approved packet: "+name)
    expected=set(manifest)|{prefix+"VERIFY.json",prefix+"REVIEW.json"}
    for row in report["results"]:
        if row["status"]=="REUSED_PASS":
            original=row["original"]
            rid=original["run"]
            need(re.fullmatch(r"[0-9a-f]{32}",rid),"invalid original proof ID")
            name=prefix+"ORIGINAL-"+rid+".json"
            data=git(root,"show",sha+":"+name)
            need(hash_bytes(data)==original["report_sha256"],"original build evidence differs")
            prior=json.loads(data.decode("utf-8-sig"))
            need(prior["packet"]==pid and prior["run"]==rid and
                 any(r["id"]==row["id"] and r["status"]=="PASS" and r["exit"]==0 and r["definition"]==row["definition"]
                     for r in prior["results"]),"invalid original executed build evidence")
            expected.add(name)
    changed=set(names(git(root,"diff","--no-renames","--name-only","-z",base,sha,"--")))
    need(changed==expected,"committed paths differ from reviewed manifest and evidence")
    entries=tree_entries(root,sha)
    need(all(entries.get(name)==value for name,value in blobs.items()),"committed blob/mode differs from reviewed candidate")
    need(all(entries.get(name,{}).get("mode")=="100644" for name in expected-set(manifest)),
         "unexpected final evidence file mode")
    return {"head":sha,"base":base,"tree":git(root,"rev-parse",sha+"^{tree}").decode().strip(),
            "run":report["run"],"verify_ref":prefix+"VERIFY.json","review_ref":prefix+"REVIEW.json"}


def active_task(root,pid,*,enforce_budget=False):
    state=state_check(root)
    if state["status"]!="ACTIVE" or state["active_packet"]!=pid:
        return None,None
    state,comments=handoff.live_comments(root)
    task=handoff.latest_record(comments)
    if not task or task["id"]!=pid or task["kind"] not in ("TASK","CORRECTION") or task["dst"]!="OC":
        return state,None
    need(int(task["i"])>int(state.get("last_consumed") or 0),"task already consumed or stale")
    if enforce_budget:
        handoff.validate_lineage(root,comments,pid)
        need(not proof.budget_exhausted(proof.restore_correction_budget(root,pid,comments,task["base"])),
             "correction budget exhausted; publish directed BLOCK")
    return state,task


def topic_pr(p,target,sha,base=None):
    """Profile 2 reserves one branch per packet, including closed topics."""
    repo=p["repository"]
    owner=repo.split("/",1)[0]
    endpoint=f"repos/{repo}/pulls?state=all&head={quote(owner+':'+target,safe='')}&per_page=2"
    rows=handoff.gh_json("api",endpoint)
    need(isinstance(rows,list) and len(rows)<=1,"ambiguous publication PR")
    if not rows:
        return None
    pr=rows[0]
    need(pr["state"]=="open","closed or merged publication PR; reconcile with ARCH")
    need(sha and pr["head"]["sha"]==sha and pr["head"]["ref"]==target
         and pr["head"]["repo"]["full_name"]==repo and pr["base"]["ref"]==p["branch"]
         and (base is None or pr["base"]["sha"]==base),"publication PR diverged; reconcile with ARCH")
    return pr


def published_from_base(root,p,pid,base,target,dirty):
    need(remote_head(root,p["branch"])==base,"approved base moved; reconcile with ARCH")
    remote=remote_head(root,target)
    pr=topic_pr(p,target,remote,base)
    if remote is None or remote==base:
        need(not pr,"empty publication PR; reconcile with ARCH")
        return None
    need(not dirty,"remote candidate and local edits coexist; preserve and reconcile")
    # Inspect the exact object without moving HEAD, the index or the worktree.
    if not ancestor(root,base,remote):
        git(root,"fetch","--no-tags","--no-write-fetch-head","origin",remote,timeout=120)
    evidence=committed_evidence(root,pid,remote,base)
    need(remote_head(root,target)==remote and remote_head(root,p["branch"])==base,
         "publication moved during recovery; reconcile with ARCH")
    if pr:
        evidence["pr"]=pr["number"]
    return dict(evidence,status="PUBLISHED",branch=target,next_actor="OC",next_step="DELIVER")


def recover(root,pid,task=None,*,include_step=True):
    p=profile(root)
    origin_check(root,p)
    if task is None:
        state,task=active_task(root,pid)
        if task is None:
            return {"status":"NO_PENDING_HANDOFF"}
    else:
        state=state_check(root)
        need(state["status"]=="ACTIVE" and state["active_packet"]==pid and task["id"]==pid
             and task["kind"] in ("TASK","CORRECTION") and task["dst"]=="OC","invalid recovery task")
    base=task["base"]
    sha=head(root)
    target=branch_name(p,pid,root)
    current=current_branch(root)
    need(current in {p["branch"],target},"unexpected publication branch")
    checkpoint=root/proof.local(pid,"handoff.json")
    claimed=False
    if checkpoint.is_file():
        saved=read(root,proof.local(pid,"handoff.json"))
        claimed=(saved.get("issue")==state["issue"] and saved.get("base")==base
                 and saved.get("packet")==pid and saved.get("sequence")==task["i"]
                 and saved.get("comment_id")==task["comment_id"])
    dirty=bool(git(root,"status","--porcelain","--untracked-files=all").strip())
    if sha==base:
        if p["schema"]==2:
            published=published_from_base(root,p,pid,base,target,dirty)
            if published:
                return published
        need(not dirty or claimed,"dirty worktree without matching task checkpoint; preserve and reconcile")
        return {"status":"RESUME_WORKTREE" if claimed else "READY_TO_CLAIM","base":base,"branch":current,"dirty":dirty,"next_actor":"OC",
                "next_step":(proof.resume_step(root,pid) if include_step else None) if claimed else "CLAIM"}
    parents=git(root,"show","-s","--format=%P",sha).decode().split()
    if parents!=[base] and not (p["schema"]==2 and current==target and ancestor(root,base,sha)):
        need(not dirty and not claimed and current==p["branch"],
             "local HEAD differs from claimed task; preserve and reconcile")
        return {"status":"SYNC_REQUIRED","head":sha,"base":base,"next_actor":"OC",
                "next_step":"SAFE_SYNC_THEN_RECHECK_HANDOFF"}
    remote=remote_head(root,target)
    if p["schema"]==2 and include_step:
        need(remote_head(root,p["branch"])==base,"approved base moved; preserve candidate and reconcile")
        topic_pr(p,target,remote,base)
    if dirty and p["schema"]==2 and current==target and claimed:
        committed_evidence(root,pid,sha,base)
        need(remote==sha,"reconcile unpublished work before correction")
        return {"status":"RESUME_WORKTREE","base":base,"branch":current,"dirty":True,"next_actor":"OC","next_step":"CORRECT_OR_DELIVER"}
    need(not dirty,"published candidate has local changes; preserve and reconcile")
    need(current==target,"reviewed publication is on the wrong branch")
    evidence=committed_evidence(root,pid,sha,base)
    if remote==sha:
        return dict(evidence,status="PUBLISHED",branch=target,next_actor="OC",next_step="DELIVER")
    need(base_allowed(root,p,target,base,remote,sha),"publication branch moved; never force push")
    return dict(evidence,status="COMMITTED_LOCAL",branch=target,next_actor="OC",next_step="DELIVER")


def ensure_pr(root,p,pid,sha,target,*,base=None):
    repo=p["repository"]
    owner=repo.split("/",1)[0]
    endpoint=f"repos/{repo}/pulls?state=open&head={quote(owner+':'+target,safe='')}&base={quote(p['branch'],safe='')}"
    if p["schema"]==2:
        pr=topic_pr(p,target,sha,base)
        existing=[pr] if pr else []
    else:
        existing=handoff.gh_json("api",endpoint)
    need(isinstance(existing,list) and len(existing)<=1,"ambiguous publication PR")
    if existing:
        result=existing[0]
    else:
        try:
            result=handoff.gh_json("api","--method","POST",f"repos/{repo}/pulls",
                                   "-f","title=HH "+pid,"-f","head="+target,"-f","base="+p["branch"],
                                   "-f","body=Isolated candidate "+sha+". Merge only after exact CI.")
        except (Block,OSError,ValueError,subprocess.SubprocessError):
            # A timeout may follow a successful create. One lookup, no second POST.
            if p["schema"]!=2:
                raise
            result=topic_pr(p,target,sha,base)
            if result is None:
                raise
    need(isinstance(result,dict) and result.get("number") and result.get("state")=="open" and
         result.get("head",{}).get("sha")==sha and result.get("head",{}).get("ref")==target and
         result.get("base",{}).get("ref")==p["branch"] and
         (p["schema"]!=2 or (result["head"].get("repo",{}).get("full_name")==repo and
                              (base is None or result["base"].get("sha")==base))),"PR identity mismatch")
    return result["number"]


def publish(root,pid):
    """Stage, commit and push once under the configured policy, or resume."""
    from .vault import guard
    development_root(root)
    guard(root)
    need(not git(root,"diff","--name-only","HEAD","--",".harness/project.json"),
         "uncommitted publication policy")
    p=profile(root)
    state,task=active_task(root,pid,enforce_budget=True)
    need(task is not None,"no directed publication task")
    if p["schema"]==2:
        need(not any(path_matches(n,a) for n in changed_names(root) for a in PROTECTED),"local control changes blocked")
        need(remote_head(root,p["branch"])==task["base"],"approved base moved")
    observed=recover(root,pid,task,include_step=False)
    base=task["base"]
    target=branch_name(p,pid,root)
    status=observed["status"]
    if status in ("READY_TO_CLAIM","RESUME_WORKTREE"):
        need(status=="RESUME_WORKTREE","claim active task before implementation/publication")
        need(base_allowed(root,p,target,base,remote_head(root,target),head(root)),
             "approved remote base moved; preserve work and reconcile")
        proof.stage_publication(root,pid)
        expected_tree=git(root,"write-tree").decode().strip()
        if current_branch(root)!=target:
            switch_topic(root,target,base)
        git(root,"commit","-m","Implement "+pid,timeout=120)
        sha=head(root)
        need(git(root,"rev-parse",sha+"^{tree}").decode().strip()==expected_tree,
             "commit hook changed reviewed staged tree; do not push")
        observed=recover(root,pid,task,include_step=False)
        status=observed["status"]
    if status=="COMMITTED_LOCAL":
        remote=remote_head(root,target)
        need(base_allowed(root,p,target,base,remote,observed["head"]),
             "approved remote base moved; preserve committed candidate and reconcile")
        if p["schema"]==2:
            topic_pr(p,target,remote,base)
        push_exact(root,p,target,observed["head"])
        if p["schema"]==2:
            need(observed["head"]==head(root),"topic readback mismatch")
            observed.update(status="PUBLISHED",next_step="DELIVER")
        else:
            observed=recover(root,pid,task,include_step=False)
        status=observed["status"]
    need(status=="PUBLISHED","publication not ready: "+status)
    if p["publication"]=="PR":
        observed["pr"]=ensure_pr(root,p,pid,observed["head"],target,base=base)
    observed["ci_event"]="pull_request" if p["publication"]=="PR" else "push"
    return observed
