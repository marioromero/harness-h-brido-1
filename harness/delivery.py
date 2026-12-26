"""One verified publication/CI/relay operation; no extra AI publisher turn."""
from __future__ import annotations

from .common import *
from . import publication,ci,handoff,proof


def deliver(root,pid,body,timeout=600):
    state,comments=handoff.live_comments(root)
    latest=handoff.latest_record(comments)
    need(state.get("active_packet")==pid and latest and latest["id"]==pid,"delivery packet mismatch")
    if latest["kind"]=="RESULT" and latest["src"]=="OC":
        return {"status":"ALREADY_POSTED","comment_id":latest["comment_id"],"head":latest["head"],
                "next_actor":"ARCH","sequence":latest["i"]}
    blocked=handoff.relay_exhaustion(root,pid,state,comments)
    if blocked is not None:
        return blocked
    if body is not None:
        need(body.strip() and len(body)<=10000 and redact(body)==body
             and not any(x.startswith(("HH1|","HH1-BUDGET ")) for x in body.splitlines()),"invalid delivery summary")
    observed=publication.publish(root,pid)
    checked=ci.wait(root,observed["head"],observed["branch"],observed["ci_event"],timeout)
    if profile(root)["schema"]==2:
        path=proof.local(pid,"remote.json")
        identity=[latest["comment_id"],latest["base"],observed["head"]]
        if body is None:
            previous=proof.load_optional(root,path)
            if isinstance(previous,dict) and previous.get("summary_for")==identity:
                body=previous.get("summary")
        record=dict(candidate=observed,ci=checked)
        if body:
            record.update(summary_for=identity,summary=body)
        write(root,path,record)
    body=body or "See exact PR diff and run references."
    if checked["status"]=="PENDING":
        return {"status":"CI_PENDING","next_actor":"OC","next_step":"RESUME_DELIVERY_AFTER_CI_CHANGE","publication":observed,"ci":checked}
    if checked["status"]!="SUCCESS":
        for row in checked.get("workflows",[]):
            if row.get("product_gate_failed"):
                # Same observed attempt is idempotent; a new CI attempt on the
                # same SHA is still an attempt, not a free rerun.
                run,attempt=row.get("run_id"),row.get("attempt")
                identity=observed["head"]
                if type(run) is int and run>0 and type(attempt) is int and attempt>0:
                    identity+=f":{run}:{attempt}"
                proof.record_failure(root,pid,identity,"CI")
        budget=proof.correction_snapshot(root,pid)
        count=proof.active_failures(budget)
        if proof.budget_exhausted(budget):
            blocked=handoff.relay_exhaustion(root,pid,state,comments,
                detail="CI did not succeed for published head "+observed["head"]+".")
            if blocked is not None:
                return dict(blocked,publication=observed,ci=checked)
        return {"status":"CI_FAILED","next_actor":"OC","next_step":"DIAGNOSE_FAILED_JOB","publication":observed,"ci":checked,"technical_failures":count}
    result=handoff.post(root,pid,"RESULT",body,observed=observed,checked=checked)
    return dict(result,publication=observed,ci=checked)
