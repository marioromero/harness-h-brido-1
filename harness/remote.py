"""A topic may carry unverified code. Exact CI and scope qualify the topic for ARCH verification."""
from .common import *
from . import handoff, publication, vault
from .project import packet
from .gates import plan_for_packet

DANGER=re.compile(r"auth|permission|privilege|tenant|password|secret|migrat|payment|billing|money|balance|security|clinical|concurren|access.control|public.api|integrity|privacy|privacidad|isolat|aislamient|consent|integridad|autoriz|permiso|dinero|saldo|pago",re.I)


def floor(q):
    n=q.get("risk_floor")
    need(type(n) is int and 0<=n<=3 and isinstance(q.get("risks"),list)
         and type(q.get("review_required")) is bool,"approved risk contract missing")
    need(n!=0 or q.get("replacements"),"literal scope missing")
    return 3 if q["risks"] else n


def replacement_paths(q):
    replacements = q.get("replacements", [])
    need(isinstance(replacements, list), "ARCH: use an ordered list of replacements")
    for item in replacements:
        need(isinstance(item, dict) and all(isinstance(item.get(k), str) for k in ("path", "old", "new"))
             and item["old"] and item["old"] != item["new"], "ARCH: provide exact path, old and new for each replacement")
    return [item["path"] for item in replacements]


def path_risk(p, name):
    return max((v for k, v in p["risk_paths"].items() if path_matches(name, k)), default=3)


def literal_targets(root,q,base,paths):
    expected={}
    for i,item in enumerate(q["replacements"],1):
        name=relative_path(item["path"])
        old,new=item["old"],item["new"]
        need(old and old!=new and name in paths,"invalid objective "+str(i))
        if name not in expected:
            expected[name]=git(root,"show",base+":"+name)
        need(expected[name].count(old.encode())==1,"ambiguous objective "+str(i))
        expected[name]=expected[name].replace(old.encode(),new.encode(),1)
    return expected


def literals(root,q,base,ref,paths):
    expected=literal_targets(root,q,base,paths)
    need(set(expected)==set(paths),"additional files outside literal batch")
    for name,data in expected.items():
        if ref is None:
            actual=safe_file(root,name).read_bytes()
            need(actual==data or actual.replace(b"\r\n",b"\n")==data,"literal mismatch: "+name)
            continue
        need(git(root,"show",ref+":"+name)==data and
             git(root,"ls-tree",ref,"--",name).split()[:1]==git(root,"ls-tree",base,"--",name).split()[:1],
             "literal difference or mode mismatch: "+name)


def critical_coverage(p,plan):
    need(p["critical_gates"] and set(p["critical_gates"])<={g["id"] for g in plan if g["mandatory"] and g["kind"]=="command"},
         "critical coverage missing; expand approved plan")


def inspect(root,p,q,registry,base,ref):
    need(SHA.fullmatch(base) and SHA.fullmatch(ref),"invalid comparison")
    level=floor(q)
    if git(root,"cat-file","-t",ref).strip()==b"commit":
        need(publication.ancestor(root,base,ref) and not git(root,"rev-list","--merges",base+".."+ref),
             "topic history must extend exact approved base without merges")
        history=names(git(root,"log","--format=","--name-only","--no-renames","-z",base+".."+ref))
        for name in history:
            relative_path(name)
            need(any(path_matches(name,x) for x in q["allowed_paths"])
                 and not any(path_matches(name,x) for x in (*PROTECTED,*p["phase_forbidden_paths"][q["stage"]])),
                 "unapproved intermediate commit")
    git(root,"diff","--check",base,ref,"--")
    paths=names(git(root,"diff","--no-renames","--name-only","-z",base,ref,"--"))
    need(paths,"empty candidate")
    for name in paths:
        relative_path(name)
        need(any(path_matches(name,a) for a in q["allowed_paths"]) and
             not any(path_matches(name,a) for a in (*PROTECTED,*p["phase_forbidden_paths"][q["stage"]])),
             "candidate outside approved scope")
        level=max(level,path_risk(p,name))
    raw=git(root,"diff","--no-renames","--no-ext-diff","--no-textconv","-U0",base,ref,"--")
    lines=raw.decode("utf8","replace").splitlines()
    if any(DANGER.search(s) or s.startswith(("Binary files ","new file mode 120","new file mode 160","new mode ")) for s in lines):
        level=3
    if not q.get("replacements") and level==0:
        level=1
    if q.get("replacements"):
        literals(root,q,base,ref,paths)
    plan=plan_for_packet(root,p,q,registry)
    if level==3:
        critical_coverage(p,plan)
    tree=git(root,"rev-parse",ref+"^{tree}").decode().strip()
    return dict(base=base,head=ref,tree=tree,risk=level,review_focus=level==3 or q["review_required"],
                files=len(paths),objectives=len(q.get("replacements",[])) or len(q["acceptance"]))


def stage(root,pid):
    vault.guard(root)
    p,q,registry=packet(root,pid)
    need(p["schema"]==2,"requires PR profile")
    paths=changed_names(root)
    need(paths and not any(evidence_path(n,pid) for n in paths),"empty change or local evidence in product diff")
    base=read(root,".harness/.run/"+pid+"/handoff.json")["base"]
    entries=index_entries(root)
    raw=b"".join(os.fsencode(n)+b"\x00" for n in paths if n in entries or os.path.lexists(root/n))
    if raw:
        proc=subprocess.run(["git","-C",str(root),"--literal-pathspecs","add","-A",
                             "--pathspec-from-file=-","--pathspec-file-nul"],input=raw,capture_output=True,timeout=60)
        need(proc.returncode==0,"staging failed; inspect local Git status")
    tree=git(root,"write-tree").decode().strip()
    need(not git(root,"diff","--name-only","--"),"unstaged changes")
    return inspect(root,p,q,registry,base,tree)


def bundle(root,base):
    vault.guard(root)
    sha=head(root)
    need(SHA.fullmatch(base) and publication.ancestor(root,base,sha),"invalid base")
    paths=names(git(root,"diff","--no-renames","--name-only","-z",base,sha,"--"))
    for path in paths:
        relative_path(path)
    rows=git(root,"diff","--no-renames","--numstat",base,sha,"--").decode("utf8","replace").splitlines()
    return dict(base=base,head=sha,tree=git(root,"rev-parse","HEAD^{tree}").decode().strip(),
                changes=git(root,"diff","--no-renames","--name-status",base,sha,"--").decode("utf8","replace").splitlines()[:40],
                stats=rows[:40],omitted=len(rows[40:]),content="omitted; inspect exact Git blobs",
                dirty_excluded=bool(changed_names(root)),evidence="GitHub Actions for "+sha)


def qualify(root,p,pid,candidate,checked,*,merged=None):
    sha=candidate["head"]
    base=candidate["base"]
    target=candidate["branch"]
    repo=p["repository"]
    need(checked["status"]=="SUCCESS" and checked["event"]=="pull_request" and checked["sha"]==sha
         and checked["branch"]==target and len(checked["workflows"])==len(p["ci"]["workflows"])
         and {w["workflow"] for w in checked["workflows"] if w.get("basis")=="EXECUTED"
              and all(type(w.get(key)) is int and w[key]>0 for key in ("run_id","attempt"))
              and w["status"]=="SUCCESS"}==set(p["ci"]["workflows"]),"incomplete remote proof")
    need(target==publication.branch_name(p,pid,root) and target!=p["branch"],"wrong topic")
    pr=candidate.get("pr") or publication.ensure_pr(root,p,pid,sha,target,base=base)
    need(type(pr) is int and pr>0,"invalid PR number")
    endpoint=f"repos/{repo}/pulls/{pr}"
    live=handoff.gh_json("api",endpoint)
    need(live.get("number",pr)==pr and live["base"].get("repo",{}).get("full_name",repo)==repo,
         "PR number or repository mismatch")
    if merged:
        need(live["merged"] is True and live["merge_commit_sha"]==merged,"different merge commit")
    else:
        need(live["state"]=="open" and live["base"]["sha"]==base,"stale PR base")
    need(live["head"]["sha"]==sha and live["head"]["ref"]==target
         and live["head"]["repo"]["full_name"]==repo and live["base"]["ref"]==p["branch"]
         and publication.remote_head(root,p["branch"])==(merged or base),
         "PR head/base changed; requalify")
    return dict(candidate,pr=pr,qa="NOT_REQUIRED",review_ref=None)


def literal_check(root,pid):
    """Unstaged, local-only fast feedback for an already claimed clean session."""
    need(ID.fullmatch(pid),"packet ID required")
    base=head(root)
    claim=read(root,".harness/.run/"+pid+"/handoff.json")
    need(claim["base"]==base,"claim changed")
    q=json.loads(git(root,"show",base+":.harness/packets/"+pid+".json"))
    need(q["id"]==pid and q["status"]=="APPROVED" and floor(q)==0,"expected approved literal batch")
    paths=changed_names(root)
    p=profile(root)
    for name in paths:
        relative_path(name)
        need(any(path_matches(name,x) for x in q["allowed_paths"]) and
             not any(path_matches(name,x) for x in (*PROTECTED,*p["phase_forbidden_paths"][q["stage"]]))
             and path_risk(p,name)==0,
             "outside approved literal boundaries")
    need(not git(root,"diff","--cached","--name-only","--"),"check staged changes separately")
    literals(root,q,base,None,paths)
    diff=git(root,"diff","--no-ext-diff","--no-textconv","-U0",base,"--")
    need(not DANGER.search(diff.decode("utf8","replace")) and b"new mode " not in diff,
         "potential critical change; escalate")
    return dict(status="EDITED_ONLY",base=base,objectives=len(q["replacements"]),files=len(paths))


def integration(root,pid,pr,base,sha):
    """Read-only ARCH receipt builder. Requires an exact already merged checkout."""
    from . import ci
    p=profile(root)
    need(p["schema"]==2 and type(pr) is int and pr>0 and SHA.fullmatch(base)
         and SHA.fullmatch(sha),"exact integration inputs required")
    merged=head(root)
    need(not changed_names(root) and git(root,"show","-s","--format=%P",merged).decode().split()==[base,sha],
         "expected clean exact two-parent integration")
    need(git(root,"rev-parse",merged+"^{tree}")==git(root,"rev-parse",sha+"^{tree}"),
         "integration tree changed")
    target=publication.branch_name(p,pid,root)
    candidate=publication.committed_evidence(root,pid,sha,base)
    candidate.update(branch=target,pr=pr)
    checked=ci.check(root,sha,target,"pull_request")
    proof=qualify(root,p,pid,candidate,checked,merged=merged)
    final=ci.check(root,merged,p["branch"],"push")
    need(final["status"]=="SUCCESS" and final["workflows"] and
         all(w["basis"]=="EXECUTED" or w["basis"].startswith("MERGE_REUSED:") for w in final["workflows"]),
         "post-merge CI unavailable")
    packet_path=".harness/packets/"+pid+".json"
    from .policy import merge_reuse_receipt
    merge_reuse_receipt(dict(base=base,published_sha=sha,tree=proof["tree"],risk=proof["risk"],
                             ci_runs={w["workflow"]:dict(w,sha=checked["sha"]) for w in checked["workflows"]},
                             integration_receipt=final),required=True)
    return dict(group_id=read(root,packet_path).get("group_id",pid),packet_id=pid,
                packet_blob=git(root,"rev-parse",sha+":"+packet_path).decode().strip(),
                published_sha=sha,integrated_sha=merged,tree=proof["tree"],base=base,pr=pr,
                qa=proof["qa"],review_ref=proof["review_ref"],risk=proof["risk"],ci="SUCCESS",
                gates="REMOTE",verify_ref=f"https://github.com/{p['repository']}/pull/{pr}/checks",
                ci_runs={w["workflow"]:dict(w,sha=sha) for w in checked["workflows"]},
                integration_receipt=final,arch_ux=None,owner_acceptance=None)
