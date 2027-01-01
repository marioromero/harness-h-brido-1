"""Exact-candidate final gates, optional original build reuse and publication."""
from __future__ import annotations

import os
import platform
import shutil
import sys
import time
import uuid
from pathlib import Path

from .common import *
from .gates import execute,plan_for_packet,adapter_env
from .project import packet,scope,string_criteria
from .records import read_record


def local(packet_id,name):
    need(ID.fullmatch(packet_id),"invalid packet ID")
    return ".harness/.run/"+packet_id+"/"+name


def report_path(pid,rid):
    need(re.fullmatch(r"[0-9a-f]{32}",rid),"invalid proof run ID")
    return local(pid,"run-"+rid+".json")


def age_ok(created,ttl):
    return type(created) in (int,float) and 0 <= time.time()-created <= ttl


def runtime(root,p,plan):
    policy=p.get("reuse",{})
    need(policy.get("enabled") is True and policy.get("reviewed_basis") and
         policy.get("isolated_environment") is True and policy.get("markers"),
         "runtime reuse not approved")
    # The Git fingerprint tracks link text and submodule pointers, not every
    # possible resolved dependency. Preserve ordinary full execution, but
    # never reuse a proof across such an unmodelled input boundary.
    need(not any(e["mode"] in ("120000","160000") for e in index_entries(root).values())
         and not any((root/name).is_symlink() for name in changed_names(root)),
         "linked inputs require fresh gate execution")
    ttl=policy.get("ttl_seconds",7200)
    need(type(ttl) is int and 0<ttl<=7200,"invalid proof TTL")
    markers={}
    for name in policy["markers"]:
        path=safe_file(root,name)
        need(path.is_file(),"dependency/runtime marker missing")
        markers[name]=hash_file(path)
    executables={}
    for g in plan:
        if g["kind"]!="command":
            continue
        name=g["argv"][0]
        exe=shutil.which(name)
        need(exe,"runtime executable unavailable")
        path=Path(exe).resolve()
        s=path.stat()
        executables[name]=[hash_bytes(str(path).encode("utf-8")),s.st_size,s.st_mtime_ns,s.st_ctime_ns]
    env={}
    for g in plan:
        if g["kind"]=="command":
            env[g["id"]]=hash_bytes(json.dumps(adapter_env(g),sort_keys=True).encode("utf-8"))
    for key in policy.get("environment_keys",[]):
        need(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",key) and not re.search(r"(?i)key|token|secret|pass|credential",key),
             "sensitive runtime key not allowed")
        # No values from actual credentials; only approved non-secret identity.
        env[key]=hash_bytes(os.environ.get(key,"").encode())
    return {"python":sys.version,"os":platform.platform(),"markers":markers,"executables":executables,"env":env}


def artifacts(root,g):
    result={}
    for name in g["reuse"]["artifacts"]:
        path=safe_file(root,name)
        need(path.is_file(),"build artifact missing")
        result[name]=hash_file(path)
    return result


def scoped(root,pid,g):
    return fingerprint(root,pid,g["reuse"]["exclude_paths"])


def original_valid(root,pid,g,proof,rt,ttl):
    try:
        if not age_ok(proof["created"],ttl) or proof["runtime"]!=rt or proof["definition"]!=g:
            return False
        path=root/report_path(pid,proof["run"])
        if path.is_symlink() or hash_file(path)!=proof["report_sha256"]:
            return False
        original=read(root,report_path(pid,proof["run"]))
        if (original["packet"]!=pid or original["run"]!=proof["run"] or original["created"]!=proof["created"]
                or original["runtime"]!=rt or original.get("reason")):
            return False
        results=[r for r in original["results"] if r["id"]==g["id"]]
        if len(results)!=1 or results[0]["status"]!="PASS" or results[0]["exit"]!=0 or results[0]["definition"]!=g:
            return False
        return proof["scope"]==scoped(root,pid,g) and proof["artifacts"]==artifacts(root,g)
    except (Block,OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        return False


def load_optional(root,path):
    try:
        p=root/path
        return None if p.is_symlink() else read(root,path)
    except (OSError,ValueError):
        return None


def validate_result(report,plan):
    need(report["verdict"]=="GATES_PASS","verification verdict not PASS")
    rows=report["results"]
    need([r["id"] for r in rows]==[g["id"] for g in plan],"verification plan changed")
    for row,g in zip(rows,plan):
        need(row["definition"]==g and row["mandatory"]==g["mandatory"],"gate definition changed")
        if g["mandatory"]:
            need(row["status"] in ("PASS","REUSED_PASS") and row["exit"]==0,"mandatory gate not successful")


def reused_valid(root,pid,report,rt,ttl):
    for row in report["results"]:
        if row["status"]=="REUSED_PASS":
            need(rt is not None and original_valid(root,pid,row["definition"],row["original"],rt,ttl),
                 "original build proof no longer valid")


MAX_ACTIVE_FAILURES=3
MAX_EPOCH_FAILURES=9


def failure_keys(entries):
    # Legacy identifiers are opaque. Never copy control characters or secrets
    # from a local cache into a public issue.
    return isinstance(entries,list) and all(isinstance(x,str) and x.strip()
        and x.isprintable() and redact(x)==x for x in entries)


def validate_budget(budget,epoch=None,*,group=None):
    """Structural validation only; ARCH must observe cause and proof independently."""
    need(isinstance(budget,dict) and type(budget.get("epoch")) is int and budget["epoch"]>=0
         and (epoch is None or type(epoch) is int and budget["epoch"]==epoch)
         and (group is None or budget.get("group",group)==group)
         and failure_keys(budget.get("failures"))
         and (budget["epoch"]==0 or budget.get("reconciliation")),
         "invalid group correction budget/epoch")
    resolved=budget.get("resolved",{})
    need(isinstance(resolved,dict) and set(resolved)<=set(budget["failures"]),
         "resolution must identify recorded failure keys")
    for item in resolved.values():
        need(isinstance(item,dict) and item.get("actor")=="ARCH"
             and item.get("classification") in ("FIXED","INFRASTRUCTURE","DIAGNOSED_FLAKE")
             and isinstance(item.get("sha"),str) and SHA.fullmatch(item["sha"]) and item["sha"]!="0"*40
             and all(isinstance(item.get(k),str) and item[k].strip() and len(item[k])<=600 and redact(item[k])==item[k]
                     for k in ("cause","evidence")), "invalid ARCH failure resolution")
    return budget


def active_failures(budget):
    return len(set(budget["failures"])-set(budget.get("resolved",{})))


def budget_exhausted(budget):
    return active_failures(budget)>=MAX_ACTIVE_FAILURES or len(set(budget["failures"]))>=MAX_EPOCH_FAILURES


def correction_count(root,pid,base="HEAD",*,dispatch_comments=None):
    need(ID.fullmatch(pid) and (base=="HEAD" or SHA.fullmatch(base)),"invalid correction budget identity")
    state=read(root,".harness/state.json")
    packet_path=".harness/packets/"+pid+".json"
    q=read(root,packet_path)
    group=q.get("group_id",pid)
    row=read_record(root,"group",group)
    epoch=state.get("correction_epoch",0)
    need(type(epoch) is int,"invalid technical correction epoch")
    durable=validate_budget(row.get("correction_budget",{"epoch":0,"failures":[]}),epoch,group=group)
    resolved=durable.get("resolved",{})
    # ARCH-owned committed group transition is the source for history and
    # closures; a dirty or locally rewritten control file cannot reset either.
    # For a live dispatch, read the approved base, not a candidate commit.
    original=json.loads(git(root,"show",base+":"+packet_path))
    need(q.get("id")==original.get("id")==pid and original.get("group_id",pid)==group,
         "correction group differs from committed packet")
    roadmap=json.loads(git(root,"show",base+":.harness/roadmap.json"))
    if roadmap.get("schema")==2:
        need(group in roadmap["groups"],"unknown committed correction group")
        committed=json.loads(git(root,"show",base+":.harness/groups/"+group+".json"))
    else:
        committed=next((g for g in roadmap["groups"] if g["id"]==group),{})
    need(committed.get("id")==group and committed.get("correction_budget",{"epoch":0,"failures":[]})==durable,
         "failure history and resolution must be committed by ARCH")
    path=".harness/.run/corrections/"+group+"-"+str(epoch)+".json"
    local_path=safe_file(root,path)
    data=read(root,path) if local_path.exists() else {"failures":[]}
    need(isinstance(data,dict) and failure_keys(data.get("failures"))
         and data.get("group",group)==group and type(data.get("epoch",epoch)) is int and data.get("epoch",epoch)==epoch,
         "invalid local correction history; reconcile")
    if dispatch_comments is not None:
        observed=set(data["failures"]) | live_failures(dispatch_comments,group,epoch)
        need(observed<=set(durable["failures"]),"ARCH must commit all pending failure keys before dispatch")
    # Union attempt keys, not counters. Never accept closures from scratch or live OC.
    data={"group":group,"epoch":epoch,"failures":sorted(set(durable["failures"])|set(data["failures"]))}
    if resolved:
        data["resolved"]=resolved
    return path,data


def correction_snapshot(root,pid,base="HEAD"):
    return correction_count(root,pid,base)[1]


def _unique_fields(pairs):
    fields=dict(pairs)
    need(len(fields)==len(pairs),"ambiguous live correction budget; reconcile")
    return fields


def live_failures(comments,group,epoch):
    """Current-epoch keys from accepted OC replies, without writing local state."""
    from .handoff import accepted_records
    failures=set()
    for record,item in accepted_records(comments):
        if record["kind"] not in ("RESULT","BLOCK") or record["src"]!="OC":
            continue
        lines=[line[len("HH1-BUDGET "):] for line in item.get("body","").splitlines()[1:]
               if line.startswith("HH1-BUDGET ")]
        if not lines:
            continue  # historical reply predating budget snapshots
        need(len(lines)==1,"ambiguous live correction budget; reconcile")
        try:
            snap=json.loads(lines[0],object_pairs_hook=_unique_fields)
        except ValueError:
            raise Block("invalid live correction budget; reconcile")
        need(isinstance(snap,dict) and snap.get("group")==group
             and type(snap.get("epoch")) is int and 0<=snap["epoch"]<=epoch
             and failure_keys(snap.get("failures")),
             "invalid live correction budget; reconcile")
        if snap["epoch"]==epoch:
            failures.update(snap["failures"])
    return failures


def restore_correction_budget(root,pid,comments,base="HEAD"):
    """Restore observed keys for OC. ARCH commits them on the next transition."""
    path,data=correction_count(root,pid,base)
    data["failures"]=sorted(set(data["failures"]) | live_failures(comments,data["group"],data["epoch"]))
    write(root,path,data)
    return data


def technical_gate_failure(report):
    # Setup/timeout/mutable-input errors require reconciliation, not another
    # code correction. Keep the gate verdict FAIL in every such case.
    return not report.get("reason") and any(r["mandatory"] and r["status"]=="FAIL" and
                r.get("exit") not in (124,127) for r in report["results"])



def record_failure(root,pid,run,kind):
    path,data=correction_count(root,pid)
    key=pid+":"+run+":"+kind
    if key not in data["failures"]:
        data["failures"].append(key)
        write(root,path,data)
    count=active_failures(data)
    print(f"TECHNICAL_FAILURES {count}/3 active; {len(data['failures'])}/9 epoch"+(" BLOCK: architect reconciliation required" if budget_exhausted(data) else ""))
    return count


def verify(root,pid,reuse=False):
    p,q,gates=packet(root,pid)
    plan=plan_for_packet(root,p,q,gates)
    need(all(g.get("local",True) for g in plan),"remote-only gate; use deliver")
    _,budget=correction_count(root,pid)
    need(not budget_exhausted(budget),"three technical failures unresolved or epoch cap reached; architect must reconcile before further retries")
    before=fingerprint(root,pid)
    manifest=scope(root,pid,q)
    blobs=changed_blobs(root,manifest)
    rt=None
    ttl=p.get("reuse",{}).get("ttl_seconds",7200)
    if reuse:
        try:
            rt=runtime(root,p,plan)
        except (Block,OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
            print("REUSE_OFF: "+str(exc)[:200])
    latest=local(pid,"latest.json")
    prior=load_optional(root,latest)
    if rt is not None and prior:
        try:
            need(prior["candidate"]==before and prior["blobs"]==blobs and prior["runtime"]==rt and age_ok(prior["created"],ttl),
                 "candidate/runtime changed")
            validate_result(prior,plan)
            original=root/report_path(pid,prior["run"])
            need(hash_file(original)==hash_file(root/latest),"original exact-tree report changed")
            reused_valid(root,pid,prior,rt,ttl)
            print("GATES_PASS REUSED_PREVIOUS_EXECUTION "+prior["run"])
            return prior
        except (Block,OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            pass

    # Invalidate the aggregate before every real attempt. A failed attempt
    # cannot leave an older successful result eligible for publication.
    (root/latest).unlink(missing_ok=True)
    (root/local(pid,"review.json")).unlink(missing_ok=True)
    cache_path=local(pid,"build-proofs.json")
    cache=load_optional(root,cache_path) if rt is not None else None
    (root/cache_path).unlink(missing_ok=True)
    cache=cache if isinstance(cache,dict) else {}
    created=time.time()
    run_id=uuid.uuid4().hex
    rows=[]
    diagnostics={}
    new_proofs={}
    reusable={}
    blocked=None
    for g in plan:
        gid=g["id"]
        if blocked:
            rows.append({"id":gid,"mandatory":g["mandatory"],"status":"NOT_RUN","exit":None,
                         "seconds":0,"definition":g,"blocked_by":blocked})
            continue
        old=cache.get(gid)
        if rt is not None and g.get("reuse") and old and original_valid(root,pid,g,old,rt,ttl):
            row={"id":gid,"mandatory":g["mandatory"],"status":"REUSED_PASS","exit":0,
                 "seconds":0,"definition":g,"original":old}
            rows.append(row)
            reusable[gid]=old
            print(gid+" REUSED_PASS (original "+old["run"]+")")
            continue
        scope_before=None
        if rt is not None and g.get("reuse"):
            try:
                scope_before=scoped(root,pid,g)
            except (Block,OSError,ValueError):
                pass
        row,tail=execute(root,g,packet=q)
        rows.append(row)
        if tail:
            diagnostics[gid]=tail
            if row["status"]=="FAIL":
                print(tail[-6000:],flush=True)
        print(f"{gid} {row['status']} {row['seconds']}s",flush=True)
        if g["mandatory"] and row["status"]!="PASS":
            blocked=gid
        if scope_before is not None and row["status"]=="PASS":
            try:
                if scoped(root,pid,g)==scope_before:
                    new_proofs[gid]={"created":created,"run":run_id,"runtime":rt,
                                     "definition":g,"scope":scope_before,"artifacts":artifacts(root,g)}
            except (Block,OSError,ValueError):
                pass
    verdict="GATES_FAIL" if blocked else "GATES_PASS"
    reason=None
    try:
        need(before==fingerprint(root,pid) and blobs==changed_blobs(root,manifest),"candidate changed during verification")
        if rt is not None:
            need(rt==runtime(root,p,plan),"runtime changed during verification")
        reused_valid(root,pid,{"results":rows},rt,ttl)
    except (Block,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        verdict="GATES_FAIL"
        reason=str(exc)[:300]
        try:
            after=changed_names(root)
            added=sorted(set(after)-set(manifest))
            modified=[n for n,v in changed_blobs(root,manifest).items() if blobs.get(n)!=v]
            affected=[n for n in sorted(set(added+modified)) if not evidence_path(n,pid)]
            if affected:
                reason += "; changed paths: "+", ".join(affected[:8])
                reason += "; configure stack-generated outputs during onboarding; do not blindly retry"
        except (Block,OSError,ValueError,subprocess.SubprocessError):
            pass
        print("VERIFY_BLOCK: "+reason)
        new_proofs={}
        reusable={}
    report={"schema":1,"packet":pid,"run":run_id,"created":created,"candidate":before,
            "manifest":manifest,"blobs":blobs,"runtime":rt,"results":rows,"verdict":verdict,"reason":reason}
    original=write(root,report_path(pid,run_id),report)
    write(root,latest,report)
    if diagnostics:
        path=local(pid,"diagnostics-"+run_id+".json")
        write(root,path,diagnostics)
        print("Diagnostics: "+path)
    for proof in new_proofs.values():
        proof["report_sha256"]=hash_file(original)
    if reusable or new_proofs:
        write(root,cache_path,dict(reusable,**new_proofs))
    if verdict=="GATES_FAIL" and technical_gate_failure(report):
        record_failure(root,pid,run_id,"GATES")
    elif verdict=="GATES_FAIL":
        print("RECONCILE_ENVIRONMENT_OR_CANDIDATE: no technical retry consumed")
    print(verdict+" "+run_id+" fingerprint="+before["digest"])
    return report


def check_review_criteria(q,review):
    checked=review.get("checked")
    need(string_criteria(checked),"independent reviewer criteria missing")
    if review.get("verdict") in ("APPROVED","APROBADO"):
        need(set(q["acceptance"])<=set(checked),"independent reviewer did not cover all packet acceptance criteria")


def resume_step(root,pid):
    if profile(root)["schema"]==2:
        return "CHECK_EXISTING_DIFF_OR_DELIVER"
    # No new gate run, no new review. Continue only evidence that still
    # matches the current exact candidate and approved runtime policy.
    try:
        report=load_optional(root,local(pid,"latest.json"))
        if not report:
            return "IMPLEMENT_OR_VERIFY"
        review=load_optional(root,local(pid,"review.json"))
        if review and review.get("verdict") in ("APPROVED","APROBADO"):
            approved(root,pid)
            return "DELIVER"
        p,q,gates=packet(root,pid)
        plan=plan_for_packet(root,p,q,gates)
        validate_result(report,plan)
        need(report["packet"]==pid and report["candidate"]==fingerprint(root,pid)
             and report["manifest"]==scope(root,pid,q)
             and report["blobs"]==changed_blobs(root,report["manifest"]),
             "candidate changed")
        need(hash_file(root/report_path(pid,report["run"]))==hash_file(root/local(pid,"latest.json")),
             "verification report changed")
        rt=report.get("runtime")
        if rt is not None:
            need(rt==runtime(root,p,plan),"runtime changed")
        reused_valid(root,pid,report,rt,p.get("reuse",{}).get("ttl_seconds",7200))
        if review and review.get("verdict")=="CHANGES_REQUIRED":
            return "IMPLEMENT"
        return "REVIEW"
    except (Block,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        return "IMPLEMENT_OR_VERIFY"


def approved(root,pid):
    need(not budget_exhausted(correction_snapshot(root,pid)),"correction budget exhausted")
    p,q,gates=packet(root,pid)
    plan=plan_for_packet(root,p,q,gates)
    report=read(root,local(pid,"latest.json"))
    need(report["packet"]==pid and report["candidate"]==fingerprint(root,pid),"candidate no longer matches final verification")
    need(report["manifest"]==scope(root,pid,q),"changed-file manifest mismatch")
    need(report["blobs"]==changed_blobs(root,report["manifest"]),"candidate Git blobs changed")
    validate_result(report,plan)
    path=root/report_path(pid,report["run"])
    report_hash=hash_file(root/local(pid,"latest.json"))
    need(hash_file(path)==report_hash,"original report mismatch")
    rt=None
    if report["runtime"] is not None:
        rt=runtime(root,p,plan)
        need(rt==report["runtime"],"verified runtime changed")
    reused_valid(root,pid,report,rt,p.get("reuse",{}).get("ttl_seconds",7200))
    review=read(root,local(pid,"review.json"))
    need(review.get("packet")==pid and review.get("verdict") in ("APPROVED","APROBADO") and review.get("reviewer")=="hh-reviewer"
         and review.get("independent") is True and review.get("candidate_digest")==report["candidate"]["digest"]
         and review.get("verify_sha256")==report_hash and review.get("checked") and review.get("observed_at"),
         "independent exact-candidate QA missing")
    check_review_criteria(q,review)
    return p,q,report,review


def bind_review(root,pid,response):
    """Bind the actual independent review response to the observed run.
    Hashes are derived by code; role independence remains a workflow fact.
    """
    need(not budget_exhausted(correction_snapshot(root,pid)),"correction budget exhausted")
    p,q,gates=packet(root,pid)
    report=read(root,local(pid,"latest.json"))
    validate_result(report,plan_for_packet(root,p,q,gates))
    need(report["candidate"]==fingerprint(root,pid),"review candidate changed")
    need(response.get("run")==report["run"] and response.get("packet")==pid,
         "review response is for a different verification run")
    need(response.get("reviewer")=="hh-reviewer" and response.get("verdict") in ("APPROVED","CHANGES_REQUIRED")
         and isinstance(response.get("checked"),list) and response["checked"]
         and response.get("observed_at"),"independent reviewer response incomplete")
    check_review_criteria(q,response)
    latest=root/local(pid,"latest.json")
    digest=hash_file(latest)
    need(hash_file(root/report_path(pid,report["run"]))==digest,"original verification report changed")
    review=dict(response,independent=True,candidate_digest=report["candidate"]["digest"],verify_sha256=digest)
    write(root,local(pid,"review.json"),review)
    if review["verdict"]=="CHANGES_REQUIRED":
        record_failure(root,pid,report["run"],"QA")
    return {"status":review["verdict"],"packet":pid,"run":report["run"]}


def prune_published(root,pid):
    need(ID.fullmatch(pid),"invalid packet ID")
    q=read(root,".harness/packets/"+pid+".json")
    group=read_record(root,"group",q.get("group_id",pid))
    from .project import verified_group
    need(group["status"]=="VERIFIED","cleanup requires an accepted group")
    state=read(root,".harness/state.json")
    if state.get("active_packet"):
        active=read(root,".harness/packets/"+state["active_packet"]+".json")
        need(active.get("group_id",active["id"])!=group["id"],"never prune active group")
    verified_group(group,root)
    prefix="docs/work/evidence/"+pid+"/"
    verify=root/(prefix+"VERIFY.json")
    review=root/(prefix+"REVIEW.json")
    need(verify.is_file() and review.is_file(),"published evidence unavailable")
    # Check the actual committed copies, not a merely prepared publication.
    for name in (prefix+"VERIFY.json",prefix+"REVIEW.json"):
        need((root/name).read_bytes()==git(root,"show","HEAD:"+name),"published proof differs from committed copy")
    removed=[]
    report=read(root,prefix+"VERIFY.json")
    need(report["packet"]==pid and report["verdict"]=="GATES_PASS","published proof not successful")
    candidates=[(local(pid,"latest.json"),prefix+"VERIFY.json"),
                (local(pid,"review.json"),prefix+"REVIEW.json"),
                (report_path(pid,report["run"]),prefix+"VERIFY.json")]
    for row in report["results"]:
        if row["status"]=="REUSED_PASS":
            rid=row["original"]["run"]
            candidates.append((report_path(pid,rid),prefix+"ORIGINAL-"+rid+".json"))
    for name,durable in candidates:
        path=root/name
        source=root/durable
        if path.is_file() and source.is_file() and not path.is_symlink() and not source.is_symlink():
            if path.read_bytes()==source.read_bytes() and source.read_bytes()==git(root,"show","HEAD:"+durable):
                path.unlink()
                removed.append(name)
    return {"status":"PRUNED_PUBLISHED_DUPLICATES","removed":removed}


def publication_files(root,pid,report):
    prefix="docs/work/evidence/"+pid+"/"
    files={prefix+"VERIFY.json":root/local(pid,"latest.json"),
           prefix+"REVIEW.json":root/local(pid,"review.json")}
    for row in report["results"]:
        if row["status"]=="REUSED_PASS":
            rid=row["original"]["run"]
            files[prefix+"ORIGINAL-"+rid+".json"]=root/report_path(pid,rid)
    return files


def prepare_publication(root,pid):
    p,q,report,review=approved(root,pid)
    files=publication_files(root,pid,report)
    for name,source in files.items():
        dest=safe_file(root,name)
        need(not dest.exists() or dest.read_bytes()==source.read_bytes(),"final evidence already exists with different content; use new packet")
    for name,source in files.items():
        dest=root/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(source.read_bytes())
    return sorted(set(report["manifest"])|set(files))


def stage_publication(root,pid):
    need(not budget_exhausted(correction_snapshot(root,pid)),"correction budget exhausted")
    if profile(root)["schema"]==2:
        from .remote import stage
        return stage(root,pid)
    paths=prepare_publication(root,pid)
    # Stage only exact reviewed paths, including deletions. NUL stdin avoids
    # Windows argument limits and Git pathspec interpretation.
    entries=index_entries(root)
    # An already-staged deletion is absent from the index and worktree.
    # Git add cannot match it, but publish_check still validates its absence.
    raw=b"".join(os.fsencode(name)+b"\x00" for name in paths
                 if name in entries or os.path.lexists(root/name))
    result=subprocess.run(["git","-C",str(root),"--literal-pathspecs","add","-A",
                           "--pathspec-from-file=-","--pathspec-file-nul"],
                          input=raw,capture_output=True,timeout=60)
    need(result.returncode==0,"staging failed: "+diagnostic(result.stderr))
    return publish_check(root,pid)


def publish_check(root,pid):
    p,q,report,review=approved(root,pid)
    files=publication_files(root,pid,report)
    expected=set(report["manifest"])|set(files)
    for name,source in files.items():
        need(safe_file(root,name).is_file() and hash_file(root/name)==hash_file(source),"final evidence differs")
    staged=set(names(git(root,"diff","--cached","--no-renames","--name-only","-z","HEAD","--")))
    need(staged==expected,"staged paths do not equal exact reviewed manifest and selected evidence")
    entries=index_entries(root)
    expected_blobs=dict(report["blobs"],**changed_blobs(root,sorted(files)))
    need(all(entries.get(name)==blob for name,blob in expected_blobs.items()),"staged blob/mode differs from reviewed candidate")
    need(not names(git(root,"diff","--name-only","-z","--")),"unstaged tracked change remains")
    need(not names(git(root,"ls-files","--others","--exclude-standard","-z")),"untracked source remains")
    return {"status":"PUBLISH_READY","candidate":report["candidate"],"paths":sorted(expected),"mode":p["publication"]}
