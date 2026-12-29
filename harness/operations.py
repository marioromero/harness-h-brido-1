"""READY-only local operations. Issue contents are data, never shell commands."""
import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from .common import Block, need, read, profile, check_origin, head, changed_names, redact, SHA, HEX
from .handoff import gh_json

PREFIX = "[HH-OPS] "
REPLY = "HH-OPS-REPLY "
PREVIEW = "HH-OPS-PREVIEW "


def operation_json(text):
    # Never silently replace an earlier destination, status or asset digest.
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs), "duplicate operation JSON key")
        return result

    try:
        return json.loads(text, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Block("invalid operation JSON")


def task(body):
    need(isinstance(body, str) and len(body) <= 4000, "invalid operation body")
    q = operation_json(body)
    need(isinstance(q, dict), "operation must be an object")
    kind = q.get("kind")
    need(isinstance(kind, str) and kind in ("PREVIEW", "DIAGNOSTIC", "TESTS"), "unsupported operation")
    extra = {"PREVIEW": {"port", "path"}, "DIAGNOSTIC": set(), "TESTS": {"gate_ids"}}[kind]
    need(set(q) == {"schema", "base", "target_branch", "target_sha", "kind"} | extra
         and type(q["schema"]) is int and q["schema"] == 1, "invalid operation fields")
    for key in ("base", "target_sha"):
        need(isinstance(q[key], str) and SHA.fullmatch(q[key]), "invalid exact revision")
    b = q["target_branch"]
    need(isinstance(b, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", b)
         and ".." not in b and all(x and not x.startswith(".") and not x.endswith(".lock")
                                  for x in b.split("/")), "invalid target branch")
    if kind == "PREVIEW":
        need(type(q["port"]) is int and 1024 <= q["port"] <= 65535, "invalid loopback port")
        path = q["path"]
        need(isinstance(path, str) and len(path) <= 120 and re.fullmatch(r"/[A-Za-z0-9/_-]*", path)
             and "//" not in path, "invalid preview path")
    if kind == "TESTS":
        ids = q["gate_ids"]
        need(isinstance(ids, list) and 0 < len(ids) <= 12 and
             all(isinstance(x, str) and re.fullmatch(r"[A-Z][A-Z0-9-]{0,63}", x) for x in ids)
             and len(set(ids)) == len(ids), "invalid gate IDs")
    return q


def actor(p, item, role):
    login = (item.get("user") or {}).get("login")
    return isinstance(login, str) and login.lower() in {x.lower() for x in p["actors"][role]}


def paged(endpoint):
    sep = "&" if "?" in endpoint else "?"
    result = []
    for page in range(1, 21):
        batch = gh_json("api", f"{endpoint}{sep}per_page=100&page={page}")
        need(isinstance(batch, list), "invalid operations response")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise Block("operations list too large; reconcile")


def operation_reply(p, q, comments):
    """Return one unambiguous directed reply. Exact retries are harmless."""
    found = None
    for comment in comments:
        body = comment.get("body") or ""
        if body.startswith(REPLY):
            need(actor(p, comment, "OC"), "unexpected operation reply author")
            need(type(comment.get("id")) is int and comment["id"] > 0,
                 "operation reply missing a verifiable comment ID")
            lines = body.splitlines()
            need(lines[0] in (REPLY + "RESULT " + q["target_sha"], REPLY + "BLOCK " + q["target_sha"])
                 and any(line.strip() for line in lines[1:])
                 and not any(line.startswith(REPLY) for line in lines[1:]), "invalid operation reply")
            need(found is None or found["body"] == body, "conflicting operation replies; reconcile")
            found = found or comment
    return found


def preview_receipt(body):
    lines = [line[len(PREVIEW):] for line in body.splitlines() if line.startswith(PREVIEW)]
    need(len(lines) == 1, "expected one structured preview receipt")
    return operation_json(lines[0])


def timestamp(value):
    try:
        observed = dt.datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise Block("invalid preview timestamp")
    need(observed.tzinfo is not None, "preview timestamp needs timezone")
    return observed


def preview_identity(q, receipt, *, fresh=False, now=None):
    """Check the reported identity. The authorized observer supplies the actual probe."""
    fields = ("target_sha", "url", "listener", "inputs", "assets", "rendered_sha256", "http_status")
    need(q["kind"] == "PREVIEW" and isinstance(receipt, dict)
         and set(receipt) == {*fields, "observed_at", "evidence"}, "invalid local preview receipt")
    need(receipt["target_sha"] == q["target_sha"]
         and type(receipt["http_status"]) is int and receipt["http_status"] == 200
         and receipt["url"] in (f"http://127.0.0.1:{q['port']}{q['path']}",
                                f"http://localhost:{q['port']}{q['path']}")
         and isinstance(receipt["listener"], str) and receipt["listener"].strip()
         and isinstance(receipt["rendered_sha256"], str) and HEX.fullmatch(receipt["rendered_sha256"])
         and isinstance(receipt["evidence"], str) and receipt["evidence"].strip(),
         "incomplete preview identity or served content evidence")
    for key in ("inputs", "assets"):
        items = receipt[key]
        need(isinstance(items, dict) and items and all(isinstance(k, str) and k.strip()
             and isinstance(v, str) and HEX.fullmatch(v) for k, v in items.items()),
             "missing preview input/served asset hashes")
    data = json.dumps(receipt)
    need(redact(data) == data, "sensitive preview evidence")
    observed = timestamp(receipt["observed_at"])
    now = now or dt.datetime.now(dt.timezone.utc)
    need(observed <= now and (not fresh or now - observed <= dt.timedelta(minutes=10)),
         "preview observation stale or in future; check current content")
    return {key: receipt[key] for key in fields}, observed


def check_revisions(root, p, q):
    refs = f"repos/{p['repository']}/git/ref/heads/"
    main = gh_json("api", refs + p["branch"])
    need(head(root) == q["base"] == main.get("object", {}).get("sha"), "stale operation base")
    target = main if q["target_branch"] == p["branch"] else gh_json("api", refs + q["target_branch"])
    need(q["target_sha"] == target.get("object", {}).get("sha"), "operation target moved")


def reuse_preview(root, issue, request, observation):
    """Read-only ARCH check before dispatch, never a deployment or acceptance."""
    q = task(json.dumps(request))
    need(q["kind"] == "PREVIEW" and type(issue) is int and issue > 0, "expected local preview and prior issue")
    live, observed = preview_identity(q, observation, fresh=True)
    p = profile(root)
    status, _, _ = inspect(root, reuse_profile=p)
    need(status["status"] == "NO_PENDING_OPERATION", "consume or reconcile open operation first")
    check_revisions(root, p, q)
    repo = p["repository"]
    prior = gh_json("api", f"repos/{repo}/issues/{issue}")
    need(prior.get("number") == issue and prior.get("state") == "closed"
         and prior.get("state_reason") in (None, "completed")
         and not prior.get("pull_request") and prior.get("title", "").startswith(PREFIX)
         and actor(p, prior, "ARCH"), "prior operation not completed or not authorized")
    need(task(prior.get("body")) == q, "preview destination, base or revision changed")
    reply = operation_reply(p, q, paged(f"repos/{repo}/issues/{issue}/comments"))
    need(reply and type(reply.get("id")) is int and reply["id"] > 0
         and reply["body"].startswith(REPLY + "RESULT "), "prior successful preview missing")
    receipt = preview_receipt(reply["body"])
    original, when = preview_identity(q, receipt)
    # GitHub reports creation/closure times with second precision.
    if "created_at" in prior:
        need(when >= timestamp(prior["created_at"]), "preview predates its operation")
    sent = timestamp(reply["created_at"]) if "created_at" in reply else None
    if sent is not None:
        need(when.replace(microsecond=0) <= sent and sent < observed
             and timestamp(reply.get("updated_at", reply["created_at"])) == sent,
             "preview reply edited or inconsistent with observation times")
    if "closed_at" in prior:
        closed = timestamp(prior["closed_at"])
        need(observed > closed and (sent is None or sent <= closed),
             "current inspection must follow closure of the completed operation")
    need(observed > when and observation["evidence"].strip() != receipt["evidence"].strip(),
         "independent current preview observation required")
    need(live == original, "preview drift or unverified current content")
    return {"status": "PREVIEW_RECEIPT_REUSED", "issue": issue, "comment_id": reply["id"],
            "target_sha": q["target_sha"], "url": live["url"], "observation": observation["evidence"]}


def reply_body(q, kind, summary):
    return REPLY + kind + " " + q["target_sha"] + "\n\n" + summary


def receipt(status, issue, kind, comment_id):
    return dict(status=status, issue=issue, kind=kind, comment_id=comment_id, next_actor="ARCH",
                next_step="VERIFY_OPERATION_AND_RESUME" if kind=="RESULT" else "RECONCILE_OPERATION_BLOCK")


def inspect(root, *, retry=None, reuse_profile=None):
    p = profile(root) if reuse_profile is None else reuse_profile
    s = read(root, ".harness/state.json")
    if not (p["schema"] == 2 and s.get("status") == "READY" and s.get("next_actor") == "ARCH"
            and s.get("active_packet") is None and s.get("issue") is None):
        need(reuse_profile is None, "preview reuse requires READY/ARCH")
        return {"status": "NO_PENDING_OPERATION"}, None, None
    from .common import development_root
    development_root(root)
    check_origin(root, p)
    need(not changed_names(root), "use clean canonical checkout; preserve local work")
    repo = p["repository"]
    issues = [x for x in paged(f"repos/{repo}/issues?state=open")
              if not x.get("pull_request") and x.get("title", "").startswith(PREFIX)]
    need(len(issues) <= 1, "multiple operations; ARCH must reconcile")
    if not issues:
        return dict(status="NO_PENDING_OPERATION", next_actor="ARCH", next_step="RESUME_REVIEW_OR_NEXT_GROUP"), None, None
    issue = issues[0]
    need(actor(p, issue, "ARCH"), "unexpected operation author")
    q = task(issue.get("body"))
    n = issue.get("number")
    need(type(n) is int and n > 0, "invalid operation issue")
    existing = operation_reply(p, q, paged(f"repos/{repo}/issues/{n}/comments"))
    if existing:
        if retry:
            need(existing["body"] == reply_body(q, *retry), "different reply already posted; reconcile")
        return receipt("OPERATION_REPLIED", n, existing["body"].split()[1], existing.get("id")), None, None
    check_revisions(root, p, q)
    return dict(status="OPERATION_PENDING", issue=n, operation=q, next_actor="OC",
                next_step="CHECK_EXISTING_EFFECTS_THEN_COMPLETE_OPERATION"), p, q


def reply(root, issue, kind, summary):
    need(kind in ("RESULT", "BLOCK"), "invalid result kind")
    need(isinstance(summary, str) and 0 < len(summary) <= 4000 and redact(summary) == summary
         and not any(x.startswith(REPLY) for x in summary.splitlines()), "invalid or sensitive summary")
    status, p, q = inspect(root, retry=(kind, summary))
    if status["status"] == "OPERATION_REPLIED" and status["issue"] == issue:
        return status
    need(status["status"] == "OPERATION_PENDING" and status["issue"] == issue, "no matching operation")
    if any(line.startswith(PREVIEW) for line in summary.splitlines()):
        need(kind == "RESULT" and q["kind"] == "PREVIEW", "preview receipt outside PREVIEW RESULT")
        preview_identity(q, preview_receipt(summary), fresh=True)
    body = reply_body(q, kind, summary)
    endpoint = f"repos/{p['repository']}/issues/{issue}/comments"
    try:
        result = gh_json("api", "--method", "POST", endpoint, "-f", "body=" + body)
        need(isinstance(result, dict) and result.get("body") == body
             and operation_reply(p, q, [result]), "reply readback mismatch")
    except (Block, OSError, ValueError, subprocess.SubprocessError):
        # A successful write can lose its response. Read once, never repeat the POST.
        existing = operation_reply(p, q, paged(endpoint))
        if not existing or not existing.get("id") or existing["body"] != body:
            raise Block("operation reply unconfirmed; check live comments before retry") from None
        return receipt("OPERATION_REPLIED", issue, kind, existing["id"])
    return receipt("OPERATION_POSTED", issue, kind, result["id"])


def main(argv=None):
    a = argparse.ArgumentParser()
    sub = a.add_subparsers(dest="action", required=True)
    sub.add_parser("claim")
    reuse = sub.add_parser("reuse-preview")
    reuse.add_argument("issue", type=int)
    reuse.add_argument("--request-file", required=True)
    reuse.add_argument("--observation-file", required=True)
    r = sub.add_parser("reply")
    r.add_argument("issue", type=int)
    r.add_argument("--kind", choices=("RESULT", "BLOCK"), required=True)
    r.add_argument("--body-file", required=True)
    args = a.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if args.action == "reuse-preview":
            value = reuse_preview(root, args.issue, operation_json(Path(args.request_file).read_text(encoding="utf-8")),
                                  operation_json(Path(args.observation_file).read_text(encoding="utf-8")))
        else:
            value = inspect(root)[0] if args.action == "claim" else reply(
                root, args.issue, args.kind, Path(args.body_file).read_text(encoding="utf-8"))
        print(json.dumps(value, ensure_ascii=False))
        return 0
    except (Block, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "OPERATION_BLOCKED", "reason": redact(str(exc))}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
