"""Explicit setup-only onboarding work, separate from product HH1 tasks."""
from __future__ import annotations

from .common import *
from . import gates, publication
from .project import state_check

PLAN=".harness/setup.json"


def plan(root):
    p=profile(root)
    s=state_check(root)
    need(s["phase"]=="ONBOARDING","setup is available only during ONBOARDING")
    q=read(root,PLAN)
    need(ID.fullmatch(q.get("id","")) and q.get("status")=="APPROVED" and q.get("approval_basis")
         and type(q.get("issue")) is int and q["issue"]>0,"committed approved setup plan required")
    git(root,"cat-file","-e","HEAD:"+PLAN)
    need(PLAN not in changed_names(root),"setup plan must be committed")
    paths=q.get("allowed_paths")
    need(isinstance(paths,list) and paths,"setup scope missing")
    reserved=tuple(x for x in PROTECTED if x not in (".gitignore",".github/workflows/"))
    for name in paths:
        relative_path(name,prefix=True)
        need(not any(path_matches(name,x) or path_matches(x,name) for x in reserved),
             "setup may not change harness or architect contracts: "+name)
        if path_matches(name,".github/workflows/"):
            need(name==".github/workflows/project-ci.yml","setup may create only project CI workflow")
    commands=q.get("commands",[])
    need(isinstance(commands,list),"setup commands must be an approved list")
    for item in commands:
        gates.valid_argv(item["argv"])
        need(ID.fullmatch(item["id"]) and type(item["timeout_s"]) is int and 1<=item["timeout_s"]<=14400,
             "invalid setup command")
    need(len({item["id"] for item in commands})==len(commands),"duplicate setup command")
    mode=q.get("publication","AUTO_GIT")
    need(p["schema"]==1 or mode=="PR","isolated setup PR required")
    need(mode in ("AUTO_GIT","PR"),"invalid setup publication mode")
    return p,q


def manifest(root,q):
    from .vault import guard
    guard(root)
    changed=changed_names(root)
    need(all(any(path_matches(n,x) for x in q["allowed_paths"]) for n in changed),
         "setup has changes outside approved scope")
    return changed


def local(q,name):
    return ".harness/.run/setup/"+q["id"]+"/"+name


def run(root):
    p,q=plan(root)
    manifest(root,q)
    path=local(q,"commands.json")
    prior=read(root,path) if (root/path).is_file() else {"base":head(root),"results":{}}
    if prior["base"]!=head(root):
        prior={"base":head(root),"results":{}}
    for item in q["commands"]:
        gid=item["id"]
        if prior["results"].get(gid)==item:
            print(gid+" ALREADY_COMPLETED")
            continue
        code,elapsed,tail=gates.run_command(root,dict(item,inherit_env=p.get("toolchain_env",[])))
        print(f"{gid} {'PASS' if code==0 else 'FAIL'} {elapsed:.3f}s")
        if tail:
            print(tail)
        need(code==0,"setup command failed: "+gid)
        manifest(root,q)
        prior["results"][gid]=item
        write(root,path,prior)
    return {"status":"SETUP_COMMANDS_COMPLETE","id":q["id"]}


def verify(root):
    p,q=plan(root)
    changed=manifest(root,q)
    before=fingerprint(root,q["id"])
    blobs=changed_blobs(root,changed)
    file=local(q,"verify.json")
    (root/file).unlink(missing_ok=True)
    registry=gates.registry(root,p)
    phase="FRONTEND" if p["ui"]!="none" else "BACKEND"
    rows=[]
    for gate in gates.applicable(registry,p,phase):
        if not gate.get("local",True):
            rows.append({"id":gate["id"],"status":"NOT_RUN","seconds":0})
            continue
        row,tail=gates.execute(root,gate)
        rows.append({"id":row["id"],"status":row["status"],"seconds":row["seconds"]})
        print(row["id"]+" "+row["status"],flush=True)
        if tail:
            print(tail)
        need(not row["mandatory"] or row["status"]=="PASS","setup baseline failed: "+row["id"])
    need(before==fingerprint(root,q["id"]) and changed==manifest(root,q) and blobs==changed_blobs(root,changed),
         "setup baseline changed Git-visible files; configure generated outputs")
    report={"status":"SETUP_BASELINE_PASS","base":head(root),"candidate":before,"manifest":changed,"blobs":blobs,"results":rows}
    write(root,file,report)
    return report


def publish(root):
    p,q=plan(root)
    from .vault import guard
    guard(root)
    publication.origin_check(root,p)
    target=p["branch"] if q.get("publication","AUTO_GIT")=="AUTO_GIT" else "hh/setup-"+q["id"].lower()
    report=read(root,local(q,"verify.json"))
    need(report["status"]=="SETUP_BASELINE_PASS","setup baseline proof required")
    base=report["base"]
    current=head(root)
    tree_file=local(q,"tree.json")
    if current==base:
        need(report["candidate"]==fingerprint(root,q["id"]) and report["manifest"]==manifest(root,q)
             and report["blobs"]==changed_blobs(root,report["manifest"]),"setup changed after verification")
        if not report["manifest"]:
            return {"status":"NO_CHANGES","head":base,"branch":p["branch"]}
        expected=publication.remote_head(root,target)
        need(expected==base or (target!=p["branch"] and expected is None and publication.remote_head(root,p["branch"])==base),"setup remote base moved")
        entries=index_entries(root)
        raw=b"".join(os.fsencode(n)+b"\x00" for n in report["manifest"]
                     if n in entries or os.path.lexists(root/n))
        if raw:
            proc=subprocess.run(["git","-C",str(root),"--literal-pathspecs","add","-A","--pathspec-from-file=-","--pathspec-file-nul"],input=raw,capture_output=True,timeout=60)
            need(proc.returncode==0,"setup staging failed: "+diagnostic(proc.stderr))
        entries=index_entries(root)
        need(set(names(git(root,"diff","--cached","--no-renames","--name-only","-z","HEAD","--")))==set(report["manifest"])
             and all(entries.get(n)==v for n,v in report["blobs"].items())
             and not names(git(root,"diff","--name-only","-z","--"))
             and not names(git(root,"ls-files","--others","--exclude-standard","-z")),"setup staged candidate mismatch")
        tree=git(root,"write-tree").decode().strip()
        write(root,tree_file,{"tree":tree,"base":base})
        if publication.current_branch(root)!=target:
            git(root,"switch","-c",target)
        git(root,"commit","-m","Onboarding setup "+q["id"],timeout=120)
        current=head(root)
    saved=read(root,tree_file)
    need(saved["base"]==base and git(root,"show","-s","--format=%P",current).decode().split()==[base]
         and git(root,"rev-parse",current+"^{tree}").decode().strip()==saved["tree"]
         and not git(root,"status","--porcelain","--untracked-files=all").strip()
         and publication.current_branch(root)==target,"setup commit no longer matches tested tree")
    remote=publication.remote_head(root,target)
    if remote!=current:
        need(remote==base or (target!=p["branch"] and remote is None and publication.remote_head(root,p["branch"])==base),"setup branch moved")
        git(root,"push","origin","HEAD:refs/heads/"+target,timeout=120)
    need(publication.remote_head(root,target)==current,"setup publication readback mismatch")
    result={"status":"SETUP_PUBLISHED","head":current,"branch":target,"baseline":report["results"],
            "ci_event":"push" if target==p["branch"] else "pull_request"}
    if target!=p["branch"]:
        result["pr"]=publication.ensure_pr(root,p,q["id"],current,target)
    return result
