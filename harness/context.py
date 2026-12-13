"""Compact, read-only context routing. No proof reuse or authorization decisions."""
from __future__ import annotations

from .common import *
from .project import receipt_ok, architecture_refs
from .records import read_record

ONBOARDING_DOCS = {
    "repository": ("BOOTSTRAP.md", "ONBOARDING.md"),
    "specification": ("ONBOARDING.md",),
    "architecture": ("ONBOARDING.md", "DATA-SCHEMAS.md", "SETUP.md"),
    "design": ("DESIGN-TRIAGE.md", "DESIGN-AND-FRONT-FIRST.md", "DATA-SCHEMAS.md"),
    "roadmap": ("ONBOARDING.md", "DATA-SCHEMAS.md"),
    "chat_github": ("ONBOARDING.md", "HANDOFF.md"),
    "opencode_github": ("ONBOARDING.md", "HANDOFF.md"),
    "local_toolchain": ("ONBOARDING.md", "CLI.md", "SETUP.md"),
    "local_baseline": ("ONBOARDING.md", "QUALITY.md", "SETUP.md"),
    "ci_baseline": ("ONBOARDING.md", "QUALITY.md"),
    "harness_config": ("ONBOARDING.md", "EXECUTION.md"),
}


def route(root, actor="ARCH", since=None, retained=()):
    """Identify a small set of relevant files; do not read their bodies.

    Reuse hints are only for content actually read and retained in THIS
    session. Always load live state and directed handoff independently.
    """
    need(actor in ("ARCH", "OC"), "invalid context actor")
    docs = ["AGENTS.md", "docs/harness/" + ("ARCHITECT.md" if actor=="ARCH" else "EXECUTION.md")]
    if not (root/".harness/project.json").is_file():
        return {"status":"BASE_TEMPLATE", "read_now":["START-HERE.md","AGENTS.md",
                "docs/harness/BOOTSTRAP.md"], "next":"Identify actual project and first missing prerequisite.",
                "note":"Do not read all harness files or execute archive code."}
    p=profile(root)
    s=read(root,".harness/state.json")
    result={"repository":p["repository"],"phase":s.get("phase"),"status":s.get("status"),
            "active_packet":s.get("active_packet"),"issue":s.get("issue"),"next_actor":s.get("next_actor"),
            "last_consumed":s.get("last_consumed"),"next_group":s.get("next_group")}
    model=p.get("models",{}).get("architect" if actor=="ARCH" else "opencode",{})
    if model.get("name"):
        result["model"]=model["name"]
    if type(model.get("context_limit")) is int and model["context_limit"]>0:
        result["context_limit"]=model["context_limit"]
    if "progress_by_phase" in s:
        result["progress_by_phase"]=s["progress_by_phase"]
    always=[".harness/state.json"]
    if s.get("phase")=="ONBOARDING":
        checks=read(root,".harness/readiness.json")["checks"]
        missing=[x for x in CHECKS if not receipt_ok(checks.get(x))]
        result["first_incomplete"]=missing[0] if missing else None
        result["completed_checks"]=len(CHECKS)-len(missing)
        docs.extend("docs/harness/"+name for name in ONBOARDING_DOCS.get(result["first_incomplete"],("ONBOARDING.md",)))
        always.append(".harness/readiness.json")
    else:
        docs.append("docs/project/ARCHITECTURE.md")
        if actor=="ARCH":
            docs.append("docs/harness/HANDOFF.md")
        pid=s.get("active_packet")
        if pid:
            need(ID.fullmatch(pid),"invalid active packet")
            path=".harness/packets/"+pid+".json"
            q=read(root,path)
            need(q.get("id")==pid,"active packet identity mismatch")
            always.append(path)
            if actor=="OC" and p["schema"]==2 and q.get("risk_floor",3)<2 and not q.get("risks"):
                return dict(result,read_now=always,live_handoff="Check directed HH1 once per batch",head=head(root))
            result["requirements"]=q.get("requirements",[])
            docs.extend(architecture_refs(root,q))
            result["group"]=q.get("group_id",pid)
            result["depends_on"]=q.get("depends_on",[])
            result["selected_gate_ids"]=q.get("gate_ids",[])
            result["stage"]=q.get("stage")
            if q.get("stage")=="FRONTEND" or q.get("visual_scenarios"):
                docs.append("docs/harness/FRONTEND-EXECUTION.md")
                result["components"]=q.get("components",[])
                result["design_changes"]=q.get("design_changes",[])
                result["new_components"]=q.get("new_components",[])
        result["live_handoff"]="Check live HH1 issue and latest directed message before any execution."
    docs=list(dict.fromkeys(docs))
    changed=set(docs)
    try:
        sha=head(root)
        result["head"]=sha
        if since and SHA.fullmatch(since):
            # Compare only the small relevant document set, plus local dirt.
            # Missing or unknown revisions fall back to reading current docs.
            git(root,"cat-file","-e",since+"^{commit}")
            changed=set(names(git(root,"diff","--name-only","-z",since,sha,"--",*docs)))
            changed.update(names(git(root,"diff","--name-only","-z","HEAD","--",*docs)))
            changed.update(names(git(root,"ls-files","--others","--exclude-standard","-z","--",*docs)))
            result["compared_with"]=since
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        changed=set(docs)
    retained=set(retained)
    result["read_now"]=always+[path for path in docs if path in changed or path not in retained]
    result["reuse_if_retained"]=[path for path in docs if path not in changed and path in retained]
    result["note"]="Reuse only documents actually read and still retained in this session. New chat, missing context or unread document: read it. Always read current packet/state and check live handoff. No gate or approval is bypassed."
    return result


def lookup(root, kind, identifier):
    """Read the indexed JSON locally; return only the requested record."""
    need(isinstance(identifier,str) and 0<len(identifier)<=128,"invalid lookup ID")
    if kind in ("requirement","group","decision"):
        return read_record(root,kind,identifier)
    elif kind=="component":
        rows=read(root,".harness/design.json")["components"]
    else:
        raise Block("unsupported context lookup")
    found=[r for r in rows if r.get("id")==identifier]
    need(len(found)==1,"unknown or duplicate "+kind+" ID")
    return found[0]
