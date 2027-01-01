"""Project scaffold, readiness, phase and scope controls."""
from __future__ import annotations

import json
import posixpath
import re
from pathlib import Path

from .common import *
from .records import records, scope_decision, group_evidence, RETIRED


def init(root: Path, *, name, repository, branch, ui, database, opencode_major, owner_language="es-CL",
         local_database=False):
    need(REPO.fullmatch(repository), "repository must be owner/name")
    need(repository.lower()!=(template_repository(root) or "").lower(),"copy template into a different project repository first")
    need(not (root/".harness/project.json").exists() or read(root,".harness/project.json").get("repository")==repository,"existing project identity differs")
    versions=supported_opencode(root)
    need(name.strip() and ui in ("none","web","native") and str(opencode_major) in versions, "invalid project parameters")
    need(not local_database or database and ui != "none", "a client database requires a UI")
    template = root / "templates/project"
    from .vault import prepare
    outputs = {}
    for path in sorted(template.iterdir()):
        if path.suffix == ".md":
            outputs["docs/project/" + path.name] = path.read_bytes()
        elif path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            if path.name == "project.json":
                data.update(name=name, repository=repository, branch=branch, ui=ui,
                            database=database, opencode_major=opencode_major, owner_language=owner_language)
                if local_database:
                    data["database_owner"] = "CLIENT"
                    data["required_categories"]["BACKEND"] = []
            if path.name == "design.json" and ui == "none":
                data.update(status="NOT_APPLICABLE", reason="Approved project is headless; confirm during onboarding.")
            if path.name == "delivery.json" and database and ui != "none" and not local_database:
                data["database"] = {"status": "DEFERRED"}
            outputs[".harness/" + path.name] = (json.dumps(data, ensure_ascii=False, indent=2)+"\n").encode()
    outputs["opencode.json"] = (root / "templates" / versions[str(opencode_major)]).read_bytes()
    for target in outputs:
        safe_file(root,target)
    conflicts = [k for k,v in outputs.items() if (root/k).exists() and (root/k).read_bytes() != v]
    need(not conflicts, "scaffold would overwrite existing files: " + ", ".join(conflicts))
    prepare(root)
    for name, data in outputs.items():
        target = root / name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return sorted(outputs)


def requirements(root):
    rows = records(root,"requirement")
    need(isinstance(rows,list) and rows, "requirements baseline is empty")
    result = {}
    for row in rows:
        rid = row.get("id","")
        need(ID.fullmatch(rid) and rid not in result, "invalid/duplicate requirement ID")
        need(row.get("status") in ({"APPROVED"}|RETIRED) and row.get("source") and row.get("description")
             and isinstance(row.get("acceptance"),list) and row["acceptance"]
             and all(isinstance(x,str) and x.strip() for x in row["acceptance"])
             and type(row.get("ui")) is bool and type(row.get("backend")) is bool, "incomplete requirement " + rid)
        if row["status"] in RETIRED:
            scope_decision(root,row,"requirement")
        result[rid] = row
    return result


CONTRACTS = "docs/project/architecture/contracts/"


def is_contract(ref):
    if not isinstance(ref,str):
        return False
    normalized = posixpath.normpath(ref.strip().replace("\\","/")).lstrip("/")
    return normalized.casefold().startswith(CONTRACTS) or ref.casefold().startswith(CONTRACTS)


def approved_rule(lines, path, label):
    need([s.strip() for s in lines if s.strip().startswith("Status:")] == ["Status: APPROVED"],
         f"{label} not approved: {path} — if approved, put Status: APPROVED on its own line and references below")


def contract_hashes(root, requirements, cache=None):
    """Read each opted-in agreement once per planning/validation pass."""
    cache = {} if cache is None else cache
    result = {}
    for row in requirements:
        refs = row.get("spec_refs", [])
        need(isinstance(refs, list), "expected a list of spec_refs on " + row["id"])
        for ref in refs:
            if not is_contract(ref):
                continue
            identifier = ref[len(CONTRACTS):-3]
            need(ref.startswith(CONTRACTS) and ref.endswith(".md") and ID.fullmatch(identifier)
                 and not re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]", identifier),
                 "use one portable canonical contract ID and path")
            if ref not in cache:
                path = safe_file(root, ref)
                need(path.is_file(), "missing shared contract " + ref)
                raw = path.read_bytes().replace(b"\r\n", b"\n")
                lines = raw.decode("utf-8-sig").splitlines()
                approved_rule(lines, ref, "shared contract")
                need(any(s.strip() and not s.lstrip().startswith(("#", "Status:")) for s in lines),
                     "approve a substantive shared contract before use: " + ref)
                cache[ref] = hash_bytes(raw)
            result[ref] = cache[ref]
    return result


def check_contracts(q, expected, *, historical=False, retired=()):
    """The immutable packet binds the approved contract, including after acceptance."""
    if historical and not expected and "contract_hashes" not in q:
        return  # Legacy architecture references predate the shared binding.
    refs = q.get("architecture_refs", [])
    need(isinstance(refs, list) and all(isinstance(ref,str) for ref in refs), "invalid packet references")
    links = {ref for ref in refs if is_contract(ref)}
    hashes = q.get("contract_hashes", {})
    need(isinstance(hashes,dict) and links == hashes.keys()
         and links - set(retired) == expected.keys()
         and all(hashes.get(k) == v for k,v in expected.items()),
         "shared contract drift in " + q["id"] + " — compare context --group "
         + q.get("group_id", q["id"]) + " and reopen affected work before dispatch")


def roadmap(root, p, req, *, agreements=None):
    from .proof import validate_budget
    rows = records(root,"group")
    need(isinstance(rows,list) and rows, "roadmap is empty")
    groups = {}
    active_req={k:v for k,v in req.items() if v["status"]=="APPROVED"}
    agreements = {} if agreements is None else agreements
    covered = set()
    ui_covered = set()
    backend_covered = set()
    integrated = set()
    last_phase = -1
    for row in rows:
        rid = row.get("id","")
        stage = row.get("stage")
        need(ID.fullmatch(rid) and rid not in groups and stage in PHASES, "invalid/duplicate roadmap group")
        if "correction_budget" in row:
            validate_budget(row["correction_budget"],group=rid)
        need(row.get("title") and row.get("status") in ({"PLANNED","APPROVED","PUBLISHED","VISUAL_PENDING","VERIFIED","BLOCKED"}|RETIRED), "incomplete roadmap group " + rid)
        current_phase = PHASES.index(stage)
        if row["status"] not in RETIRED:
            need(current_phase >= last_phase, "active roadmap must be front-first ordered")
            last_phase = current_phase
        need(p["ui"] != "none" or stage != "FRONTEND", "headless project cannot contain FRONTEND groups")
        rs = row.get("requirements")
        deps = row.get("depends_on")
        need(isinstance(rs,list) and rs and set(rs) <= req.keys(), "unmapped requirement in " + rid)
        need(isinstance(deps,list) and set(deps) <= groups.keys(), "roadmap dependency must precede " + rid)
        need(type(row.get("visual_required")) is bool, "visual requirement missing in " + rid)
        need(not (stage == "FRONTEND" or (stage == "INTEGRATION" and p["ui"] != "none" and any(req[r]["ui"] for r in rs))) or row["visual_required"], "UI group must require owner acceptance")
        need(p["ui"] != "none" or not row["visual_required"], "headless group cannot require UI acceptance")
        if row["status"] in RETIRED:
            scope_decision(root,row,"group")
            if row.get("evidence_ref") or row.get("evidence"):
                verified_group(row,root,project_profile=p)
            groups[rid]=row
            continue
        need(set(rs)<=active_req.keys(),"active group references retired requirement: "+rid)
        need(all(groups[d]["status"] not in RETIRED for d in deps),"active dependency was retired: "+rid)
        expected = (contract_hashes(root, (req[k] for k in rs), agreements)
                    if p["schema"] == 2 else None)
        if row["status"] == "VERIFIED":
            verified_group(row,root,expected=expected,requirements_by_id=req,project_profile=p)
        covered.update(rs)
        if stage == "FRONTEND":
            ui_covered.update(rs)
        elif stage == "BACKEND":
            backend_covered.update(rs)
        elif stage == "INTEGRATION":
            integrated.update(rs)
        groups[rid] = row
    need(covered == set(active_req), "every active approved requirement must map to roadmap")
    need({k for k,v in active_req.items() if v["backend"]} <= backend_covered, "backend requirement lacks backend group")
    need({k for k,v in active_req.items() if v["ui"] and v["backend"]} <= integrated, "UI+backend requirement lacks integration group")
    if p["ui"] != "none":
        need({k for k,v in active_req.items() if v["ui"]} <= ui_covered, "UI requirements lack frontend groups")
    else:
        need(not any(v["ui"] for v in req.values()), "headless requirement marked as UI")
    return groups


def verified_group(row,root=None,*,expected=None,requirements_by_id=None,project_profile=None):
    e = group_evidence(root,row)
    sha = e.get("published_sha","")
    accepted = None
    if root is not None and project_profile is None:
        project_profile = read(root, ".harness/project.json")
    if root is not None and project_profile["schema"] == 2:
        from .policy import receipt
        accepted = receipt(root, row, e, project_profile)
        if expected is not None:
            # receipt() has already checked the OWNER decision for every removed ID.
            # Exclude only links unique to retired requirements. Current consumers win.
            removed = set(accepted["requirements"]) - set(row["requirements"])
            retired = {ref for rid in removed for ref in requirements_by_id[rid].get("spec_refs",[])
                       if is_contract(ref) and ref not in expected}
            check_contracts(accepted, expected, historical=True, retired=retired)
    else:
        need(SHA.fullmatch(sha) and e.get("gates")=="GATES_PASS" and e.get("qa") in ("APPROVED","APROBADO")
         and e.get("ci")=="SUCCESS" and e.get("ci_runs") and e.get("review_ref") and e.get("verify_ref"),
         "VERIFIED without technical evidence: " + row["id"])
    if row["visual_required"]:
        a = e.get("owner_acceptance") or {}
        need(a.get("decision")=="ACCEPTED" and a.get("actor")=="OWNER" and a.get("sha")==sha
             and a.get("receipt") and a.get("observed_at") and a.get("scenarios"),
             "VERIFIED without exact owner visual receipt: " + row["id"])
        if root is not None:
            pid=e.get("packet_id","")
            need(isinstance(pid,str) and ID.fullmatch(pid),"visual receipt must identify accepted packet")
            packet_path=".harness/packets/"+pid+".json"
            # The architect reads the packet at the accepted SHA when creating
            # this receipt. Keep its immutable source and digest in the tree so
            # old acceptance remains verifiable even in shallow CI checkouts.
            q = accepted  # profile 2 receipt() already verified the exact packet blob
            if q is None:
                raw=(root/packet_path).read_bytes()
                blob=hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\x00"+raw).hexdigest()
                need(e.get("packet_blob")==blob,"accepted packet source changed: "+pid)
                q=json.loads(raw)
            required=q.get("visual_scenarios")
            need(q.get("id")==pid and q.get("group_id",pid)==row["id"] and q.get("stage")==row["stage"],
                 "visual receipt packet/group mismatch")
            need(string_criteria(required) and string_criteria(a["scenarios"]) and set(required)<=set(a["scenarios"]),
                 "visual receipt does not cover every required scenario: "+row["id"])


def string_criteria(values):
    return isinstance(values,list) and bool(values) and all(isinstance(x,str) and x.strip() for x in values) and len(values)==len(set(values))


def design_check(root,p,design_paths=()):
    d = read(root, ".harness/design.json")
    if p["ui"]=="none":
        need(d.get("status")=="NOT_APPLICABLE" and d.get("reason"), "headless design N/A not recorded")
        return {}
    from .design import validate_triage, source_digest
    triage = validate_triage(d,root)
    if p["schema"]==2:
        from .policy import export_check
        export_check(d)
    need(d.get("status")=="APPROVED", "master UI template not approved")
    a = d.get("approval") or {}
    need(a.get("actor")=="OWNER" and a.get("receipt") and a.get("observed_at") and SHA.fullmatch(a.get("sha","")),
         "owner master-kit approval missing")
    need(isinstance(d.get("gallery"),str) and d["gallery"].strip(), "master gallery missing")
    required = d.get("required_controls")
    components = d.get("components")
    sources = d.get("sources")
    tokens = d.get("tokens")
    need(isinstance(required,list) and required and isinstance(components,list) and components
         and isinstance(sources,list) and sources and isinstance(tokens,list) and tokens, "master inventory incomplete")
    seen = {}
    for source in sources:
        path = safe_file(root,source["path"])
        need(path.is_file() and HEX.fullmatch(source.get("sha256","")) and (source_digest(path)==source["sha256"] or source["path"] in design_paths),
             "master source missing/changed: "+source["path"])
        seen[source["path"]] = source["sha256"]
    need(all(isinstance(t,str) and t in seen for t in tokens), "tokens must reference master sources")
    ids = set()
    for c in components:
        need(c.get("id") and c["id"] not in ids and c.get("source") in seen and c.get("variants") and c.get("gallery_locator"),
             "invalid component inventory")
        ids.add(c["id"])
    base_controls=set(triage["controls"])
    need(base_controls<=set(required),"original approved controls cannot be silently removed")
    additions=set(required)-base_controls
    extensions=d.get("extensions",[])
    declared=set()
    for ext in extensions:
        need(ext.get("status")=="APPROVED" and ext.get("actor")=="ARCH"
             and ext.get("receipt") and ext.get("observed_at") and ext.get("reason")
             and ext.get("preserves_brand") is True and ext.get("preserves_existing_controls") is True
             and isinstance(ext.get("controls"),list) and ext["controls"],
             "design extension needs reviewed technical approval")
        controls=set(ext["controls"])
        need(not controls&declared and not controls&base_controls,"duplicate/base control extension")
        declared.update(controls)
    need(additions==declared,"new master controls require indexed design extension, not a new brand triage")
    for asset in triage["branding"]["logo"].get("assets",[]):
        need(seen.get(asset["path"])==asset["sha256"], "approved logo not included in master sources: "+asset["path"])
    need(set(required) <= ids, "required component missing from approved master kit")
    return {c["id"]: c for c in components}


def receipt_ok(row):
    return isinstance(row,dict) and row.get("status")=="PASS" and row.get("actor") in ("ARCH","OC","OWNER","CI") and bool(row.get("evidence")) and bool(row.get("observed_at"))


def readiness(root,design_paths=(),*,agreements=None):
    return _readiness(root, design_paths, agreements)[:4]


def _readiness(root, design_paths, agreements):
    """Structural/evidence-reference checks. Human truth is independently observed."""
    from .gates import registry, applicable
    p = profile(root)
    need(p.get("kind","PROJECT")=="PROJECT" and p["repository"].lower()!=(template_repository(root) or "").lower(), "base repository cannot be activated as a product")
    r = read(root, ".harness/readiness.json")["checks"]
    missing = [x for x in CHECKS if not receipt_ok(r.get(x))]
    need(not missing, "onboarding evidence missing: " + ", ".join(missing))
    for name in DOCS:
        path = root / f"docs/project/{name}.md"
        lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
        approved_rule(lines, path.relative_to(root).as_posix(), "project contract")
    req = requirements(root)
    groups = roadmap(root,p,req,agreements=agreements)
    if p["schema"]==2:
        from .policy import onboarding
        onboarding(root,p,groups)
    known = design_check(root,p,design_paths)
    need((root/"opencode.json").is_file(), "project OpenCode config missing")
    need((root/".github/workflows/project-ci.yml").is_file(), "project CI workflow missing")
    gates = registry(root,p)
    if any(r["status"]=="APPROVED" and r["ui"] and r["backend"] for r in req.values()):
        need("contract" in p.get("required_categories",{}).get("FRONTEND",[]),"UI+backend requires mock/interface contract validation from FRONTEND")
    for phase in sorted({v["stage"] for v in groups.values() if v["status"] not in RETIRED}, key=PHASES.index):
        paths = p.get("phase_paths",{}).get(phase)
        need(isinstance(paths,list) and paths, "approved phase paths missing: " + phase)
        for item in paths:
            relative_path(item,prefix=True)
            need(not any(path_matches(item,x) for x in PROTECTED), "protected phase path")
        forbidden = p.get("phase_forbidden_paths",{}).get(phase)
        need(isinstance(forbidden,list), "phase exclusions must be explicit: "+phase)
        for item in forbidden:
            relative_path(item,prefix=True)
        applicable(gates,p,phase)
    server_db = p["database"] and not (p["schema"] == 2 and p.get("database_owner") == "CLIENT")
    if p["ui"]!="none" and (server_db or any(r["status"]=="APPROVED" and r["backend"] for r in req.values())):
        front=p["phase_paths"].get("FRONTEND",[])
        back=p["phase_paths"].get("BACKEND",[])
        excluded=p["phase_forbidden_paths"].get("FRONTEND",[])
        need(excluded and any(any(path_matches(n,a) or path_matches(a,n) for a in back) for n in excluded),
             "front-first requires explicit real backend/persistence exclusions")
        # Shared parent directories are valid for integrated frameworks if
        # architect explicitly documents the real backend boundary.
        if set(front)==set(back):
            need(p.get("shared_phase_paths_basis"),"shared frontend/backend paths need documented separation")
    need(p.get("runtime_probes"), "runtime probes missing")
    return p,req,groups,gates,known


def phase_barrier(groups, stage, root=None):
    for group in _check_prior_stages(groups, stage):
        verified_group(group, root)


def _check_prior_stages(groups, stage):
    # Inside packet/validate, roadmap() already verified these exact receipts.
    # Standalone phase_barrier callers still provide unverified input.
    prior = [g for g in groups.values() if g["status"] not in RETIRED
             and g["stage"] in PHASES[:PHASES.index(stage)]]
    for g in prior:
        need(g["status"]=="VERIFIED","phase barrier: finish "+g["id"]+" ("+g["stage"]+")")
    return prior


def state_check(root):
    s=read(root,".harness/state.json")
    phase=s.get("phase")
    status=s.get("status")
    need(s.get("schema")==1 and phase in ("ONBOARDING",*PHASES,"COMPLETE"),"invalid project phase")
    allowed = ({"ONBOARDING","BLOCKED_ONBOARDING"} if phase=="ONBOARDING"
               else {"COMPLETE","RELEASED"} if phase=="COMPLETE"
               else {"READY","ACTIVE","PUBLISHED","BLOCKED","VISUAL_PENDING"})
    need(status in allowed,"invalid status for project phase")
    need(s.get("next_actor") in ("ARCH","OC","OWNER",None),"invalid next actor")
    need(type(s.get("correction_epoch",0)) is int and s.get("correction_epoch",0)>=0,"invalid technical correction epoch")
    active=status in ("ACTIVE","PUBLISHED","BLOCKED","VISUAL_PENDING")
    if active:
        need(ID.fullmatch(s.get("active_packet") or "") and type(s.get("issue")) is int and s["issue"]>0,
             "active state requires packet and issue")
        need((root/(".harness/packets/"+s["active_packet"]+".json")).is_file(),"active packet missing")
    else:
        need(s.get("active_packet") is None and s.get("issue") is None,"inactive state must not retain active packet/issue")
    need(s.get("last_consumed") is None or isinstance(s["last_consumed"],str) and
         re.fullmatch(r"\d{3,6}",s["last_consumed"]),"invalid last consumed sequence")
    return s


def progress_counts(groups):
    result={p:{"verified":0,"total":0} for p in PHASES}
    for row in groups.values():
        if row["status"] not in RETIRED:
            result[row["stage"]]["total"]+=1
            result[row["stage"]]["verified"]+=int(row["status"]=="VERIFIED")
    return result


def check_progress(state,groups):
    if "progress_by_phase" in state:
        need(state["progress_by_phase"]==progress_counts(groups),"state progress counters differ from active groups")
    if "retired_groups" in state:
        need(type(state["retired_groups"]) is int and state["retired_groups"]==sum(r["status"] in RETIRED for r in groups.values()),"state retired count differs from groups")


def validate(root):
    from .gates import plan_for_packet
    profile(root)
    state=state_check(root)
    if state["phase"]=="ONBOARDING":
        return "ONBOARDING_INCOMPLETE: product implementation blocked"
    if state["active_packet"]:
        p,q,gates=packet(root,state["active_packet"],execution=False,allow_inactive=True)
        plan_for_packet(root,p,q,gates)
        return "PROJECT_CONTRACTS_VALID"
    p,req,groups,gates=readiness(root)
    check_progress(state,groups)
    if state["status"]=="READY":
        remaining=[g for g in groups.values() if g["status"] not in RETIRED|{"VERIFIED"}]
        need(remaining and state.get("next_group") is not None,"READY needs the next actionable group pointer")
        nxt=groups.get(state["next_group"])
        # An authorized preview can be the last action in a phase. This pointer
        # grants no product work: packet() still requires ACTIVE and APPROVED.
        preview=(nxt and p["schema"]==2 and state.get("next_actor")=="ARCH"
                 and nxt["stage"] in ("FRONTEND","INTEGRATION")
                 and nxt["status"]=="VISUAL_PENDING" and nxt["visual_required"])
        need(nxt and (nxt["status"] in ("PLANNED","APPROVED") or preview) and nxt["stage"]==state["phase"] and
             all(groups[d]["status"]=="VERIFIED" for d in nxt["depends_on"]), "next group not actionable in current phase")
    elif state.get("next_group") is not None:
        need(state["next_group"] in groups and groups[state["next_group"]]["status"] not in RETIRED|{"VERIFIED"},"next group is retired, verified or unknown")
    if state["phase"] in PHASES:
        _check_prior_stages(groups, state["phase"])
    else:
        need(all(g["status"]=="VERIFIED" or g["status"] in RETIRED for g in groups.values()),"complete project has unfinished groups")
    return "PROJECT_CONTRACTS_VALID"


def architecture_refs(root,q,*,approved=()):
    refs=q.get("architecture_refs",[])
    need(isinstance(refs,list) and all(isinstance(path,str) for path in refs)
         and len(set(refs))==len(refs),"invalid architecture references")
    for path in refs:
        relative_path(path)
        need(path.startswith("docs/project/architecture/") and path.endswith(".md"),
             "architecture reference outside canonical rules directory")
        if path in approved:
            continue
        rule=safe_file(root,path)
        lines=rule.read_text(encoding="utf-8-sig").splitlines() if rule.is_file() else []
        approved_rule(lines, path, "referenced architecture rules")
        if q.get("ui_scope") == "DESIGN" and path.startswith("docs/project/architecture/views/"):
            body = re.sub(r"<!--.*?(?:-->|$)", "", "\n".join(lines), flags=re.S)
            need("<View Title>" not in body and any(
                line.strip() and not line.lstrip().startswith(("#", "Status:"))
                for line in body.splitlines()
            ), "complete the view specification before DESIGN dispatch: " + path)
    return refs


def ui_scope(p,q,refs):
    """Validate the architect's explicit scope, not infer UX semantics from paths."""
    if p.get("schema")!=2:
        return  # schema-1 contracts remain unchanged
    relevant=p.get("ui")!="none" and q.get("stage") in ("FRONTEND","INTEGRATION")
    scope=q.get("ui_scope")
    if not relevant:
        need(scope in (None,"NONE"),"non-UI packet cannot declare UI design")
        return
    if scope is None and p.get("ux_direction")!="ARCH":
        return  # legacy profiles and historical packets
    need(scope in ("DESIGN","PRESERVE","NONE"),"declare ui_scope before dispatch")
    if scope=="NONE":
        need(q["stage"]=="INTEGRATION" and not any(ref.startswith("docs/project/architecture/views/") for ref in refs)
             and not any(q.get(x) for x in
             ("visual_scenarios","components","new_components","design_changes")),
             "ui_scope NONE is only for nonvisual integration")
    if scope=="DESIGN":
        need(any(ref.startswith("docs/project/architecture/views/") for ref in refs),
             "UI DESIGN requires an approved view specification")
        need(string_criteria(q.get("visual_scenarios")), "UI DESIGN requires visual scenarios")
        need(type(q.get("risk_floor")) is int and q["risk_floor"]>=2,
             "UI DESIGN requires risk floor >= 2")
    elif scope=="PRESERVE":
        need(not q.get("new_components"),
             "new controls require UI DESIGN")


def packet(root, pid, *, execution=True, allow_inactive=False, require_clean=False):
    need(ID.fullmatch(pid),"invalid packet ID")
    state = state_check(root)
    path = ".harness/packets/"+pid+".json"
    q = read(root,path)
    need(not q.get("trial_only"), "local trial cannot become active product work")
    design_paths=q.get("design_changes",[])
    need(isinstance(design_paths,list) and all(isinstance(n,str) and any(path_matches(n,a) for a in q.get("allowed_paths",[])) for n in design_paths),"invalid packet design change scope")
    agreements = {}
    p, req, groups, gates, known = _readiness(root, design_paths, agreements)
    check_progress(state,groups)
    need(q.get("id")==pid and q.get("status")=="APPROVED" and q.get("approval_basis"), "packet not APPROVED")
    refs=architecture_refs(root,q,approved=agreements)
    ui_scope(p,q,refs)
    group = groups.get(q.get("group_id",pid))
    need(group and q.get("stage")==group["stage"] and group["status"] in (("APPROVED",) if execution else ("APPROVED","PUBLISHED","VISUAL_PENDING","BLOCKED")), "packet/roadmap mismatch")
    need(state.get("status") in (("ACTIVE","PUBLISHED","BLOCKED","VISUAL_PENDING") if allow_inactive and not execution else ("ACTIVE",)) and state.get("active_packet")==pid and state.get("phase")==q["stage"] and type(state.get("issue")) is int and state["issue"]>0, "packet is not active")
    budget=group.get("correction_budget",{"epoch":0,"failures":[]})
    need(budget["epoch"]==state.get("correction_epoch",0),"invalid group correction budget/epoch")
    need(q.get("requirements") and set(q["requirements"])==set(group["requirements"]) and string_criteria(q.get("acceptance")), "packet acceptance/requirements mismatch")
    if p["schema"] == 2:
        check_contracts(q, contract_hashes(root, (req[k] for k in group["requirements"]), agreements))
    need(set(q.get("depends_on",[]))==set(group["depends_on"]), "packet dependencies mismatch")
    for dep in group["depends_on"]:
        need(groups[dep]["status"]=="VERIFIED","dependency not VERIFIED: "+dep)
    _check_prior_stages(groups, q["stage"])
    # When approved scope adds new UI after backend work, retain all previously
    # verified applicable regression gates (without implementing a new backend).
    verified_phases=[r["stage"] for r in groups.values() if r["status"]=="VERIFIED" or
                     (r["status"] in RETIRED and (r.get("evidence_ref") or r.get("evidence")))]
    q=dict(q,regression_phase=max([q["stage"],*verified_phases],key=PHASES.index))
    need(q.get("publication")==p["publication"], "publication policy mismatch")
    if p["schema"]==2:
        from .policy import visual_contract
        visual_contract(group,q)
    if group["visual_required"]:
        need(string_criteria(q.get("visual_scenarios")), "complete visual scenarios missing")
    need(not design_paths or group["visual_required"],"master kit change requires visual acceptance")
    components=q.get("components",[])
    need(isinstance(components,list) and len(set(components))==len(components),"invalid component IDs")
    proposed=q.get("new_components",[])
    need(isinstance(proposed,list) and (not proposed or group["visual_required"]),"new controls need visual acceptance")
    if p["ui"]!="none":
        new={}
        for item in proposed:
            need(isinstance(item,dict) and isinstance(item.get("id"),str) and item["id"]
                 and item["id"] not in new and item.get("source") in design_paths
                 and item.get("variants") and item.get("gallery_locator"),"invalid planned component")
            need(item["id"] not in known or item==known[item["id"]],"planned component conflicts with index")
            new[item["id"]]=item
        need(set(components)<=set(known)|set(new),"unknown approved component")
    else:
        need(not components and not proposed,"headless packet cannot use UI components")
    approved = p["phase_paths"][q["stage"]]
    paths = q.get("allowed_paths")
    need(isinstance(paths,list) and paths, "packet allowed paths missing")
    for name in paths:
        relative_path(name,prefix=True)
        need(any(path_matches(name,a) for a in approved) and
             not any(path_matches(name,a) for a in (*PROTECTED, *p["phase_forbidden_paths"][q["stage"]])),
             "packet path outside approved phase: "+name)
    if p["schema"]==2:
        from .remote import floor, replacement_paths
        floor(q)
        starts=q.get("start_files",[])
        need(isinstance(starts,list),"start_files must be a list")
        literal_paths = replacement_paths(q)
        for name in starts + literal_paths + design_paths:
            relative_path(name)
            need(any(path_matches(name,a) for a in paths)
                 and not any(path_matches(name,a) for a in (*PROTECTED,*p["phase_forbidden_paths"][q["stage"]])),
                 "start file outside approved scope or invalid literal/design target")
        if p.get("frontend_mode") == "VISUAL":
            from .context import focus
            need("focus" not in q, "remove derived focus from packet")
            if q["stage"] == "FRONTEND":
                need(isinstance(q.get("out_of_scope"), str) and q["out_of_scope"].strip(),
                     "ARCH: name the excluded work in out_of_scope")
                need(starts or literal_paths or all(not a.endswith("/") for a in paths),
                     "ARCH: supply start_files or exact allowed_paths for visual work")
                for rid in group["requirements"]:
                    item = req[rid]
                    need(item["ui"], "FRONTEND needs a UI requirement: " + rid)
                    if item["backend"]:
                        need(any(is_contract(ref) for ref in item.get("spec_refs", [])),
                             "ARCH: link the BACKEND rule and INTEGRATION check in " + rid + " spec_refs")
            q["focus"] = focus(p, q)
            if q["focus"]["kind"] == "REUSE":
                q["focus"]["kit"] = {cid: [known[cid]["source"], known[cid]["gallery_locator"]]
                                     for cid in components}
    if execution:
        # Local ignored notes cannot supply an approved view or backend rule.
        # Check packet and references together, including literal brackets.
        inputs=[path,*refs]
        for offset in range(0,len(inputs),32):
            batch=inputs[offset:offset+32]
            committed=names(git(root,"--literal-pathspecs","ls-tree","-z","--name-only","HEAD","--",*batch))
            need(set(committed)==set(batch),"packet and architecture references must be committed at HEAD")
        # Scope rejects every protected change except the exact current
        # packet evidence files, which publication validates byte-for-byte.
        if require_clean:
            need(not changed_names(root), "preserve unrelated changes before claiming or dispatching")
            if p["schema"] == 2 and literal_paths:
                from .remote import literal_targets
                literal_targets(root, q, "HEAD", literal_paths)
        else:
            scope(root,pid,q,p)
    return p,q,gates


def scope(root,pid,q,p=None):
    p = p or profile(root)
    manifest = []
    for name in changed_names(root):
        if evidence_path(name,pid):
            continue
        relative_path(name)
        need(not any(path_matches(name,a) for a in PROTECTED),"protected path changed: "+name)
        need(any(path_matches(name,a) for a in q["allowed_paths"]),"outside packet scope: "+name)
        need(not any(path_matches(name,a) for a in p["phase_forbidden_paths"][q["stage"]]),"forbidden in "+q["stage"]+": "+name)
        manifest.append(name)
    return manifest
