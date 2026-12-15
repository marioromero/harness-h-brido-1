"""One reviewed publication/CI/relay operation; no extra AI publisher turn."""
from __future__ import annotations

from .common import *
from . import publication,ci,handoff,proof


def deliver(root,pid,body,timeout=600):
    state,comments=handoff.live_comments(root)
    latest=handoff.latest_record(comments)
    need(state.get("active_packet")==pid and latest and latest["id"]==pid,"delivery packet mismatch")
    if latest["kind"]=="RESULT" and latest["src"]=="OC":
        return {"status":"ALREADY_POSTED","comment_id":latest["comment_id"],"head":latest["head"]}
    observed=publication.publish(root,pid)
    checked=ci.wait(root,observed["head"],observed["branch"],observed["ci_event"],timeout)
    if profile(root)["schema"]==2:
        write(root,proof.local(pid,"remote.json"),dict(candidate=observed,ci=checked))
    if checked["status"]=="PENDING":
        return {"status":"CI_PENDING","publication":observed,"ci":checked}
    if checked["status"]!="SUCCESS":
        count=(proof.record_failure(root,pid,observed["head"],"CI")
               if any(row.get("product_gate_failed") for row in checked.get("workflows",[]))
               else len(proof.correction_snapshot(root,pid)["failures"]))
        return {"status":"CI_FAILED","publication":observed,"ci":checked,"technical_failures":count}
    from .remote import ReviewPending
    try:
        result=handoff.post(root,pid,"RESULT",body,observed=observed,checked=checked)
    except ReviewPending:
        return {"status":"REVIEW_PENDING","publication":observed,"ci":checked}
    return dict(result,publication=observed,ci=checked)
