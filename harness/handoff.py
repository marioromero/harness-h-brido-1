"""Live issue relay, task checkpoint and deterministic replies."""
from __future__ import annotations

import subprocess
from .common import *


def gh_json(*args):
    p = subprocess.run(["gh",*args],capture_output=True,timeout=30,check=False)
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
         fields.get("kind") in ("TASK","CORRECTION","RESULT","BLOCK","FEEDBACK","VISUAL_PENDING","ACCEPT","CLOSE")
         and ID.fullmatch(fields.get("id","")) and SHA.fullmatch(fields.get("base",""))
         and fields.get("ref")==".harness/packets/"+fields["id"]+".json",
         "invalid HH1 identity or routing")
    if fields["kind"] in ("TASK","CORRECTION"):
        need((fields["src"],fields["dst"])==("ARCH","OC"),"invalid implementation routing")
    if fields["kind"]=="RESULT":
        need((fields["src"],fields["dst"])==("OC","ARCH") and SHA.fullmatch(fields.get("head","")),"invalid result routing")
    return fields


def latest_record(comments):
    records=[]
    for comment in comments:
        rec=parse(comment.get("body",""))
        if rec:
            rec["comment_id"]=comment.get("id")
            records.append(rec)
    if not records:
        return None
    prev=None
    seen=set()
    for rec in records:
        need(rec["i"] not in seen,"duplicate HH1 sequence")
        if prev:
            need(int(rec["i"])==int(prev["i"])+1 and rec.get("re")==prev["i"],"broken HH1 predecessor chain")
        else:
            need(int(rec["i"])==1 and rec.get("re")=="-","HH1 initial sequence invalid")
        seen.add(rec["i"])
        prev=rec
    return prev


def pending(comments,actor,active,base,last=None):
    prev=latest_record(comments)
    if not prev:
        return {"status":"NO_PENDING_HANDOFF"}
    if prev["dst"]!=actor or prev["i"]==last:
        return {"status":"NO_PENDING_HANDOFF","next_actor":prev["dst"],"latest":prev["i"]}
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
        comments.extend(batch)
        if len(batch)<100:
            break
    else:
        raise Block("issue too large; architect reconcile at clean checkpoint")
    return state,comments


def live(root,actor,claim=False):
    state=read(root,".harness/state.json")
    if state.get("status")!="ACTIVE":
        return {"status":"NO_PENDING_HANDOFF","state":state.get("status")}
    state,comments=live_comments(root)
    result=pending(comments,actor,state["active_packet"],head(root),state.get("last_consumed"))
    if claim and result["status"]=="PENDING":
        need(actor=="OC","only OC claims implementation")
        task=result["message"]
        path=".harness/.run/"+task["id"]+"/handoff.json"
        record={"issue":state["issue"],"sequence":task["i"],"comment_id":task["comment_id"],
                "base":task["base"],"packet":task["id"]}
        if (root/path).is_file() and read(root,path)==record:
            result["status"]="RESUME_PENDING"
        else:
            write(root,path,record)
    return result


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


def post(root,pid,kind,body):
    """Reply once to the current task. Actual result evidence is checked first."""
    from . import publication, ci
    p=profile(root)
    state,comments=live_comments(root)
    need(state.get("active_packet")==pid,"packet not active")
    task=latest_record(comments)
    need(task and task["id"]==pid,"live packet mismatch")
    if task["src"]=="OC" and task["kind"]==kind:
        return {"status":"ALREADY_POSTED","comment_id":task["comment_id"],"sequence":task["i"]}
    need(state.get("status")=="ACTIVE","packet is not executable")
    sha=None
    if kind=="RESULT":
        observed=publication.recover(root,pid,task)
        need(observed.get("status")=="PUBLISHED","exact reviewed commit not published")
        sha=observed["head"]
        checked=ci.check(root,sha,observed["branch"],"pull_request" if p["publication"]=="PR" else "push")
        need(checked["status"]=="SUCCESS","exact CI not successful: "+checked["status"])
        body="GATES_PASS; QA APPROVED; CI SUCCESS\n"+json.dumps(checked,ensure_ascii=False)+"\n"+json.dumps(observed,ensure_ascii=False)+"\n"+body
    need(isinstance(body,str) and len(body)<=10000 and not any(x.startswith("HH1|") for x in body.splitlines()),
         "reply must be compact evidence/preview details, not another handoff")
    line=header(task,kind,sha)
    result=gh_json("api","--method","POST",f"repos/{p['repository']}/issues/{state['issue']}/comments",
                   "-f","body="+line+"\n\n"+body)
    need(result.get("id") and result.get("body")==line+"\n\n"+body,"GitHub reply readback mismatch")
    return {"status":"POSTED","comment_id":result["id"],"sequence":parse(line)["i"]}
