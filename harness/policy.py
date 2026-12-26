"""Checks for approved project decisions. References require external observation."""
from .common import *
from .records import RETIRED


def model(p,role,available,reason=None,failed=None):
    policy=p["model_policy"]
    need(role in ("primary","implementer","explorer","reviewer"),"unknown role")
    need(reason in (None,"QUOTA","UNAVAILABLE","CAPABILITY"),"diagnose tool failure separately")
    for tier in ("free","paid"):
        if tier=="paid" and not (reason and failed):
            break
        for entry in policy[tier]:
            name=entry["name"]
            if name not in available or name==failed or role not in entry["roles"]:
                continue
            if tier=="paid":
                need(any(x["name"]==failed and role in x["roles"] for x in policy["free"])
                     and entry.get("authorization") and entry.get("budget_confirmed") is True,
                     "paid fallback not authorized within budget")
            return dict(recommendation=name,tier=tier,applied=False)
    raise Block("no confirmed suitable model; preserve checkpoint and consult owner")


def database(db):
    need(db and all(db.get(k) for k in ("engine","server","connection_receipt","permissions_receipt","target")),
         "verify actual MCP installation, target and connection")
    need(db["environment"]=="TEST" and db["synthetic"] is True and db["read_only"] is True
         and db["ddl"] is False,"MCP requires synthetic read-only test connection")
    owned,external=db["owned"],db["external"]
    need(isinstance(owned,list) and isinstance(external,list) and
         all(isinstance(t,str) and t and t==t.casefold() for t in owned+external)
         and not set(owned)&set(external),"ambiguous table ownership")


def operation(db,observed,action,tables):
    database(db)
    need(action in ("migrate","seed") and tables and set(tables)<=set(db["owned"]),
         "unknown or external table")
    need(observed["target"]==db["target"] and observed["environment"]=="TEST"
         and observed["disposable"] is True and observed["separate_writer"] is True
         and observed["authorization"] and observed["ownership_receipt"],
         "target, ownership or authorization uncertain")
    return "TEST_PREFLIGHT_ONLY"


def stack(t):
    spec=t["stack"]
    need(all(isinstance(spec.get(k),str) and spec[k].strip() for k in
             ("framework","version","language","runtime","components","imports_props","build")),
         "missing approved UI stack")
    return spec


def export_check(d):
    t=d["triage"]
    proof=d["export"]
    need(proof["observed_stack"]==stack(t) and proof["dependencies"]==t["dependencies"]
         and proof["build_receipt"] and proof["keyboard_receipt"] and proof["day"] and proof["night"],
         "export incompatible or unchecked; adapt with approval and rebuild")


def accepted_scope(root,row,q):
    """An old packet can lose only obligations explicitly retired by the owner."""
    from .records import RETIRED, read_record, scope_decision
    for key,kind in (("requirements","requirement"),("depends_on","group")):
        accepted=set(q.get(key,[]))
        current=set(row[key])
        need(current<=accepted,"receipt does not cover current "+key+" for "+row["id"])
        for identifier in accepted-current:
            old=read_record(root,kind,identifier)
            need(old["status"] in RETIRED,"receipt scope changed without retirement: "+identifier)
            scope_decision(root,old,kind)


def visual_contract(row,q):
    """Enforce the same declared obligation at dispatch and on the immutable packet."""
    if q.get("ui_scope")=="DESIGN":
        need(row.get("visual_required") is True,"UI DESIGN requires owner visual acceptance")


def arch_review(e,required=None):
    """Validate a reference to ARCH's judgment, never infer it from technical QA."""
    a=e.get("arch_ux")
    need(isinstance(a,dict) and a.get("actor")=="ARCH" and a.get("decision")=="APPROVED"
         and a.get("sha")==e["published_sha"] and isinstance(a.get("receipt"),str)
         and a["receipt"].strip(),"missing or stale ARCH UX review")
    coverage=a.get("scenario_evidence")
    if coverage is None:
        return  # existing whole-flow review, no carry-forward claimed
    need(isinstance(coverage,dict) and coverage and
         all(isinstance(k,str) and k.strip() for k in coverage),
         "invalid incremental visual evidence")
    if required is not None:
        need(set(required)<=set(coverage),"incremental visual evidence omits required scenario")
    for row in coverage.values():
        need(isinstance(row,dict) and row.get("mode") in ("FRESH","CARRY")
             and isinstance(row.get("receipt"),str) and row["receipt"].strip(),
             "visual scenario lacks observed evidence")
        if row["mode"]=="FRESH":
            need(row.get("sha")==e["published_sha"],"stale fresh visual evidence")
            continue
        origin=row.get("origin_sha")
        need(isinstance(origin,str) and SHA.fullmatch(origin) and origin!=e["published_sha"]
             and all(isinstance(row.get(k),str) and row[k].strip() for k in ("impact_basis","context"))
             and isinstance(row.get("inputs"),dict) and row["inputs"],
             "carry-forward requires original evidence, dependency scope and equivalent context")
        for name,blob in row["inputs"].items():
            relative_path(name)
            need(not sensitive(name) and isinstance(blob,str) and SHA.fullmatch(blob),
                 "invalid carry-forward input identity")


def verify_visual_carry(root,e,required):
    """For a new/changed approval only. Old receipts need no Git history lookup."""
    arch_review(e,required)
    for row in e["arch_ux"].get("scenario_evidence",{}).values():
        if row["mode"]!="CARRY":
            continue
        for name,blob in row["inputs"].items():
            # Compare regular file modes and blobs (not merely path names).
            # Missing objects or linked dependencies require fresh evidence.
            try:
                entries=[git(root,"ls-tree","-z",sha,"--",":(literal)"+name)
                         for sha in (row["origin_sha"],e["published_sha"])]
            except Block:
                raise Block("visual carry-forward revisions unavailable; fetch exact history or review fresh")
            expected=b"100644 blob "+blob.encode()+b"\t"+name.encode()+b"\x00"
            executable=b"100755"+expected[6:]
            need(entries[0]==entries[1] and entries[0] in (expected,executable),
                 "visual carry-forward input changed: "+name)


def merge_reuse_receipt(e,*,required=False):
    """New receipts identify the exact original attempt; legacy ones remain readable."""
    for row in (e.get("integration_receipt") or {}).get("workflows",[]):
        if not row.get("basis","").startswith("MERGE_REUSED:"):
            continue
        source=row.get("source")
        if source is None and not required:
            continue
        original=e.get("ci_runs",{}).get("project-ci.yml",{})
        need(isinstance(source,dict) and row.get("workflow")=="project-ci.yml"
             and type(source.get("run")) is int and source["run"]>0
             and all(isinstance(source.get(k),str) and SHA.fullmatch(source[k]) for k in ("base","sha","tree"))
             and source.get("run")==original.get("run_id")
             and row["basis"]=="MERGE_REUSED:"+str(source.get("run"))
             and type(source.get("attempt")) is int and source["attempt"]>0
             and source["attempt"]==original.get("attempt")
             and source.get("base")==e.get("base") and source.get("sha")==e.get("published_sha")
             and source.get("tree")==e.get("tree") and type(e.get("risk")) is int and e["risk"]<3,
             "merge reuse origin/attempt or risk mismatch")


def receipt(root,row,e):
    pid=e["packet_id"]
    need(ID.fullmatch(pid) and all(SHA.fullmatch(e[k]) for k in ("published_sha","base","integrated_sha","tree"))
         and e["ci"]=="SUCCESS" and e["gates"]=="REMOTE" and e["verify_ref"]
         and type(e["pr"]) is int and e["pr"]>0 and e["integration_receipt"],"remote receipt missing")
    runs=e["ci_runs"]
    p=read(root,".harness/project.json")
    workflows=set(p["ci"]["workflows"])
    need(isinstance(runs,dict) and workflows==runs.keys()
         and all(r["sha"]==e["published_sha"] and r["basis"]=="EXECUTED" and r["status"]=="SUCCESS"
                 and type(r["run_id"]) is int and r["run_id"]>0 for r in runs.values()),"invalid run proof")
    integrated=e["integration_receipt"]
    reused="MERGE_REUSED:"+str(runs["project-ci.yml"]["run_id"])
    need(integrated["sha"]==e["integrated_sha"] and integrated["status"]=="SUCCESS"
         and integrated["event"]=="push" and integrated["branch"]==p["branch"]
         and len(integrated["workflows"])==len(workflows)
         and {w["workflow"] for w in integrated["workflows"] if w["status"]=="SUCCESS" and w["run_id"]
              and (w["basis"]=="EXECUTED" or (w["workflow"]=="project-ci.yml" and w["basis"]==reused))}==workflows,
         "post-merge receipt mismatch")
    merge_reuse_receipt(e)
    raw=safe_file(root,".harness/packets/"+pid+".json").read_bytes()
    need(e["packet_blob"]==hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest(),
         "published packet changed")
    q=json.loads(raw)
    from .remote import floor
    need(q["id"]==pid and q.get("group_id",pid)==row["id"] and q["stage"]==row["stage"]
         and type(e["risk"]) is int and floor(q)<=e["risk"]<=3,"invalid receipt risk or packet")
    visual_contract(row,q)
    # Historical receipts predate this field. CI also checks new receipts for omission.
    if row["visual_required"] and "arch_ux" in e:
        arch_review(e,q.get("visual_scenarios",[]))
    accepted_scope(root,row,q)
    need(e["qa"]=="NOT_REQUIRED" or (e["qa"]=="APPROVED" and e["review_ref"]),"invalid review record")
    a=e.get("owner_acceptance")
    need(a is None or (a["decision"]=="ACCEPTED" and a["sha"]==e["published_sha"] and a["actor"]=="OWNER" and a["receipt"]),"rejection or stale receipt")


def progress(root,groups):
    plans=read(root,".harness/milestones.json")["plans"]
    if not plans:
        return {"pmv":None,"total":None}
    for version,plan in enumerate(plans,1):
        need(plan["version"]==version and plan["owner_receipt"] and plan["reason"] and
             (version==1 or plan["decision"]) and all(isinstance(plan[k],list) and plan[k]
             and len(set(plan[k]))==len(plan[k]) for k in ("pmv","total")) and
             set(plan["pmv"])<=set(plan["total"]),"invalid milestone revision")
    need(set(plan["total"])=={i for i,g in groups.items() if g["status"] not in RETIRED},"revise approved scope")
    result=dict(version=version,reason=plan["reason"])
    for key in ("pmv","total"):
        ids=plan[key]
        done=sum(groups[i]["status"]=="VERIFIED" for i in ids)
        result[key]=dict(verified=done,units=len(ids),percent=round(100*done/len(ids),2))
    return result


def onboarding(root,p,groups):
    data=read(root,".harness/delivery.json")
    if p["database"]:
        database(data["database"])
    else:
        need(data["database"] is None,"headless or UI project without DB must omit MCP")
    need(p["actors"]["ARCH"] and p["actors"]["OC"],"verify HH1 actors")
    need(data["build_inputs"] and p["integration"]["mode"] in ("PROTECTED","OWNER_ONLY","ARCH_AUTHORIZED")
         and p["integration"]["evidence"],"verify build inputs and integration controls")
    need(progress(root,groups)["pmv"],"approve PMV and total scope")
    for key,n in p["risk_paths"].items():
        relative_path(key,prefix=True)
        need(type(n) is int and 0<=n<=3,"invalid risk boundary")
    need(isinstance(data["build_inputs"],list),"list explicit product inputs")
    need(not (p["ci"]["impact"]["enabled"] and p["ci"].get("required_jobs",{}).get("project-ci.yml")),
         "disable optional impact reuse for custom jobs")
    for name in data["build_inputs"]:
        relative_path(name,prefix=True)
        for admin in p["ci"]["control"]["paths"]+p["ci"]["impact"]["paths"]:
            need(not path_matches(name,admin) and not path_matches(admin,name),"build/control overlap")
    need(p["model_policy"]["free"] or p["model_policy"].get("owner_exception"),"confirm available model policy")
    for tier in ("free","paid"):
        for item in p["model_policy"][tier]:
            need(item["name"] and item["roles"] and item["availability_receipt"],"model availability missing")
    config=read(root,"opencode.json")
    need(config==read(root,"templates/"+supported_opencode(root)[str(p["opencode_major"])]),
         "OpenCode adapter drift; review permissions and model inheritance")
