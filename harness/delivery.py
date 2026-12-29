"""One verified publication/CI/relay operation; no extra AI publisher turn."""
from __future__ import annotations

from .common import *
from . import publication,ci,handoff,proof


def record_ci_failures(root,pid,observed,checked,previous):
    need(checked.get("status")=="FAILURE" and checked.get("sha")==observed["head"] and
         checked.get("branch")==observed["branch"] and checked.get("event")==observed["ci_event"],
         "CI failure identity mismatch; inspect the exact run before charging")
    for row in checked.get("workflows",[]):
        if not row.get("product_gate_failed"):
            continue
        run,attempt=row.get("run_id"),row.get("attempt")
        identity=observed["head"]
        if type(run) is int and run>0 and type(attempt) is int and attempt>0:
            # 2.6.2 charged by SHA. Avoid charging an upgrade again only if
            # the saved CI observation identifies this exact failed attempt.
            old=previous.get("ci") if isinstance(previous,dict) else None
            if (isinstance(old,dict) and old.get("status")=="FAILURE" and old.get("sha")==identity
                    and old.get("branch")==observed["branch"] and old.get("event")==observed["ci_event"]
                    and isinstance(old.get("workflows"),list) and row in old["workflows"]
                    and pid+":"+identity+":CI" in proof.correction_snapshot(root,pid)["failures"]):
                continue
            identity+=f":{run}:{attempt}"
        proof.record_failure(root,pid,identity,"CI")


def check_summary(body):
    need(isinstance(body,str) and body.strip() and len(body)<=10000 and redact(body)==body
         and not any(x.startswith(("HH1|","HH1-BUDGET ")) for x in body.splitlines()),"invalid delivery summary")


def deliver(root,pid,body,timeout=600):
    state,comments=handoff.live_comments(root)
    latest=handoff.latest_record(comments)
    need(state.get("active_packet")==pid and latest and latest["id"]==pid,"delivery packet mismatch")
    need(state.get("status")=="ACTIVE","packet is not executable")
    last=state.get("last_consumed")
    if latest["kind"] in (*handoff.VISUAL_NOTES,"CLOSE") or int(latest["i"])<=int(last or 0):
        return handoff.pending(comments,"OC",pid,None,last)
    if latest["kind"]=="RESULT" and latest["src"]=="OC":
        return {"status":"ALREADY_POSTED","comment_id":latest["comment_id"],"head":latest["head"],
                "next_actor":"ARCH","next_step":"REVIEW_LIVE_REPLY","sequence":latest["i"]}
    blocked=handoff.relay_exhaustion(root,pid,state,comments)
    if blocked is not None:
        return blocked
    if body is not None:
        check_summary(body)
    observed=publication.publish(root,pid)
    remote=profile(root)["schema"]==2
    if remote:
        path=proof.local(pid,"remote.json")
        previous=proof.load_optional(root,path)
        identity=[latest["comment_id"],latest["base"],observed["head"]]
        if body is None and isinstance(previous,dict) and previous.get("summary_for")==identity:
            body=previous.get("summary")
            if body is not None:
                check_summary(body)
        elif body:
            # Preserve findings if the shell exits while waiting for CI. Keep
            # the prior observation intact for legacy failure reconciliation.
            checkpoint=dict(previous) if isinstance(previous,dict) else {}
            checkpoint.update(summary_for=identity,summary=body)
            write(root,path,checkpoint)
    checked=ci.wait(root,observed["head"],observed["branch"],observed["ci_event"],timeout)
    if checked["status"] not in ("SUCCESS","PENDING"):
        # Persist the charge before replacing the previous observation.
        record_ci_failures(root,pid,observed,checked,previous if remote else None)
    if remote:
        record=dict(candidate=observed,ci=checked)
        if body:
            record.update(summary_for=identity,summary=body)
        write(root,path,record)
    body=body or "See exact PR diff and run references."
    if checked["status"]=="PENDING":
        return {"status":"CI_PENDING","next_actor":"OC","next_step":"RESUME_DELIVERY_AFTER_CI_CHANGE","publication":observed,"ci":checked}
    if checked["status"]!="SUCCESS":
        budget=proof.correction_snapshot(root,pid)
        count=proof.active_failures(budget)
        if proof.budget_exhausted(budget):
            blocked=handoff.relay_exhaustion(root,pid,state,comments,
                detail="CI did not succeed for published head "+observed["head"]+".")
            if blocked is not None:
                return dict(blocked,publication=observed,ci=checked)
        return {"status":"CI_FAILED","next_actor":"OC","next_step":"DIAGNOSE_FAILED_JOB","publication":observed,"ci":checked,"technical_failures":count}
    result=handoff.post(root,pid,"RESULT",body,observed=observed,checked=checked,expected_task=latest)
    return dict(result,publication=observed,ci=checked)
