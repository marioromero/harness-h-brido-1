"""Compact, read-only context routing. No proof reuse or authorization decisions."""
from __future__ import annotations

from .common import *
from .project import receipt_ok, architecture_refs, ui_scope, contract_hashes
from .records import read_record, RETIRED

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


def focus(p, q):
    """Suggest the smallest initial check. Candidate inspection still raises risk."""
    from .remote import DANGER, floor, path_risk, replacement_paths
    phase = q.get("stage")
    need(phase in PHASES, "ARCH: declare the packet stage")
    level = floor(q)
    replacements = q.get("replacements", [])
    targets = set(replacement_paths(q))
    for key in ("start_files", "allowed_paths", "design_changes"):
        paths = q.get(key, [])
        need(isinstance(paths, list) and all(isinstance(n, str) for n in paths), "ARCH: check " + key)
        targets.update(n for n in paths if not n.endswith("/"))
    if q.get("review_required") or q.get("design_changes"):
        level = max(2, level)
    for path in targets or q.get("allowed_paths", []):
        level = max(level, path_risk(p, path))
    if (level >= 3 or any(DANGER.search(n) for n in targets)
            or any(DANGER.search(r[k]) for r in replacements for k in ("old", "new"))):
        kind, level = "CRITICAL", 3
        check = "Review affected rule and critical gates at their real authority. Keep phase boundaries."
    elif phase == "BACKEND":
        kind, check = phase, "Prove the actual rule, effect and relevant rejection."
    elif phase == "INTEGRATION":
        kind, check = phase, "Check the real adapter, outcome and recovery against the contract."
    elif q.get("new_components") or q.get("design_changes"):
        kind, check = "COMPONENT", "Check changed behavior once in the kit and one representative caller."
    elif q.get("ui_scope") != "PRESERVE" or level >= 2 or not targets:
        kind, check = "FLOW", "Walk the affected route and check required visible states, focus and responsive layout."
    elif q.get("components"):
        kind, check = "REUSE", "Instance and copy only. Check one caller, exact accessible name and placement. Keep kit tests."
    else:
        kind, check = "LOCAL", "Check exact diff and visible fit. Expand only on concrete impact."
    result = {"kind": kind, "risk": level, "check": check}
    if phase == "FRONTEND":
        result["boundary"] = "Prepared responses only. No simulated domain rules."
    return result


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
    if actor == "ARCH":
        from .handoff import checkpoint_route
        result["continuation"] = checkpoint_route(root, s)
    always=[".harness/state.json"]
    if s.get("phase")=="ONBOARDING":
        checks=read(root,".harness/readiness.json")["checks"]
        missing=[x for x in CHECKS if not receipt_ok(checks.get(x))]
        result["first_incomplete"]=missing[0] if missing else None
        result["completed_checks"]=len(CHECKS)-len(missing)
        step=result["first_incomplete"]
        guidance=ONBOARDING_DOCS.get(step,("ONBOARDING.md",))
        if step=="design" and p["ui"]=="none":
            guidance=("ONBOARDING.md",)  # still record the headless N/A
        docs.extend("docs/harness/"+name for name in guidance)
        always.append(".harness/readiness.json")
    else:
        docs.append("docs/project/ARCHITECTURE.md")
        if actor=="ARCH":
            docs.append("docs/harness/HANDOFF.md")
            if s.get("phase")=="BACKEND" and s.get("status")=="READY":
                docs.append("docs/harness/BACKEND-HANDOFF.md")
        ui=p["ui"]!="none" and s.get("phase") in ("FRONTEND","INTEGRATION")
        pid=s.get("active_packet")
        kind = None
        if pid:
            need(ID.fullmatch(pid),"invalid active packet")
            path=".harness/packets/"+pid+".json"
            q=read(root,path)
            need(q.get("id")==pid,"active packet identity mismatch")
            always.append(path)
            refs=architecture_refs(root,q)
            ui_scope(p,q,refs)
            if p.get("frontend_mode") == "VISUAL" and q.get("status") == "APPROVED":
                result["focus"] = focus(p, q)
            kind = result.get("focus", {}).get("kind")
            if (actor=="OC" and p["schema"]==2 and kind in (None, "LOCAL")
                    and result.get("focus", {}).get("risk", q.get("risk_floor")) == 0
                    and q.get("replacements") and not q.get("risks")):
                return dict(result,read_now=always+refs,live_handoff="Check live directed HH1 once per batch; state next_actor is a checkpoint only",head=head(root))
            result["requirements"]=q.get("requirements",[])
            docs.extend(refs)
            result["group"]=q.get("group_id",pid)
            result["depends_on"]=q.get("depends_on",[])
            result["selected_gate_ids"]=q.get("gate_ids",[])
            result["stage"]=q.get("stage")
            if p["schema"]==2 and q.get("ui_scope") is not None:
                ui=q["ui_scope"] in ("DESIGN","PRESERVE")
                result["ui_scope"]=q["ui_scope"]
            else:
                # Keep legacy routing when the packet predates explicit UI scope.
                ui=(ui and actor=="ARCH") or q.get("stage")=="FRONTEND" or bool(q.get("visual_scenarios"))
            if ui:
                result["components"]=q.get("components",[])
                result["design_changes"]=q.get("design_changes",[])
                result["new_components"]=q.get("new_components",[])
        if ui and actor=="ARCH":
            docs.extend(("docs/harness/ARCH-UX.md","docs/project/UX.md"))
        elif ui and pid and kind not in ("LOCAL", "REUSE"):
            docs.append("docs/harness/FRONTEND-EXECUTION.md")
        if s.get("status")=="READY":
            result["live_handoff"]="READY: reconcile operations first. Resume authorized review before new work."
            checkpoint=s.get("checkpoint") or {}
            if actor=="ARCH" and isinstance(checkpoint,dict) and checkpoint.get("kind")=="VISUAL_PENDING":
                result["review_pending"]={k:checkpoint[k] for k in ("packet","issue","evidence_ref","integrated_sha") if k in checkpoint}
        elif s.get("status")=="ACTIVE":
            result["live_handoff"]="ACTIVE: next_actor is a committed checkpoint only. Read the complete current HH1 chain; a matching newer RESULT/BLOCK routes ARCH regardless of checkpoint. If lookup fails report the error, not waiting."
    docs=list(dict.fromkeys(docs))
    changed=set(docs)
    try:
        sha=head(root)
        result["head"]=sha
        if since and SHA.fullmatch(since):
            # Compare only the small relevant document set, plus local dirt.
            # Missing or unknown revisions fall back to reading current docs.
            if since != sha:
                git(root,"cat-file","-e",since+"^{commit}")
            # Only reuse an exact, tracked document. An ignored local file
            # absent from both revisions has no verifiable retained version.
            def paths(*args):
                return set(names(git(root,"--literal-pathspecs",*args,"-z","--",*docs)))
            changed=set(docs)-paths("ls-files","--cached")
            if since != sha:
                changed.update(paths("diff","--no-renames","--name-only",since,sha))
            changed.update(paths("diff","--no-renames","--name-only","HEAD"))
            changed.update(paths("diff","--cached","--no-renames","--name-only","HEAD"))
            result["compared_with"]=since
    except (Block,OSError,ValueError,subprocess.SubprocessError):
        changed=set(docs)
    retained=set(retained)
    result["read_now"]=always+[path for path in docs if path in changed or path not in retained]
    result["reuse_if_retained"]=[path for path in docs if path not in changed and path in retained]
    result["note"]="Reuse only documents actually read and still retained in this session. New chat, missing context or unread document: read it. Check live handoff and current state/packet. Use matching claim fields once. Consult missing fields at the source."
    return result


def lookup(root, kind, identifier):
    """Read the indexed JSON locally; return only the requested record."""
    need(isinstance(identifier,str) and 0<len(identifier)<=128,"invalid lookup ID")
    if kind in ("requirement","group","decision"):
        row = read_record(root,kind,identifier)
        if kind == "group" and row.get("status") not in RETIRED:
            if read(root,".harness/project.json")["schema"] == 2:
                hashes = contract_hashes(root, (read_record(root,"requirement",rid) for rid in row["requirements"]))
                if hashes:
                    return dict(row, contract_hashes=hashes)
        return row
    elif kind=="component":
        rows=read(root,".harness/design.json")["components"]
    else:
        raise Block("unsupported context lookup")
    found=[r for r in rows if r.get("id")==identifier]
    need(len(found)==1,"unknown or duplicate "+kind+" ID")
    return found[0]


def trial_scope(root, pid, dispatch):
    """Resolve a separately directed, read-only trial without activating product work."""
    need(ID.fullmatch(pid) and SHA.fullmatch(dispatch) and head(root) == dispatch,
         "use the exact trial ID and dispatch SHA supplied by ARCH")
    path = ".harness/packets/" + pid + ".json"
    need(not git(root, "status", "--porcelain", "--untracked-files=no"),
         "trial lookup requires a clean tracked checkout")
    def committed(name):
        return json.loads(git(root, "show", dispatch + ":" + name).decode("utf-8-sig"))
    q = committed(path)
    exp = q.get("experiment") or {}
    need(q.get("id") == pid and q.get("status") == "APPROVED" and q.get("trial_only") is True
         and q.get("approval_basis") and exp.get("mode") == "LOCAL_ONLY" and exp.get("authority"),
         "expected an approved local trial")
    base = exp.get("product_base_sha", "")
    need(SHA.fullmatch(base) and git(root, "show", "-s", "--format=%P", dispatch).strip() == base.encode()
         and names(git(root, "diff", "--name-only", "-z", base, dispatch)) == [path],
         "dispatch must change only the trial packet on its declared base")
    branch = git(root, "branch", "--show-current").decode().strip()
    need(branch and branch == exp.get("base_branch"), "unexpected trial branch")
    state = committed(".harness/state.json")
    need(state.get("status") == "READY" and state.get("active_packet") is None
         and state.get("next_actor") == "ARCH" and state.get("phase") == q.get("stage")
         and state.get("next_group") and state["next_group"] == q.get("group_id"),
         "trial does not match READY phase and group")
    need(isinstance(q.get("allowed_paths"), list) and q["allowed_paths"]
         and all(isinstance(a, str) and a and not a.endswith("/") for a in q["allowed_paths"]),
         "trial needs exact file paths")
    return committed(".harness/project.json"), q


def _ranges(spec):
    """Validate the full request before intersecting it with the source."""
    parts = spec.split(",")
    need(len(parts) <= 16, "use at most 16 intervals per file selection")
    for part in parts:
        need(re.fullmatch(r"[1-9][0-9]{0,6}(?:-[1-9][0-9]{0,6})?", part),
             "use one-based lines such as 10,21-38")
        start, _, end = part.partition("-")
        first, last = int(start), int(end or start)
        need(first <= last, "reversed range: put the smaller line number first")
        need(last - first < 300, "request at most 300 lines per interval")
        yield part, first, last


def excerpts(root, requests, trial=None, *, ranges=False):
    """Read working sources for active work or committed sources for a pinned trial."""
    from .project import packet
    need(0 < len(requests) <= 16, "request 1 to 16 file selections")
    if trial:
        p, q = trial_scope(root, *trial)
    else:
        pid = read(root, ".harness/state.json").get("active_packet")
        need(isinstance(pid, str), "no active packet")
        p, q, _ = packet(root, pid, execution=False)
    forbidden = (*PROTECTED, *p["phase_forbidden_paths"][q["stage"]])
    by_file = {}
    for name, anchor in requests:
        relative_path(name)
        need(anchor.strip() and len(anchor) <= 160 and anchor.isprintable(), "invalid source selection")
        need(any(path_matches(name, a) for a in q["allowed_paths"]) and
             not any(path_matches(name, a) for a in forbidden), "source outside packet scope")
        need(not any(part.startswith(".") for part in name.split("/")) and
             not name.lower().endswith((".key", ".env", ".p8", ".jks")), "private path")
        by_file.setdefault(name, {})[anchor] = None
    tracked = names(git(root, "--literal-pathspecs", "ls-files", "--cached", "-z", "--", *by_file))
    need(set(tracked) == set(by_file), "use exact tracked filenames")
    result = []
    for name, anchors in by_file.items():
        path = safe_file(root, name)
        need(path.is_file() and path.stat().st_size <= 1024 * 1024, "expected a source file up to 1 MiB")
        if trial:
            obj = trial[1] + ":" + name
            need(int(git(root, "cat-file", "-s", obj)) <= 1024 * 1024, "trial source too large")
            source = git(root, "cat-file", "blob", obj).decode("utf-8-sig")
        else:
            source = path.read_text(encoding="utf-8-sig")
        need("\0" not in source and "PRIVATE KEY-----" not in source, "binary or key material")
        lines = source.splitlines()
        windows = set()
        matches = []
        locations = set()
        trimmed, past = [], []
        for anchor in anchors:
            if ranges:
                for part, first, last in _ranges(anchor):
                    if first > len(lines):
                        past.append(part)
                        continue
                    if last > len(lines):
                        trimmed.append(part)
                    windows.update(range(first - 1, min(last, len(lines))))
                continue
            hits = [i for i, line in enumerate(lines) if anchor in line]
            matches.append({"count": len(hits), "lines": [i + 1 for i in hits[:3]]})
            if len(hits) > 3:
                matches[-1]["more_lines"] = [i + 1 for i in hits[3:15]]
                if len(hits) > 15:
                    matches[-1]["last_line"] = hits[-1] + 1
            locations.update(hits[:15])
            if hits:
                locations.add(hits[-1])
            for i in hits[:3]:
                windows.update(range(max(0, i - 5), min(len(lines), i + 8)))
        # Use the original line numbers even when redacting or clipping long lines.
        rows = []
        clipped = []
        remaining = 16000 // len(by_file)
        for i in sorted(windows):
            line = redact(lines[i])
            row = f"{i + 1} " + (line if len(line) <= 300 else line[:297] + "...")
            if len(row) + 1 > remaining:
                break
            remaining -= len(row) + 1
            rows.append(row)
            locations.discard(i)
            if len(line) > 300:
                clipped.append(i + 1)
        item = dict(path=name, line_count=len(lines), matches=matches, omitted_lines=len(windows)-len(rows),
                    excerpt="\n".join(rows))
        if trimmed:
            item["trimmed_at_eof"] = trimmed
        if past:
            item["past_eof"] = past
        if locations:
            item["location_only"] = [i + 1 for i in sorted(locations)]
        if clipped:
            item["clipped_lines"] = clipped
        result.append(item)
    return result
