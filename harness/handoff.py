"""Live issue relay, task checkpoint and deterministic replies."""
from __future__ import annotations

import subprocess
from . import __version__
from .common import *

VISUAL_NOTES = ("FEEDBACK","VISUAL_PENDING","ACCEPT")


def gh_json(*args):
    get = len(args)==2 and args[0]=="api" and args[1].startswith("repos/")
    p = run_command(["gh",*args],read_only=get,capture_output=True,timeout=30,check=False)
    need(p.returncode==0,"GitHub CLI request failed: "+diagnostic(p.stderr)+"; verify authentication/connectivity")
    return json.loads(p.stdout)


def parse(body):
    if not isinstance(body,str) or not body.startswith("HH1|"):
        return None
    first=body.splitlines()[0]
    fields={}
    for pair in first.split("|")[1:]:
        k,sep,v=pair.partition("=")
        need(sep and k not in fields and v,"malformed HH1 header")
        fields[k]=v
    need(re.fullmatch(r"\d{3,6}",fields.get("i","")) and
         fields.get("src") in ("ARCH","OC","OWNER") and fields.get("dst") in ("ARCH","OC","OWNER")
         and fields["src"]!=fields["dst"] and
         fields.get("kind") in ("TASK","CORRECTION","RESULT","BLOCK",*VISUAL_NOTES,"CLOSE")
         and ID.fullmatch(fields.get("id","")) and SHA.fullmatch(fields.get("base",""))
         and fields.get("ref")==".harness/packets/"+fields["id"]+".json",
         "invalid HH1 identity or routing")
    if fields["kind"] in ("TASK","CORRECTION"):
        need((fields["src"],fields["dst"])==("ARCH","OC"),"invalid implementation routing")
    if fields["kind"]=="RESULT":
        need((fields["src"],fields["dst"])==("OC","ARCH") and SHA.fullmatch(fields.get("head","")),"invalid result routing")
    if fields["kind"] in VISUAL_NOTES:
        need(fields["dst"]=="ARCH" and (fields["kind"]!="ACCEPT" or fields["src"]=="OWNER"),
             "visual feedback must route to ARCH; only OWNER can accept")
    return fields


class _LiveComments(tuple):
    """One issue read. Keep raw pages for callers and parse the chain once."""
    def __new__(cls, rows, actors):
        snapshot=super().__new__(cls,rows)
        snapshot.chain=tuple(accepted_records(rows,actors))
        return snapshot


def accepted_records(comments,actors=None):
    if isinstance(comments,_LiveComments):
        yield from comments.chain
        return
    prev=None
    reply=None
    replies={}
    for comment in comments:
        try:
            rec=parse(comment.get("body",""))
        except Block as exc:
            import sys
            print("HH1 ignored comment "+str(comment.get("id"))+": "+str(exc),file=sys.stderr)
            continue
        if not rec:
            continue
        if actors is not None:
            user=comment.get("user")
            login=user.get("login") if isinstance(user,dict) else None
            need(isinstance(login,str) and login.lower() in actors.get(rec["src"],()),
                 "unexpected HH1 author")
        if prev and prev["kind"]=="CLOSE":
            continue
        # A repeated reply can carry a different budget or SHA. Do not
        # silently discard evidence, even if the resend came on a later page.
        if rec["kind"] in ("RESULT","BLOCK") and rec["i"] in replies:
            need(comment["body"]==replies[rec["i"]],"conflicting HH1 replies; ARCH must reconcile")
            continue
        rec["comment_id"]=comment.get("id")
        try:
            if prev and {k:v for k,v in rec.items() if k!="comment_id"}=={k:v for k,v in prev.items() if k!="comment_id"}:
                continue
            expected=int(prev["i"])+1 if prev else 1
            predecessor=prev["i"] if prev else "-"
            need(int(rec["i"])==expected and rec.get("re")==predecessor,"unexpected HH1 sequence/predecessor")
            if not prev:
                need(rec["kind"]=="TASK","first HH1 must be TASK")
            if prev and prev["kind"] in ("TASK","CORRECTION"):
                need(rec["kind"] in ("RESULT","BLOCK") and rec["src"]=="OC" and rec["dst"]=="ARCH"
                     and rec["id"]==prev["id"] and rec["base"]==prev["base"],
                     "reply does not match pending task")
            elif rec["kind"] in ("RESULT","BLOCK"):
                raise Block("reply has no pending task")
            if rec["kind"] in VISUAL_NOTES:
                need(reply and rec["id"]==reply["id"] and rec["base"]==reply["base"]
                     and ("head" not in rec or rec["head"]==reply.get("head"))
                     and (rec["kind"]=="FEEDBACK" or reply["kind"]=="RESULT"),
                     "visual note does not match the current reply")
            else:
                if rec["kind"]=="CLOSE":
                    need(rec["src"]=="ARCH" and reply and rec["id"]==reply["id"] and rec["base"]==reply["base"],
                         "closure must come from ARCH for the current reply")
                reply=rec if rec["kind"] in ("RESULT","BLOCK") else None
                if reply:
                    replies[rec["i"]]=comment["body"]
            prev=rec
            yield rec,comment
        except Block as exc:
            import sys
            print("HH1 ignored comment "+str(comment.get("id"))+": "+str(exc),file=sys.stderr)


def latest_record(comments):
    prev=None
    for prev,_ in accepted_records(comments):
        pass
    return prev


def validate_lineage(root,comments,pid,*,current=None):
    # Use valid-chain progression (invalid comments are ignored as before).
    if current is None:
        current=read(root,".harness/packets/"+pid+".json")
    group=current.get("group_id",pid)
    first=last=None
    for rec,_ in accepted_records(comments):
        if rec["kind"] in ("TASK","CORRECTION"):
            first=first or rec
            if rec["id"]!=pid:
                last=rec
    for ref in {r["ref"] for r in (first,last) if r and r["id"]!=pid}:
        prior=read(root,ref)
        need(prior.get("group_id",prior["id"])==group,
             "correction cannot change group within active issue")


def pending(comments,actor,active,base,last=None):
    prev=reply=None
    for prev,_ in accepted_records(comments):
        if prev["kind"] in ("RESULT","BLOCK"):
            reply=prev
    if not prev:
        need(last is None,"live HH1 chain missing committed checkpoint; reconcile lookup")
        return {"status":"NO_PENDING_HANDOFF","next_actor":"ARCH","next_step":"CHECK_DISPATCH_AND_POST_MISSING_TASK"}
    if last is not None:
        need(int(prev["i"])>=int(last),"live HH1 chain older than committed checkpoint; reconcile lookup")
        if int(prev["i"])==int(last):
            return {"status":"NO_PENDING_HANDOFF","next_actor":"ARCH","latest":prev["i"],
                    "next_step":"RECONCILE_CONSUMED_RELAY_AND_ACTIVE_STATE"}
    need(prev["id"]==active,"live reply mismatches active packet; reconcile lookup")
    if prev["kind"]=="CLOSE":
        return {"status":"NO_PENDING_HANDOFF","next_actor":"ARCH","latest":prev["i"],
                "next_step":"RECONCILE_CLOSURE_AND_ACTIVE_STATE"}
    if prev["dst"]!=actor:
        step="CHECK_BRANCH_PR_CI_AND_LOCAL_ATTEMPT_BEFORE_REDIRECT" if prev["dst"]=="OC" else "REVIEW_LIVE_REPLY"
        return {"status":"NO_PENDING_HANDOFF","next_actor":prev["dst"],"latest":prev["i"],
                "comment_id":prev["comment_id"],"next_step":step}
    # Optional owner feedback cannot hide a still-unconsumed technical reply.
    if actor=="ARCH" and prev["kind"] in VISUAL_NOTES and (last is None or int(reply["i"])>int(last)):
        prev=reply
    if actor=="OC":
        need(prev["kind"] in ("TASK","CORRECTION"),"latest message is not implementation authorization")
        need(prev["base"]==base,"stale or mismatched task; do not execute")
    return {"status":"PENDING","message":prev,"next_actor":actor,
            "next_step":"CLAIM" if actor=="OC" else "REVIEW_LIVE_REPLY"}


def checkpoint_route(root,state):
    """Local hint only. Never convert a checkpoint into authority or acceptance."""
    status=state.get("status")
    if status in ("COMPLETE","RELEASED"):
        return dict(next_actor=None,next_step=None)
    if status=="ACTIVE":
        return dict(next_actor=None,next_step="CHECK_LIVE_HH1")
    if status in ("ONBOARDING","BLOCKED_ONBOARDING"):
        return dict(next_actor=state.get("next_actor") or "ARCH",next_step="RESUME_FIRST_INCOMPLETE_PREREQUISITE")
    if status=="BLOCKED":
        return dict(next_actor="ARCH",next_step="RECONCILE_BLOCK_AND_CORRECTION_BUDGET")
    if status=="VISUAL_PENDING" and state.get("next_actor")=="OWNER":
        return dict(next_actor="OWNER",next_step="REVIEW_EXACT_PREVIEW_AND_SCENARIOS")
    route=dict(next_actor="ARCH",next_step="CHECK_OPERATIONS_THEN_NEXT_GROUP" if status=="READY"
               else "CHECK_EVIDENCE_AND_RESUME_REVIEW")
    cp=state.get("checkpoint")
    if status!="READY" or not isinstance(cp,dict) or cp.get("kind")!="VISUAL_PENDING":
        return route
    # A partial review can be replayed after a decision unrelated to this flow.
    # Legacy checkpoints and mismatches require evidence lookup, never a guessed pass.
    route["next_step"]="CHECK_OPERATIONS_THEN_RECONCILE_REVIEW"
    pid,sha=cp.get("packet"),cp.get("integrated_sha")
    phase=state.get("phase")
    if not (state.get("next_actor")=="ARCH" and not any(state.get(k) is not None for k in ("active_packet","issue"))
            and phase in ("FRONTEND","INTEGRATION") and isinstance(pid,str) and ID.fullmatch(pid) and isinstance(sha,str)
            and SHA.fullmatch(sha) and sha!="0"*40):
        return route
    from .records import read_record
    try:
        group=read_record(root,"group",state.get("next_group"))
        if group.get("status")!="VISUAL_PENDING" or group.get("stage")!=phase or group.get("visual_required") is not True:
            return route
        path=".harness/packets/"+pid+".json"
        safe_file(root,path)
        q=read(root,path)
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError):
        # Missing or unreadable hints never authorize advancement.
        return route
    if not isinstance(q,dict) or q.get("stage")!=phase:
        return route
    scenarios=q.get("visual_scenarios")
    if (q.get("id")!=pid or q.get("group_id",pid)!=state.get("next_group") or q.get("status")!="APPROVED"
            or not isinstance(scenarios,list) or not scenarios or not all(isinstance(x,str) and x.strip() for x in scenarios)):
        return route
    prior=cp.get("reviewed")
    refs=prior.get("scenarios") if isinstance(prior,dict) and prior.get("sha")==sha else None
    if not isinstance(refs,dict):
        refs={}
    done=[s for s in scenarios if isinstance(refs.get(s),str) and refs[s].strip()]
    route["resume_review"]=dict(packet=pid,integrated_sha=sha,reviewed=done,
                                remaining=[s for s in scenarios if s not in done],evidence_ref=cp.get("evidence_ref"))
    route["next_step"]="CHECK_OPERATIONS_THEN_RESUME_REVIEW"
    return route


def live_comments(root):
    p=profile(root)
    state=read(root,".harness/state.json")
    issue=state.get("issue")
    need(type(issue) is int and issue>0,"active issue missing")
    repo=p["repository"]
    endpoint=f"repos/{repo}/issues/{issue}"
    obj=gh_json("api",endpoint)
    need(isinstance(obj,dict) and obj.get("state")=="open" and isinstance(obj.get("title"),str)
         and obj["title"].startswith("[HH1] ")
         and obj.get("number",issue)==issue and not obj.get("pull_request"),"active HH1 issue is not open")
    comments=[]
    for page in range(1,21):
        batch=gh_json("api",f"{endpoint}/comments?per_page=100&page={page}")
        need(isinstance(batch,list) and len(batch)<=100 and all(isinstance(row,dict) for row in batch),
             "invalid GitHub comments response")
        comments.extend(batch)
        if len(batch)<100 or len(comments)==obj.get("comments"):
            break
    else:
        raise Block("issue too large; architect reconcile at clean checkpoint")
    actors={k:{name.lower() for name in names} for k,names in p["actors"].items()} if p["schema"]==2 else None
    comments=_LiveComments(comments,actors)
    need(type(obj.get("comments")) is int and len(comments)==obj["comments"] and
         all(type(row.get("id")) is int and row["id"]>0 and isinstance(row.get("body"),str) for row in comments) and
         len({row["id"] for row in comments})==len(comments),
         "incomplete or changing issue comments; reconcile before continuing")
    # Validate the end of the read without fetching all comment bodies twice.
    end=gh_json("api",endpoint)
    keys=("id","number","state","title","comments","updated_at","pull_request")
    need(isinstance(end,dict) and all(end.get(k)==obj.get(k) for k in keys) and
         state==read(root,".harness/state.json"),"issue or state changed during lookup; reconcile before continuing")
    return state,comments


def claim_work(q, p=None):
    """Route a validated first claim without copying file bodies or gate definitions."""
    from .remote import floor
    keys=("title","allowed_paths","risk_floor","risks","acceptance","replacements","review_required","ui_scope")
    work={k:q[k] for k in keys if k in q}
    work["version"] = __version__
    level=floor(q)
    # Even a literal correction can inherit an obligation only named in a
    # scenario. Never shorten, merge or infer equivalence between criteria.
    fields=("architecture_refs","components","design_changes","visual_scenarios",
            "gate_ids","file_checks","new_components","group_id","depends_on")
    if p and p.get("frontend_mode") == "VISUAL":
        fields += ("out_of_scope",)
        work["focus"] = dict(q["focus"])
        level = work["focus"].pop("risk")
    if level:
        work["stage"]=q["stage"]
        work["effective_floor"]=level
        fields+=("start_files","requirements")
    for key in fields:
        if q.get(key):
            work[key]=q[key]
    # Preserve the original source for extensions without injecting arbitrary
    # notes into every claim. False/zero are meaningful extension values.
    known={"id","status","stage","approval_basis","publication","regression_phase",
           "contract_hashes","trial_only","requirements","start_files",*keys,*fields}
    if "focus" in work:
        known.add("focus")
    extra=sorted(q.keys()-known)
    if extra:
        work["consult_packet"]=extra
    return work


def relay_exhaustion(root,pid,state,comments,*,detail=""):
    """OC-only recovery: exhausted budget is a relay, not a local stop."""
    from . import proof, publication
    latest=latest_record(comments)
    if state.get("status")!="ACTIVE" or state.get("active_packet")!=pid or not latest or latest["id"]!=pid:
        return None
    need(int(latest["i"])>=int(state.get("last_consumed") or 0),"live HH1 chain older than committed checkpoint; reconcile lookup")
    if int(latest["i"])==int(state.get("last_consumed") or 0):
        return None
    if latest["src"]=="OC" and latest["kind"]=="BLOCK":
        return {"status":"BLOCK_ALREADY_POSTED","comment_id":latest["comment_id"],
                "sequence":latest["i"],"next_actor":"ARCH","next_step":"RECONCILE_BLOCK_AND_CORRECTION_BUDGET"}
    if latest["src"]!="ARCH" or latest["dst"]!="OC" or latest["kind"] not in ("TASK","CORRECTION"):
        return None
    sha=head(root)
    # Never send an old epoch's budget on a dispatch whose base is not local.
    if sha!=latest["base"] and not publication.ancestor(root,latest["base"],sha):
        return None
    validate_lineage(root,comments,pid)
    budget=proof.restore_correction_budget(root,pid,comments,latest["base"])
    count=proof.active_failures(budget)
    if not proof.budget_exhausted(budget):
        return None
    p=profile(root)
    publication.origin_check(root,p)
    need(publication.current_branch(root) in {p["branch"],publication.branch_name(p,pid,root)},
         "unexpected branch; preserve work and reconcile")
    body=("Technical correction budget exhausted (%d/3 active, %d/9 total, epoch %d). "
          "ARCH reconciliation required. Preserve the local worktree and any published candidate; "
          "no further implementation, verification or publication under this dispatch."
          %(count,len(set(budget["failures"])),budget["epoch"]))
    if detail:
        body+="\n"+detail
    result=post(root,pid,"BLOCK",body,expected_task=latest)
    return dict(result,status="BLOCK_POSTED" if result["status"]=="POSTED" else "BLOCK_ALREADY_POSTED",
                next_actor="ARCH",next_step="RECONCILE_BLOCK_AND_CORRECTION_BUDGET",technical_failures=count)


def recover_for_oc(root,pid):
    """Operational CLI recovery; check relay before dirty-work or delivery routing."""
    state=read(root,".harness/state.json")
    if state.get("status")!="ACTIVE":
        return dict(status="NO_PENDING_HANDOFF",state=state.get("status"),**checkpoint_route(root,state))
    need(state.get("active_packet")==pid,"recovery packet mismatch; preserve work and check current state")
    state,comments=live_comments(root)
    latest=latest_record(comments)
    if latest and latest["kind"]=="CLOSE":
        return pending(comments,"OC",pid,None,state.get("last_consumed"))
    if latest and latest["id"]!=pid and int(latest["i"])>int(state.get("last_consumed") or 0):
        dirty=bool(git(root,"status","--porcelain","--untracked-files=all").strip())
        step="REVIEW_LIVE_REPLY" if latest["dst"]=="ARCH" else (
            "PRESERVE_WORK_AND_RECONCILE" if dirty else "SYNC_THEN_CLAIM")
        return dict(status="PACKET_CHANGED",previous=pid,packet=latest["id"],latest=latest["i"],
                    comment_id=latest["comment_id"],base=latest["base"],dirty=dirty,
                    next_actor="ARCH" if dirty else latest["dst"],next_step=step)
    blocked=relay_exhaustion(root,pid,state,comments)
    if blocked is not None:
        return blocked
    if (not latest or latest["kind"] not in ("TASK","CORRECTION")
            or int(latest["i"])<=int(state.get("last_consumed") or 0)):
        return pending(comments,"OC",pid,None,state.get("last_consumed"))
    from .publication import recover
    return recover(root,pid,latest)


def diagnose_dispatch(root,state,task):
    """One read-only observation on an unchanged dispatch, never a claim or a poll."""
    from . import publication, ci
    p=profile(root)
    need(p["schema"]==2,"diagnose requires profile 2; inspect the legacy publication policy manually")
    check_origin(root,p)
    base=task["base"]
    need(head(root)==publication.remote_head(root,p["branch"])==base,
         "dispatch base changed; ARCH reconcile before redirecting")
    branch=publication.branch_name(p,task["id"],root)
    sha=publication.remote_head(root,branch)
    pr=publication.topic_pr(p,branch,sha,base)
    snapshot=dict(issue=state["issue"],sequence=task["i"],branch=branch,head=sha,
                  pr=pr["number"] if pr else None,ci=None)
    if sha in (None,base):
        need(pr is None,"empty publication PR; reconcile with ARCH")
        return dict(diagnosis=snapshot,next_actor="ARCH",next_step="CHECK_LOCAL_ATTEMPT_OR_REQUEST_RECOVERY_OUTPUT")
    step="RECOVER_AND_COMPLETE_PR"
    if pr:
        checked=ci.check(root,sha,branch,"pull_request")
        snapshot["ci"]=checked
        step={"PENDING":"RESUME_DELIVERY_AFTER_CI_CHANGE","SUCCESS":"RECOVER_AND_DELIVER_EXACT_HEAD",
              "FAILURE":"RECOVER_AND_DIAGNOSE_FAILED_JOB"}[checked["status"]]
    need(publication.remote_head(root,branch)==sha and publication.remote_head(root,p["branch"])==base,
         "candidate or base changed during diagnosis; reconcile")
    return dict(diagnosis=snapshot,next_actor="OC",next_step=step)


def live(root,actor,claim=False,*,restore_work=False,diagnose=False):
    need(not diagnose or (actor=="ARCH" and not claim),"--diagnose requires ARCH without a claim")
    if claim:
        development_root(root)
    need(not restore_work or (claim and actor=="OC"),"--restore-work requires an OC claim")
    state=read(root,".harness/state.json")
    if state.get("status")!="ACTIVE":
        return dict(status="NO_PENDING_HANDOFF",state=state.get("status"),**checkpoint_route(root,state))
    state,comments=live_comments(root)
    latest=latest_record(comments)
    validate_lineage(root,comments,state["active_packet"])
    if actor=="OC" and claim:
        blocked=relay_exhaustion(root,state["active_packet"],state,comments)
        if blocked is not None:
            return blocked
    sha=head(root)
    last=state.get("last_consumed")
    if (actor=="OC" and latest and latest["kind"] in ("TASK","CORRECTION")
            and int(latest["i"])>int(last or 0) and latest["id"]==state["active_packet"] and latest["base"]!=sha):
        from .publication import recover
        observed=recover(root,latest["id"],latest)
        if observed["status"] in ("COMMITTED_LOCAL","PUBLISHED","SYNC_REQUIRED","RESUME_WORKTREE"):
            return observed
    result=pending(comments,actor,state["active_packet"],sha,last)
    if actor=="ARCH" and result.get("next_actor")=="OC" and latest and latest["kind"] in ("TASK","CORRECTION"):
        result["dispatch"]={k:latest[k] for k in ("id","base","comment_id")}
        if diagnose:
            result.update(diagnose_dispatch(root,state,latest))
    if claim and result["status"]=="PENDING":
        need(actor=="OC","only OC claims implementation")
        task=result["message"]
        adaptive=profile(root)["schema"]==2
        if adaptive:
            from .publication import recover
            observed=recover(root,task["id"],task,include_step=False)
            if observed["status"]=="PUBLISHED":
                return observed
        path=".harness/.run/"+task["id"]+"/handoff.json"
        record={"issue":state["issue"],"sequence":task["i"],"comment_id":task["comment_id"],
                "base":task["base"],"packet":task["id"]}
        if (root/path).is_file() and read(root,path)==record:
            result["status"]="RESUME_PENDING"
            from .proof import resume_step
            result["next_step"]=resume_step(root,task["id"])
            if restore_work and adaptive:
                from .project import packet
                p,q,_=packet(root,task["id"])
                result["work"]=claim_work(q,p)
        else:
            if adaptive:
                p,q=work_packet(root,task["id"])
                result["work"]=claim_work(q,p)
            write(root,path,record)
            result["next_step"]="IMPLEMENT_APPROVED_SCOPE"
    return result


def dispatch_header(pid,base,previous=None):
    need(ID.fullmatch(pid) and SHA.fullmatch(base),"invalid dispatch identity")
    need(previous is None or (previous["dst"]=="ARCH" and previous["kind"] in ("RESULT","BLOCK",*VISUAL_NOTES)),
         "previous directed task must be resolved before dispatch")
    seq=str(int(previous["i"])+1).zfill(3) if previous else "001"
    re_id=previous["i"] if previous else "-"
    kind="CORRECTION" if previous else "TASK"
    return f"HH1|i={seq}|src=ARCH|dst=OC|kind={kind}|re={re_id}|id={pid}|base={base}|ref=.harness/packets/{pid}.json"


def work_packet(root,pid,*,require_clean=True):
    """ARCH emission and the first profile-2 claim use the same executable checks."""
    from .project import packet
    from .gates import plan_for_packet
    from .remote import floor, critical_coverage
    p,q,gates=packet(root,pid,require_clean=require_clean)
    plan=plan_for_packet(root,p,q,gates)
    if p["schema"]==2:
        need(all(gates[i]["ci"] for i in q.get("gate_ids",[])),
             "selected gate unavailable remotely; ARCH must revise gate_ids")
        if floor(q)==3 or (p.get("frontend_mode")=="VISUAL" and q["focus"]["kind"]=="CRITICAL"):
            critical_coverage(p,plan)
    return p,q


def emit_task(root,pid):
    """Read-only preflight. Do not publish or infer structural CI success."""
    from . import proof, publication
    development_root(root)
    base=head(root)
    p,q=work_packet(root,pid)
    check_origin(root,p)
    state,comments=live_comments(root)
    need(state.get("status")=="ACTIVE" and state.get("active_packet")==pid
         and state.get("next_actor")=="OC","ARCH must commit ACTIVE for this packet with OC next")
    previous=reply=None
    for previous,_ in accepted_records(comments):
        if previous["kind"] in ("RESULT","BLOCK"):
            reply=previous["i"]
    validate_lineage(root,comments,pid,current=q)
    last=state.get("last_consumed")
    need(last is None or (previous and int(previous["i"])>=int(last)),
         "missing committed checkpoint; check live issue before dispatch")
    need(last==reply,"ARCH must consume the latest technical reply before dispatch")
    need(head(root)==base==publication.remote_head(root,p["branch"]),
         "dispatch base changed; reconcile the approved branch before posting")
    identity=dict(version=__version__,repository=p["repository"],branch=p["branch"],issue=state["issue"])
    if previous and previous["dst"]=="OC" and previous["id"]==pid and previous["base"]==base:
        need(previous["kind"] in ("TASK","CORRECTION") and int(previous["i"])>int(last or 0),
             "consumed dispatch or closed relay; reconcile before redirecting")
        return dict(identity,status="ALREADY_DISPATCHED",sequence=previous["i"],comment_id=previous["comment_id"],base=base)
    _,budget=proof.correction_count(root,pid,base,dispatch_comments=comments)
    need(not proof.budget_exhausted(budget),"ARCH must reconcile the exhausted correction budget before dispatch")
    return dict(identity,status="HEADER_READY",header=dispatch_header(pid,base,previous))


def header(task,kind,head_sha=None):
    need(task["kind"] in ("TASK","CORRECTION") and task["src"]=="ARCH" and task["dst"]=="OC",
         "reply requires directed implementation task")
    need(kind in ("RESULT","BLOCK"),"invalid OC reply kind")
    fields=[("i",str(int(task["i"])+1).zfill(3)),("src","OC"),("dst","ARCH"),
            ("kind",kind),("re",task["i"]),("id",task["id"]),("base",task["base"])]
    if kind=="RESULT":
        need(isinstance(head_sha,str) and SHA.fullmatch(head_sha),"exact result SHA required")
        fields.append(("head",head_sha))
    fields.append(("ref",task["ref"]))
    line="HH1|"+"|".join(k+"="+v for k,v in fields)
    parse(line)
    return line


def post(root,pid,kind,body,*,observed=None,checked=None,expected_task=None):
    """Reply once to the current task. Actual result evidence is checked first."""
    from . import publication, ci, proof
    p=profile(root)
    state,comments=live_comments(root)
    need(state.get("active_packet")==pid,"packet not active")
    chain=list(accepted_records(comments))
    task=chain[-1][0] if chain else None
    need(task and task["id"]==pid,"live packet mismatch")
    if expected_task is not None:
        need(task==expected_task or
             (task["src"]=="OC" and task["kind"]==kind and chain[-2][0]==expected_task),
             "dispatch changed before reply; reconcile")
    following = "REVIEW_LIVE_REPLY" if kind=="RESULT" else "RECONCILE_BLOCK_AND_CORRECTION_BUDGET"
    if task["src"]=="OC" and task["kind"]==kind:
        if kind=="RESULT" and observed is not None:
            need(task["head"]==observed["head"],"another result already posted; reconcile the candidate")
        return {"status":"ALREADY_POSTED","comment_id":task["comment_id"],"sequence":task["i"],
                "next_actor":"ARCH","next_step":following}
    need(state.get("status")=="ACTIVE","packet is not executable")
    need(int(task["i"])>int(state.get("last_consumed") or 0),"task already consumed or stale")
    # A manual BLOCK after a restart must include previous accepted replies.
    # The first task has no earlier replies to merge.
    if int(task["i"])>1:
        validate_lineage(root,comments,pid)
        budget=proof.restore_correction_budget(root,pid,comments,task["base"])
    else:
        budget=proof.correction_snapshot(root,pid,task["base"])
    sha=None
    if kind=="RESULT":
        need(not proof.budget_exhausted(budget),
             "technical budget exhausted; publish directed BLOCK instead")
        observed=observed or publication.recover(root,pid,task)
        need(observed.get("status")=="PUBLISHED" and observed.get("base")==task["base"],"exact reviewed task commit not published")
        need(publication.remote_head(root,observed["branch"])==observed["head"],"publication branch advanced before RESULT; reconcile")
        sha=observed["head"]
        event="pull_request" if p["publication"]=="PR" else "push"
        checked=checked or ci.check(root,sha,observed["branch"],event)
        need(checked["sha"]==sha and checked["branch"]==observed["branch"] and
             checked.get("event")==event==observed.get("ci_event",event),"CI evidence identity mismatch")
        need(checked["status"]=="SUCCESS","exact CI not successful: "+checked["status"])
        prefix="GATES_PASS; QA APPROVED; CI SUCCESS"
        if p["schema"]==2:
            from .remote import qualify
            observed=qualify(root,p,pid,observed,checked)
            prefix="REMOTE CI SUCCESS / QA "+observed["qa"]+" / NOT MERGED"
        body=prefix+"\n"+json.dumps(checked,ensure_ascii=False)+"\n"+json.dumps(observed,ensure_ascii=False)+"\n"+body
    need(isinstance(body,str) and redact(body)==body and len(body)<=10000 and not any(x.startswith(("HH1|","HH1-BUDGET ")) for x in body.splitlines()),
         "reply must be compact evidence/preview details, not another handoff")
    line=header(task,kind,sha)
    # Keep the 2.6.2 wire format. ARCH-only resolutions and reconciliation
    # evidence remain in the committed group, never in the OC relay.
    snapshot={k:v for k,v in budget.items() if k in ("group","epoch","failures")}
    body="HH1-BUDGET "+json.dumps(snapshot,separators=(",",":"))+"\n"+body
    payload=line+"\n\n"+body
    failure=None
    receipt=None
    try:
        result=gh_json("api","--method","POST",f"repos/{p['repository']}/issues/{state['issue']}/comments",
                       "-f","body="+payload)
        if isinstance(result,dict) and result.get("body")==payload:
            receipt=result.get("id")
    except (Block,OSError,ValueError,subprocess.SubprocessError) as exc:
        failure=exc
    # The server may echo a comment outside the accepted chain, or lose the
    # response after accepting it. Confirm either case once. Never replay here.
    fresh,rows=live_comments(root)
    chain=list(accepted_records(rows))
    if (fresh!=state or len(chain)<2 or chain[-2][0]!=task or chain[-1][1]["body"]!=payload):
        if failure is not None:
            raise failure
        raise Block("HH1 reply unconfirmed; check live chain before retry")
    last=chain[-1][0]
    response={"status":"POSTED" if receipt==last["comment_id"] else "ALREADY_POSTED",
              "comment_id":last["comment_id"],"sequence":last["i"],"next_actor":"ARCH","next_step":following}
    if kind=="RESULT" and p["schema"]==2:
        response["qualification"]=observed
    return response
