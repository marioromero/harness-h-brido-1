"""READY-only local operations. Issue contents are data, never shell commands."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from .common import Block, need, read, profile, check_origin, head, changed_names, redact, SHA, HEX
from .handoff import gh_json

PREFIX = "[HH-OPS] "
REPLY = "HH-OPS-REPLY "


def task(body):
    need(isinstance(body, str) and len(body) <= 4000, "invalid operation body")
    try:
        q = json.loads(body)
    except ValueError:
        raise Block("operation body must be JSON")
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


def operation_reply(p,q,comments):
    """Return one unambiguous directed reply; conflicting replies require ARCH."""
    found=None
    for comment in comments:
        body=comment.get("body") or ""
        if body.startswith(REPLY):
            need(actor(p,comment,"OC"),"unexpected operation reply author")
            need(body.splitlines()[0] in (REPLY+"RESULT "+q["target_sha"],
                                          REPLY+"BLOCK "+q["target_sha"]),"invalid operation reply")
            need(found is None or found["body"]==body,"conflicting operation replies; reconcile")
            found=found or comment
    return found


def preview_identity(q,receipt,*,fresh=False,now=None):
    """Compare an actual observed local preview; not a deployment or network probe."""
    need(q["kind"]=="PREVIEW" and isinstance(receipt,dict),"local preview receipt required")
    fields=("target_sha","url","listener","inputs","assets","rendered_sha256","http_status")
    need(receipt.get("target_sha")==q["target_sha"] and receipt.get("http_status")==200
         and receipt.get("url") in (f"http://127.0.0.1:{q['port']}{q['path']}",
                                    f"http://localhost:{q['port']}{q['path']}")
         and isinstance(receipt.get("listener"),str) and receipt["listener"].strip()
         and isinstance(receipt.get("rendered_sha256"),str) and HEX.fullmatch(receipt["rendered_sha256"])
         and isinstance(receipt.get("evidence"),str) and receipt["evidence"].strip(),
         "incomplete preview identity or served content evidence")
    for key in ("inputs","assets"):
        items=receipt.get(key)
        need(isinstance(items,dict) and items and all(isinstance(k,str) and k.strip()
             and isinstance(v,str) and HEX.fullmatch(v) for k,v in items.items()),
             "missing preview input/served asset hashes")
    need(redact(json.dumps(receipt))==json.dumps(receipt),"sensitive preview evidence")
    observed=dt.datetime.fromisoformat(receipt["observed_at"].replace("Z","+00:00"))
    need(observed.tzinfo is not None,"preview observation needs timezone")
    now=now or dt.datetime.now(dt.timezone.utc)
    need(observed<=now and (not fresh or now-observed<=dt.timedelta(minutes=10)),
         "preview observation stale; check current content")
    return {key:receipt[key] for key in fields},observed


def reuse_preview(root,issue,request,observation):
    """ARCH-only read helper before dispatch. Existing result + live observation,
    never automatically run an operation, approve a product or close an issue.
    """
    q=task(json.dumps(request))
    need(q["kind"]=="PREVIEW" and type(issue) is int and issue>0,"expected local preview and prior issue")
    p=profile(root)
    state=read(root,".harness/state.json")
    need(p["schema"]==2 and state.get("status")=="READY" and state.get("next_actor")=="ARCH"
         and state.get("active_packet") is None and state.get("issue") is None,"preview reuse requires READY/ARCH")
    status,_,_=inspect(root)
    need(status["status"]=="NO_PENDING_OPERATION","consume or reconcile open operation first")
    repo=p["repository"]
    main=gh_json("api",f"repos/{repo}/git/ref/heads/{p['branch']}")
    target=gh_json("api",f"repos/{repo}/git/ref/heads/{q['target_branch']}")
    need(head(root)==q["base"]==main.get("object",{}).get("sha") and
         q["target_sha"]==target.get("object",{}).get("sha"),"preview request revision moved")
    prior=gh_json("api",f"repos/{repo}/issues/{issue}")
    need(prior.get("number")==issue and prior.get("state")=="closed"
         and not prior.get("pull_request") and prior.get("title","").startswith(PREFIX)
         and actor(p,prior,"ARCH"),"prior operation not closed or not authorized")
    old=task(prior.get("body"))
    need(all(old.get(k)==q[k] for k in ("kind","target_branch","target_sha","port","path")),
         "preview destination or revision changed")
    reply=operation_reply(p,old,paged(f"repos/{repo}/issues/{issue}/comments"))
    need(reply and reply.get("id") and reply["body"].startswith(REPLY+"RESULT "), "prior successful preview missing")
    lines=[line[len("HH-OPS-PREVIEW "):] for line in reply["body"].splitlines()
           if line.startswith("HH-OPS-PREVIEW ")]
    need(len(lines)==1,"prior structured preview evidence unavailable")
    original,when=preview_identity(q,json.loads(lines[0]))
    live,observed=preview_identity(q,observation,fresh=True)
    need(observed>=when and live==original,"preview drift or unverified current content")
    return {"status":"PREVIEW_RECEIPT_REUSED","issue":issue,"comment_id":reply["id"],
            "target_sha":q["target_sha"],"url":live["url"],"observation":observation["evidence"]}


def inspect(root):
    p = profile(root)
    s = read(root, ".harness/state.json")
    if not (p["schema"] == 2 and s.get("status") == "READY" and s.get("next_actor") == "ARCH"
            and s.get("active_packet") is None and s.get("issue") is None):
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
        return {"status": "NO_PENDING_OPERATION"}, None, None
    issue = issues[0]
    need(actor(p, issue, "ARCH"), "unexpected operation author")
    q = task(issue.get("body"))
    n = issue.get("number")
    need(type(n) is int and n > 0, "invalid operation issue")
    existing=operation_reply(p,q,paged(f"repos/{repo}/issues/{n}/comments"))
    if existing:
        return {"status":"OPERATION_REPLIED","issue":n},None,None
    main = gh_json("api", f"repos/{repo}/git/ref/heads/{p['branch']}")
    need(head(root) == q["base"] == main.get("object", {}).get("sha"), "stale operation base")
    target = gh_json("api", f"repos/{repo}/git/ref/heads/{q['target_branch']}")
    need(q["target_sha"] == target.get("object", {}).get("sha"), "operation target moved")
    return {"status": "OPERATION_PENDING", "issue": n, "operation": q}, p, q


def reply(root, issue, kind, summary):
    status, p, q = inspect(root)
    if status["status"] == "OPERATION_REPLIED" and status["issue"] == issue:
        return status
    need(status["status"] == "OPERATION_PENDING" and status["issue"] == issue, "no matching operation")
    need(kind in ("RESULT", "BLOCK"), "invalid result kind")
    need(isinstance(summary, str) and 0 < len(summary) <= 4000 and redact(summary) == summary
         and not any(x.startswith(REPLY) for x in summary.splitlines()), "invalid or sensitive summary")
    body = REPLY + kind + " " + q["target_sha"] + "\n\n" + summary
    result = gh_json("api", "--method", "POST", f"repos/{p['repository']}/issues/{issue}/comments",
                     "-f", "body=" + body)
    need(result.get("id") and result.get("body") == body and actor(p, result, "OC"), "reply readback mismatch")
    return {"status": "OPERATION_POSTED", "issue": issue, "comment_id": result["id"]}


def main(argv=None):
    a = argparse.ArgumentParser()
    sub = a.add_subparsers(dest="action", required=True)
    sub.add_parser("claim")
    reuse=sub.add_parser("reuse-preview")
    reuse.add_argument("issue",type=int)
    reuse.add_argument("--request-file",required=True)
    reuse.add_argument("--observation-file",required=True)
    r = sub.add_parser("reply")
    r.add_argument("issue", type=int)
    r.add_argument("--kind", choices=("RESULT", "BLOCK"), required=True)
    r.add_argument("--body-file", required=True)
    args = a.parse_args(argv)
    root = Path.cwd().resolve()
    try:
        if args.action=="reuse-preview":
            value=reuse_preview(root,args.issue,json.loads(Path(args.request_file).read_text(encoding="utf-8")),
                                json.loads(Path(args.observation_file).read_text(encoding="utf-8")))
        else:
            value=inspect(root)[0] if args.action=="claim" else reply(
                root,args.issue,args.kind,Path(args.body_file).read_text(encoding="utf-8"))
        print(json.dumps(value, ensure_ascii=False))
        return 0
    except (Block, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"status": "OPERATION_BLOCKED", "reason": redact(str(exc))}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
