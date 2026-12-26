"""Live issue relay, task checkpoint and deterministic replies."""
from __future__ import annotations

import subprocess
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


def accepted_records(comments):
    prev=None
    reply=None
    for comment in comments:
        try:
            rec=parse(comment.get("body",""))
            if not rec:
                continue
            rec["comment_id"]=comment.get("id")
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
                reply=rec if rec["kind"] in ("RESULT","BLOCK") else None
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


def validate_lineage(root,comments,pid):
    # Use valid-chain progression (invalid comments are ignored as before).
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
        return {"status":"NO_PENDING_HANDOFF"}
    if last is not None:
        need(int(prev["i"])>=int(last),"live HH1 chain older than committed checkpoint; reconcile lookup")
    if prev["dst"]!=actor or prev["i"]==last:
        return {"status":"NO_PENDING_HANDOFF","next_actor":prev["dst"],"latest":prev["i"]}
    # Optional owner feedback cannot hide a still-unconsumed technical reply.
    if actor=="ARCH" and prev["kind"] in VISUAL_NOTES and (last is None or int(reply["i"])>int(last)):
        prev=reply
    if actor=="ARCH" and prev["kind"] in ("RESULT","BLOCK",*VISUAL_NOTES):
        need(prev["id"]==active,"live reply mismatches active packet; reconcile lookup")
    if actor=="OC":
        need(prev["kind"] in ("TASK","CORRECTION"),"latest message is not implementation authorization")
        need(prev["id"]==active and prev["base"]==base,"stale or mismatched task; do not execute")
    return {"status":"PENDING","message":prev}


def live_comments(root):
    p=profile(root)
    state=read(root,".harness/state.json")
    issue=state.get("issue")
    need(type(issue) is int and issue>0,"active issue missing")
    repo=p["repository"]
    obj=gh_json("api",f"repos/{repo}/issues/{issue}")
    need(obj.get("state")=="open" and obj.get("title","").startswith("[HH1] "),"active HH1 issue is not open")
    comments=[]
    for page in range(1,21):
        batch=gh_json("api",f"repos/{repo}/issues/{issue}/comments?per_page=100&page={page}")
        need(isinstance(batch,list),"invalid GitHub comments response")
        if p["schema"]==2:
            for item in batch:
                if item.get("body","").startswith("HH1|"):
                    try:
                        record=parse(item["body"])
                    except Block:
                        continue
                    login=(item.get("user") or {}).get("login")
                    need(isinstance(login,str) and login.lower() in {x.lower() for x in p["actors"].get(record["src"],[])},
                         "unexpected HH1 author")
        comments.extend(batch)
        if len(batch)<100:
            break
    else:
        raise Block("issue too large; architect reconcile at clean checkpoint")
    return state,comments


def claim_work(q):
    """Route a validated first claim without copying file bodies or gate definitions."""
    from .remote import floor
    keys=("title","allowed_paths","risk_floor","risks","acceptance","replacements","review_required","ui_scope")
    work={k:q[k] for k in keys if k in q}
    level=floor(q)
    if level:
        work["stage"]=q["stage"]
        work["effective_floor"]=level
        for key in ("start_files","requirements","architecture_refs","components",
                    "design_changes","visual_scenarios","gate_ids"):
            if q.get(key):
                work[key]=q[key]
        # Explicitly point back to material that is not in this summary.
        extra=[key for key in ("file_checks","new_components") if q.get(key)]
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
    if latest["src"]=="OC" and latest["kind"]=="BLOCK":
        return {"status":"BLOCK_ALREADY_POSTED","comment_id":latest["comment_id"],
                "sequence":latest["i"],"next_actor":"ARCH"}
    if latest["src"]!="ARCH" or latest["dst"]!="OC" or latest["kind"] not in ("TASK","CORRECTION") or latest["i"]==state.get("last_consumed"):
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
                next_actor="ARCH",technical_failures=count)


def recover_for_oc(root,pid):
    """Operational CLI recovery; check relay before dirty-work or delivery routing."""
    state=read(root,".harness/state.json")
    if state.get("status")=="ACTIVE" and state.get("active_packet")==pid:
        state,comments=live_comments(root)
        blocked=relay_exhaustion(root,pid,state,comments)
        if blocked is not None:
            return blocked
    from .publication import recover
    return recover(root,pid)


def live(root,actor,claim=False,*,restore_work=False):
    if claim:
        development_root(root)
    need(not restore_work or (claim and actor=="OC"),"--restore-work requires an OC claim")
    state=read(root,".harness/state.json")
    if state.get("status")!="ACTIVE":
        return {"status":"NO_PENDING_HANDOFF","state":state.get("status")}
    state,comments=live_comments(root)
    latest=latest_record(comments)
    validate_lineage(root,comments,state["active_packet"])
    if actor=="OC" and claim:
        blocked=relay_exhaustion(root,state["active_packet"],state,comments)
        if blocked is not None:
            return blocked
    if actor=="OC" and latest and latest["dst"]=="OC" and latest["id"]==state["active_packet"] and latest["base"]!=head(root):
        from .publication import recover
        observed=recover(root,latest["id"],latest)
        if observed["status"] in ("COMMITTED_LOCAL","PUBLISHED"):
            return observed
    result=pending(comments,actor,state["active_packet"],head(root),state.get("last_consumed"))
    if actor=="ARCH" and result.get("next_actor")=="OC" and latest and latest["kind"] in ("TASK","CORRECTION"):
        result["dispatch"]={k:latest[k] for k in ("id","base","comment_id")}
        result["next_step"]="CHECK_BRANCH_PR_CI_AND_LOCAL_ATTEMPT_BEFORE_REDIRECT"
    if claim and result["status"]=="PENDING":
        need(actor=="OC","only OC claims implementation")
        task=result["message"]
        if profile(root)["schema"]==2:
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
            if restore_work and profile(root)["schema"]==2:
                from .project import packet
                _,q,_=packet(root,task["id"])
                result["work"]=claim_work(q)
        else:
            if profile(root)["schema"]==2:
                need(not changed_names(root),"preserve unrelated changes before claiming")
                from .project import packet
                from .gates import plan_for_packet
                p,q,gates=packet(root,task["id"])
                plan_for_packet(root,p,q,gates)
                result["work"]=claim_work(q)
            write(root,path,record)
    return result


def dispatch_header(pid,base,previous=None):
    need(ID.fullmatch(pid) and SHA.fullmatch(base),"invalid dispatch identity")
    need(previous is None or (previous["dst"]=="ARCH" and previous["kind"] in ("RESULT","BLOCK",*VISUAL_NOTES)),
         "previous directed task must be resolved before dispatch")
    seq=str(int(previous["i"])+1).zfill(3) if previous else "001"
    re_id=previous["i"] if previous else "-"
    kind="CORRECTION" if previous else "TASK"
    return f"HH1|i={seq}|src=ARCH|dst=OC|kind={kind}|re={re_id}|id={pid}|base={base}|ref=.harness/packets/{pid}.json"


def emit_task(root,pid):
    """Build the exact header; architect can use this or construct it via GitHub."""
    from .project import packet
    packet(root,pid,execution=False)
    state,comments=live_comments(root)
    previous=latest_record(comments)
    validate_lineage(root,comments,pid)
    if previous and previous["dst"]=="OC" and previous["id"]==pid and previous["base"]==head(root):
        return {"status":"ALREADY_DISPATCHED","sequence":previous["i"]}
    return {"status":"HEADER_READY","header":dispatch_header(pid,head(root),previous)}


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
    task=latest_record(comments)
    need(task and task["id"]==pid,"live packet mismatch")
    if expected_task is not None:
        need(task==expected_task or
             (task["src"]=="OC" and task["kind"]==kind and task["re"]==expected_task["i"]
              and task["base"]==expected_task["base"]),"dispatch changed before reply; reconcile")
    if task["src"]=="OC" and task["kind"]==kind:
        return {"status":"ALREADY_POSTED","comment_id":task["comment_id"],"sequence":task["i"]}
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
        checked=checked or ci.check(root,sha,observed["branch"],"pull_request" if p["publication"]=="PR" else "push")
        need(checked["sha"]==sha and checked["branch"]==observed["branch"],"CI evidence identity mismatch")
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
    try:
        result=gh_json("api","--method","POST",f"repos/{p['repository']}/issues/{state['issue']}/comments",
                       "-f","body="+payload)
        need(result.get("id") and result.get("body")==payload,"GitHub reply readback mismatch")
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        # A lost response can follow a successful write. Never repeat the POST here.
        fresh,rows=live_comments(root)
        last=latest_record(rows)
        if (fresh.get("issue")!=state["issue"] or fresh.get("active_packet")!=pid or
                not last or last["i"]!=parse(line)["i"] or
                not any(r.get("id")==last["comment_id"] and r.get("body")==payload for r in rows)):
            raise
        return {"status":"ALREADY_POSTED","comment_id":last["comment_id"],
                "sequence":last["i"],"next_actor":"ARCH"}
    response={"status":"POSTED","comment_id":result["id"],"sequence":parse(line)["i"],"next_actor":"ARCH"}
    if kind=="RESULT" and p["schema"]==2:
        response["qualification"]=observed
    return response
