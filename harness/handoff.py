"""Read-only live issue relay validation, without exposing credentials."""
from __future__ import annotations

import subprocess
from .common import *


def gh_json(*args):
    p = subprocess.run(["gh",*args],capture_output=True,timeout=30,check=False)
    need(p.returncode==0,"GitHub CLI request failed; verify authentication/connectivity")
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


def pending(comments,actor,active,base,last=None):
    records=[]
    for comment in comments:
        rec=parse(comment.get("body",""))
        if rec:
            rec["comment_id"]=comment.get("id")
            records.append(rec)
    if not records:
        return {"status":"NO_PENDING_HANDOFF"}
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
    if prev["dst"]!=actor or prev["i"]==last:
        return {"status":"NO_PENDING_HANDOFF","next_actor":prev["dst"],"latest":prev["i"]}
    if actor=="OC":
        need(prev["kind"] in ("TASK","CORRECTION"),"latest message is not implementation authorization")
        need(prev["id"]==active and prev["base"]==base,"stale or mismatched task; do not execute")
    return {"status":"PENDING","message":prev}


def live(root,actor):
    p=profile(root)
    state=read(root,".harness/state.json")
    if state.get("status")!="ACTIVE":
        return {"status":"NO_PENDING_HANDOFF","state":state.get("status")}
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
    return pending(comments,actor,state["active_packet"],head(root),state.get("last_consumed"))
