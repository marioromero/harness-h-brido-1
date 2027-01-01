"""CLI for the portable harness. Reviewed publication only; never deploy."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .common import *
from . import project, gates, proof, impact, design, context, ci, publication, setup, delivery
from .records import records, RETIRED
from .doctor import doctor,sync
from .handoff import live, post, recover_for_oc


def emit(value):
    print(json.dumps(value,ensure_ascii=False,indent=2))


def status(root):
    if not (root/".harness/project.json").is_file():
        return {"status":"BASE_TEMPLATE","next":"Start architect onboarding from START-HERE.md; if no repository or tools exist, follow docs/harness/BOOTSTRAP.md step 0."}
    p=profile(root)
    s=read(root,".harness/state.json")
    checks=read(root,".harness/readiness.json")["checks"]
    missing=[x for x in CHECKS if not project.receipt_ok(checks.get(x))]
    if "progress_by_phase" in s and type(s.get("retired_groups")) is int:
        stages=s["progress_by_phase"]
        retired=s["retired_groups"]
    else:
        rows=records(root,"group")
        retired=sum(r["status"] in RETIRED for r in rows)
        stages=project.progress_counts({r["id"]:r for r in rows})
    first=missing[0] if missing else None
    onboarding_stage=7 if first is None else min(CHECKS.index(first)+1,6)
    from .handoff import checkpoint_route
    return {"project":p["name"],"repository":p["repository"],"state":s,"continuation":checkpoint_route(root,s),
            "onboarding":{"completed":len(CHECKS)-len(missing),
            "total":len(CHECKS),"missing":missing,"next":first,"stage":onboarding_stage,"stages_total":7},"progress_by_phase":stages,
            "verified_total":sum(r["verified"] for r in stages.values()),"groups_total":sum(r["total"] for r in stages.values()),"retired_groups":retired}


def project_ci(root,packet_specific=None):
    p=profile(root)
    registry=gates.registry(root,p)
    state=read(root,".harness/state.json")
    groups=records(root,"group")
    phase=state["phase"]
    if phase in PHASES:
        verified=[r["stage"] for r in groups if r.get("status")=="VERIFIED" or
                  (r.get("status") in RETIRED and (r.get("evidence_ref") or r.get("evidence")))]
        phase=max([phase,*verified],key=PHASES.index)
    if phase=="ONBOARDING":
        phase="FRONTEND" if p["ui"]!="none" else "BACKEND"
    elif phase=="COMPLETE":
        phase=max((r["stage"] for r in groups),key=PHASES.index)
    if packet_specific is None:
        packet_specific=ci.packet_checks_required(root,state,os.environ.get("HH_BEFORE",""),os.environ.get("GITHUB_EVENT_NAME",""))
    if state.get("active_packet") and packet_specific:
        p,q,registry=project.packet(root,state["active_packet"],execution=False,allow_inactive=True)
        plan=[x for x in gates.plan_for_packet(root,p,q,registry) if x["kind"]=="file_check"] + gates.applicable(registry,p,q["regression_phase"],q.get("gate_ids",[]),ci=True)
        need(len({g["id"] for g in plan})==len(plan),"duplicate CI gate")
    else:
        plan=gates.applicable(registry,p,phase,ci=True)
    fail=False
    for gate in plan:
        if fail:
            print(gate["id"]+" NOT_RUN")
            continue
        result,tail=gates.execute(root,gate)
        print(f"{result['id']} {result['status']} {result['seconds']}s",flush=True)
        if result["mandatory"] and result["status"]!="PASS":
            # CI prints bounded redacted diagnostics, never raw full logs.
            if tail:
                print(tail)
            fail=True
    print("PROJECT_CI_FAIL" if fail else "PROJECT_CI_PASS")
    return int(fail)


def main(argv=None,root=None):
    root=Path(root or Path.cwd()).resolve()
    a=argparse.ArgumentParser(description="Hybrid Harness")
    sub=a.add_subparsers(dest="action",required=True)
    i=sub.add_parser("init")
    for key in ("name","repo"):
        i.add_argument("--"+key,required=True)
    i.add_argument("--branch",default="main")
    i.add_argument("--ui",choices=("none","web","native"),required=True)
    i.add_argument("--database",choices=("yes","no","local"),required=True,
                   help="server database (yes), no database (no), or client-only storage (local)")
    i.add_argument("--opencode-major",type=int,required=True)
    i.add_argument("--owner-language",default="es-CL")
    for cmd in ("status","doctor","ready","ci","impact","validate","design-prompt","baseline-clean","core-impact","product-mode"):
        sub.add_parser(cmd)
    setup_parser=sub.add_parser("setup")
    setup_parser.add_argument("step",choices=("check","run","verify","publish"))
    sync_parser=sub.add_parser("sync")
    sync_parser.add_argument("--carry",action="store_true")
    ctx=sub.add_parser("context")
    ctx.add_argument("--actor",choices=("ARCH","OC"),default="ARCH")
    ctx.add_argument("--since",help="Last exact revision of instructions retained in this chat")
    ctx.add_argument("--retained",action="append",default=[],help="Actually retained document path (repeatable)")
    ctx.add_argument("--trial", nargs=2, metavar=("ID", "DISPATCH_SHA"),
                     help="Only with --excerpt or --lines for an explicitly directed read-only trial")
    selection=ctx.add_mutually_exclusive_group()
    selection.add_argument("--excerpt", nargs=2, action="append", metavar=("PATH", "LITERAL"),
                           help="Read nearby lines in active packet sources, repeat per anchor")
    selection.add_argument("--lines", nargs=2, action="append", metavar=("PATH", "RANGES"),
                           help="Read numbered lines, e.g. 7,12-15. Repeat for more files")
    selection.add_argument("--requirement")
    selection.add_argument("--component")
    selection.add_argument("--group")
    selection.add_argument("--decision")
    h=sub.add_parser("handoff")
    h.add_argument("--actor",choices=("ARCH","OC"),default="OC")
    h.add_argument("--claim",action="store_true")
    h.add_argument("--diagnose",action="store_true",help="ARCH only: reconcile an unchanged dispatch without writes")
    h.add_argument("--restore-work",action="store_true",
                   help="restore the scoped work summary for an OC claim after context loss")
    h.add_argument("--emit",metavar="PACKET")
    for name in ("ci-check","ci-wait"):
        x=sub.add_parser(name)
        x.add_argument("sha")
        x.add_argument("--branch")
        x.add_argument("--event",choices=("push","pull_request"),default="push")
        x.add_argument("--allow-control",action="store_true",help="Dispatch/transition only; never product acceptance")
        if name=="ci-wait":
            x.add_argument("--timeout",type=int,default=600)
    deliver_parser=sub.add_parser("deliver")
    deliver_parser.add_argument("packet")
    deliver_parser.add_argument("--body-file")
    deliver_parser.add_argument("--timeout",type=int,default=600)
    post_parser=sub.add_parser("post")
    post_parser.add_argument("packet")
    post_parser.add_argument("--kind",choices=("RESULT","BLOCK"),required=True)
    post_parser.add_argument("--body-file",required=True)
    for cmd in ("plan","verify","proof","prepare-publication","stage-publication","publish-check","preflight","bind-review","publish","recover","prune"):
        x=sub.add_parser(cmd)
        x.add_argument("packet")
        if cmd=="plan":
            x.add_argument("--gate")
        if cmd=="verify":
            x.add_argument("--reuse",action="store_true")
        if cmd=="bind-review":
            x.add_argument("--response",required=True,help="JSON file containing the actual independent reviewer response")
    sub.add_parser("literal-check").add_argument("packet")
    merged=sub.add_parser("integration-check")
    merged.add_argument("packet")
    merged.add_argument("pr",type=int)
    merged.add_argument("base")
    merged.add_argument("head")
    sub.add_parser("progress")
    sub.add_parser("candidate-check")
    audit = sub.add_parser("audit")
    audit.add_argument("event")
    audit.add_argument("--observation", help="local normalized JSON for audit summarize")
    sub.add_parser("bundle").add_argument("base")
    secret=sub.add_parser("credentials",description="Private owner terminal only. Never pass values as arguments.")
    secret.add_argument("service")
    mode=secret.add_mutually_exclusive_group()
    mode.add_argument("--edit",action="store_true",help="Review all fields, Enter keeps current")
    mode.add_argument("--ensure",action="store_true",help="Fill only missing fields outside production")
    mode.add_argument("--rotate",metavar="FIELD",help="Replace one existing field by name")
    model=sub.add_parser("model")
    model.add_argument("role")
    model.add_argument("--available",action="append",required=True)
    model.add_argument("--reason")
    model.add_argument("--failed")
    sub.add_parser("db-check").add_argument("observation")
    args=a.parse_args(argv)
    try:
        action=args.action
        from . import vault,policy,remote
        if action=="literal-check":
            emit(remote.literal_check(root,args.packet))
        elif action=="credentials":
            vault.private_host()
            emit(vault.wizard(root,args.service,args.edit,ensure=args.ensure,rotate=args.rotate))
        elif action=="audit":
            if args.event=="summarize":
                from .observations import summarize
                need(args.observation,"audit summarize requires --observation")
                data=read(root,relative_path(args.observation))
                emit(summarize(data["events"],data["start_ms"],data["captured_ms"]))
            else:
                from .audit import mark
                need(not args.observation,"--observation is only used by audit summarize")
                emit(mark(root,args.event))
        elif action=="model":
            emit(policy.model(profile(root),args.role,args.available,args.reason,args.failed))
        elif action=="db-check":
            data=read(root,relative_path(args.observation))
            emit(policy.operation(read(root,".harness/delivery.json")["database"],data,data["action"],data["tables"]))
        elif action=="integration-check":
            emit(remote.integration(root,args.packet,args.pr,args.base,args.head))
        elif action=="bundle":
            emit(remote.bundle(root,args.base))
        elif action=="progress":
            groups=project.roadmap(root,profile(root),project.requirements(root))
            emit(policy.progress(root,groups))
        elif action=="candidate-check":
            p=profile(root) if (root/".harness/project.json").exists() else None
            if p and p["schema"]==2:
                ci.check_budget_updates(root,os.getenv("HH_BEFORE",""))
                ci.check_visual_updates(root,os.getenv("HH_BEFORE",""))
            if p and p["schema"]==2 and os.getenv("GITHUB_EVENT_NAME")=="pull_request":
                pid=project.state_check(root).get("active_packet")
                if pid and os.environ["GITHUB_HEAD_REF"]==publication.branch_name(p,pid,root):
                    emit(publication.committed_evidence(root,pid,head(root),os.environ["HH_BEFORE"]))
                elif os.environ["GITHUB_HEAD_REF"].startswith("hh/") and not os.environ["GITHUB_HEAD_REF"].startswith("hh/setup-"):
                    raise Block("no matching candidate")
        elif action=="init":
            emit({"status":"SCAFFOLDED_DRAFT","files":project.init(root,name=args.name,repository=args.repo,
                 branch=args.branch,ui=args.ui,database=args.database!="no",local_database=args.database=="local",
                 opencode_major=args.opencode_major,owner_language=args.owner_language)})
        elif action=="setup":
            if args.step=="check":
                p,q=setup.plan(root)
                emit({"status":"SETUP_APPROVED","plan":q,"changes":setup.manifest(root,q)})
            else:
                emit(getattr(setup,args.step)(root))
        elif action=="status":
            emit(status(root))
        elif action=="context":
            sources = args.excerpt or args.lines
            need(not args.trial or sources, "--trial requires --excerpt or --lines")
            if sources:
                items = context.excerpts(root, sources, args.trial, ranges=bool(args.lines))
                print(json.dumps(items, ensure_ascii=True, separators=(",", ":")))
            elif args.requirement:
                emit(context.lookup(root,"requirement",args.requirement))
            elif args.component:
                emit(context.lookup(root,"component",args.component))
            elif args.group:
                emit(context.lookup(root,"group",args.group))
            elif args.decision:
                emit(context.lookup(root,"decision",args.decision))
            else:
                print(json.dumps(context.route(root,args.actor,args.since,args.retained), ensure_ascii=False, separators=(",", ":")))
        elif action=="doctor":
            need((root/".harness/project.json").is_file(),
                 "doctor requires an installed project with .harness/project.json. For the template use status and validate.")
            result=doctor(root)
            emit(result)
            return int(any(x["status"]!="PASS" for x in result["checks"].values()))
        elif action=="design-prompt":
            print(design.prompt(root))
        elif action=="ready":
            p,req,groups,registry=project.readiness(root)
            emit({"status":"READY_STRUCTURE_VALID","requirements":len(req),"groups":len(groups),
                  "registered_gates":len(registry),"note":"Architect must independently verify original evidence and explicit owner receipts."})
        elif action=="validate":
            vault.guard(root)
            if (root/".harness/project.json").is_file():
                print(project.validate(root))
            print("HARNESS_CONTRACTS_PASS")
        elif action=="baseline-clean":
            need(not git(root,"status","--porcelain","--untracked-files=all").strip(), "baseline left Git-visible changes; inspect git status and configure generated paths in .gitignore")
            print("BASELINE_CLEAN")
        elif action=="preflight":
            from .handoff import work_packet
            work_packet(root,args.packet,require_clean=False)
            print("PREFLIGHT_PASS")
        elif action=="sync":
            emit(sync(root,args.carry))
        elif action=="handoff":
            from .handoff import emit_task
            need(args.emit is None or (args.actor=="ARCH" and args.emit and not (args.claim or args.restore_work)),
                 "--emit requires --actor ARCH and a packet without claim flags")
            need(not args.diagnose or (args.actor=="ARCH" and not (args.emit or args.claim or args.restore_work)),
                 "--diagnose requires --actor ARCH without dispatch or claim")
            result=emit_task(root,args.emit) if args.emit else live(root,args.actor,args.claim,
                        restore_work=args.restore_work,diagnose=args.diagnose)
            if args.claim:
                print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
            else:
                emit(result)
        elif action=="product-mode":
            return ci.product_mode(root)
        elif action=="core-impact":
            return ci.classify(root)
        elif action in ("ci-check","ci-wait"):
            observed=ci.check(root,args.sha,args.branch,args.event,args.allow_control) if action=="ci-check" else ci.wait(root,args.sha,args.branch,args.event,args.timeout,args.allow_control)
            emit(observed)
            return 0 if observed["status"]=="SUCCESS" else 2 if observed["status"]=="PENDING" else 1
        elif action=="deliver":
            body=None
            if args.body_file:
                body=(sys.stdin.read(10001) if args.body_file=="-" else
                      safe_file(root,args.body_file).read_text(encoding="utf-8"))
            result=delivery.deliver(root,args.packet,body,args.timeout)
            emit(result)
            return 2 if result["status"] =="CI_PENDING" else 1 if result["status"]=="CI_FAILED" else 0
        elif action=="post":
            emit(post(root,args.packet,args.kind,safe_file(root,args.body_file).read_text(encoding="utf-8")))
        elif action=="plan":
            p,q,registry=project.packet(root,args.packet,execution=False)
            plan=gates.plan_for_packet(root,p,q,registry)
            if args.gate:
                selected=[g for g in plan if g["id"]==args.gate]
                need(len(selected)==1,"unknown gate")
                emit(selected[0])
            else:
                for g in plan:
                    print(g["id"]+" | "+("mandatory" if g["mandatory"] else "optional")+" | "+str(g["timeout_s"])+"s | "+
                          (" ".join(g["argv"][:3]) if g["kind"]=="command" else g["kind"]))
        elif action=="verify":
            return int(proof.verify(root,args.packet,args.reuse or profile(root).get("reuse",{}).get("enabled",False))["verdict"]!="GATES_PASS")
        elif action=="proof":
            report=read(root,proof.local(args.packet,"latest.json"))
            emit({"packet":args.packet,"verdict":report["verdict"],"candidate":report["candidate"],
                  "run":report["run"],"verify_sha256":hash_file(root/proof.local(args.packet,"latest.json")),
                  "timings":[{k:r[k] for k in ("id","status","seconds")} for r in report["results"]],
                  "current_candidate_matches":report["candidate"]==fingerprint(root,args.packet)})
        elif action=="bind-review":
            emit(proof.bind_review(root,args.packet,read(root,relative_path(args.response))))
        elif action=="publish":
            emit(publication.publish(root,args.packet))
        elif action=="prune":
            emit(proof.prune_published(root,args.packet))
        elif action=="recover":
            emit(recover_for_oc(root,args.packet))
        elif action=="stage-publication":
            emit(proof.stage_publication(root,args.packet))
        elif action=="prepare-publication":
            emit({"status":"EVIDENCE_PREPARED","stage_explicitly":proof.prepare_publication(root,args.packet)})
        elif action=="publish-check":
            emit(proof.publish_check(root,args.packet))
        elif action=="ci":
            return project_ci(root)
        elif action=="impact":
            return impact.run(root)
        return 0
    except (Block,OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as exc:
        print("BLOCK: "+(redact(str(exc))[:1600] if isinstance(exc,Block) else "check inputs, tool or connection ("+type(exc).__name__+")"),file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
