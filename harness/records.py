"""Small per-ID canonical records; compact ordered indexes contain no evidence."""
from __future__ import annotations
from .common import *

KINDS={"requirement":("requirements","items","requirements"),
       "group":("roadmap","groups","groups"),
       "decision":("decisions","items","decisions")}
RETIRED=frozenset({"CANCELLED","DEFERRED","SUPERSEDED"})


def index(root,kind):
    need(kind in KINDS,"unknown record kind")
    filename,key,_=KINDS[kind]
    data=read(root,".harness/"+filename+".json")
    rows=data[key]
    need(isinstance(rows,list),"invalid "+kind+" index")
    if data.get("schema")==2:
        need(all(isinstance(r,str) and ID.fullmatch(r) for r in rows)
             and len(rows)==len(set(rows)),"invalid/duplicate "+kind+" index ID")
        return rows
    # Initial 1.0 templates used inline records. Read them for existing
    # projects; new projects always use the small per-ID schema.
    need(data.get("schema")==1 and all(isinstance(r,dict) and ID.fullmatch(r.get("id","")) for r in rows),
         "invalid "+kind+" index")
    ids=[r["id"] for r in rows]
    need(len(ids)==len(set(ids)),"duplicate "+kind+" ID")
    return rows


def read_record(root,kind,identifier):
    need(isinstance(identifier,str) and ID.fullmatch(identifier),"invalid "+kind+" ID")
    rows=index(root,kind)
    if rows and isinstance(rows[0],dict):
        matches=[r for r in rows if r["id"]==identifier]
        need(len(matches)==1,"unknown "+kind+" ID")
        return matches[0]
    need(identifier in rows,"unknown "+kind+" ID")
    _,_,directory=KINDS[kind]
    record=read(root,".harness/"+directory+"/"+identifier+".json")
    need(isinstance(record,dict) and record.get("id")==identifier,"record identity mismatch: "+identifier)
    return record


def records(root,kind):
    rows=index(root,kind)
    if not rows or isinstance(rows[0],dict):
        return rows
    _,_,directory=KINDS[kind]
    result=[]
    for identifier in rows:
        row=read(root,".harness/"+directory+"/"+identifier+".json")
        need(isinstance(row,dict) and row.get("id")==identifier,"record identity mismatch: "+identifier)
        result.append(row)
    return result


def scope_decision(root,row,kind):
    did=row.get("scope_decision","")
    need(isinstance(did,str) and ID.fullmatch(did),"scope change needs approved decision: "+row["id"])
    d=read_record(root,"decision",did)
    need(d.get("status")=="APPROVED" and d.get("actor")=="OWNER" and d.get("receipt")
         and d.get("observed_at") and d.get("reason")
         and row["id"] in d.get("affected_"+("requirements" if kind=="requirement" else "groups"),[])
         and d.get("changes",{}).get(row["id"])==row["status"],"scope decision does not authorize "+row["id"])
    return d


def group_evidence(root,row):
    # In schema 2 the full receipt lives in one dedicated file. Legacy inline
    # evidence is accepted only for an explicitly legacy roadmap.
    ref=row.get("evidence_ref")
    if ref:
        expected="docs/work/evidence/"+row["id"]+"/ACCEPTANCE.json"
        need(ref==expected and root is not None,"invalid group evidence reference")
        e=read(root,ref)
        need(e.get("group_id")==row["id"],"group evidence identity mismatch")
        return e
    if root is not None:
        need(read(root,".harness/roadmap.json").get("schema")==1,"group evidence_ref required")
    return row.get("evidence") or {}
