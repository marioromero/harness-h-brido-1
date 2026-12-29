"""Approved adapter registry, typed file checks and bounded execution."""
from __future__ import annotations

import errno
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from .common import *


# Environment isolation is a test correctness control, not a sandbox.
# Preserve platform/tool resolution only; project-specific toolchain variables
# are declared as names, never inherited production application configuration.
BASE_ENV = frozenset({"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","TMPDIR",
    "HOME","USERPROFILE","HOMEDRIVE","HOMEPATH","APPDATA","LOCALAPPDATA","PROGRAMDATA",
    "PROGRAMFILES","PROGRAMFILES(X86)","LANG","LANGUAGE","LC_ALL","LC_CTYPE","TERM",
    "NUMBER_OF_PROCESSORS","OS","PROCESSOR_ARCHITECTURE"})


def adapter_env(g, environ=None):
    environ=os.environ if environ is None else environ
    keys=BASE_ENV | set(g.get("inherit_env",[]))
    env={k:v for k,v in environ.items() if k.upper() in keys}
    env.setdefault("CI","true")
    env.update(g.get("env",{}))
    return env


def valid_argv(argv):
    need(isinstance(argv,list) and argv and all(isinstance(s,str) and s and "\0" not in s and "\n" not in s for s in argv),"invalid adapter argv")
    # Commands are reviewed project configuration, never authored by a packet.
    # Architect-owned argv may reference a synthetic .env.test file; no real credentials.


def registry(root,p):
    value = read(root,".harness/gates.json")
    need(value.get("schema")==1 and value.get("status")=="APPROVED","gate registry not approved")
    passthrough=p.get("toolchain_env",[])
    need(isinstance(passthrough,list) and all(isinstance(k,str) and re.fullmatch(r"[A-Z_][A-Z0-9_]*",k) for k in passthrough),"invalid toolchain environment names")
    rows = value.get("gates")
    need(isinstance(rows,list) and rows,"empty gate registry")
    gates = {}
    signatures = set()
    for g in rows:
        gid = g.get("id","")
        need(ID.fullmatch(gid) and gid not in gates and not gid.startswith("HH-"),"invalid/duplicate registry gate ID")
        valid_argv(g.get("argv"))
        if p.get("schema")==2:
            need(g["purpose"] and g["environment"] and isinstance(g["dependencies"],list)
                 and type(g["local"]) is bool and not sensitive(g["argv"][0]),"missing adapter metadata")
            need(Path(g["argv"][0]).stem.lower() not in ("true","echo","printf"),"placeholder gate")
            if g["full_suite"]:
                need(not any(x.split("=")[0] in ("--filter","-k","--grep","--testNamePattern") for x in g["argv"]),
                     "filtered test cannot be full suite")
        stages = g.get("stages")
        covers = g.get("covers")
        need(isinstance(stages,list) and stages and set(stages)<=set(PHASES),"invalid gate stages")
        need(isinstance(covers,list) and covers and all(isinstance(x,str) and x for x in covers),"invalid gate coverage")
        need(type(g.get("mandatory")) is bool and type(g.get("ci")) is bool and type(g.get("full_suite")) is bool,
             "gate flags missing")
        need(not g["mandatory"] or g["ci"],"mandatory gate missing from CI")
        need(type(g.get("timeout_s")) is int and 1<=g["timeout_s"]<=14400,"invalid gate timeout")
        cwd = g.get("cwd",".")
        if cwd!=".":
            relative_path(cwd)
        env = g.get("env",{})
        need(isinstance(env,dict) and all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",k) and isinstance(v,str)
             for k,v in env.items()),"invalid synthetic environment")
        # Names such as JWT_SECRET are legitimate for synthetic test values.
        # Approved gate config must contain only non-production fixtures.
        signature = (tuple(g["argv"]),cwd,tuple(sorted(env.items())))
        need(signature not in signatures,"duplicate command: combine its covered checks")
        signatures.add(signature)
        if g.get("reuse"):
            reuse = g["reuse"]
            need("build" in covers and "test" not in covers and g["mandatory"],"incremental reuse restricted to mandatory build")
            need(reuse.get("reviewed_basis") and reuse.get("exclude_paths") and reuse.get("artifacts"),"incremental scope evidence missing")
            for item in reuse["exclude_paths"]:
                relative_path(item,prefix=True)
                need(any(path_matches(item,x) for x in p.get("test_only_paths",[])),"unproven incremental exclusion")
            for item in reuse["artifacts"]:
                relative_path(item)
        gates[gid] = dict(g,kind="command",inherit_env=passthrough)
    return gates


def applicable(gates,p,phase,selected=(),*,ci=False):
    need(phase in PHASES,"invalid execution phase")
    allowed = set(PHASES[:PHASES.index(phase)+1])
    need(isinstance(selected,(list,tuple)) and set(selected)<=gates.keys(),"unknown selected gate")
    plan = []
    for gid,g in gates.items():
        applies = bool(set(g["stages"]) & allowed)
        if gid in selected:
            need(not ci or g["ci"],"selected gate unavailable remotely")
            need(applies,"selected gate not applicable in phase: "+gid)
        if applies and (g["mandatory"] or gid in selected or ci and g["ci"]):
            plan.append(dict(g,mandatory=g["mandatory"] or gid in selected))
    required = {"test"}
    if p["ui"]!="none":
        required.add("build")
    for stage in allowed:
        required.update(p.get("required_categories",{}).get(stage,[]))
    coverage = {x for g in plan if g["mandatory"] for x in g["covers"]}
    if "backend" in required:
        need(any(g["mandatory"] and g["ci"] and g["full_suite"] and
                 {"test","backend"}<=set(g["covers"]) for g in plan),
             "backend coverage requires a mandatory server test suite in CI")
    need(required<=coverage,"required coverage missing: "+", ".join(sorted(required-coverage)))
    need(any(g["mandatory"] and "test" in g["covers"] and g["full_suite"] for g in plan),
         "complete applicable test suite required")
    # An adapter can have several different suites, but do not run a mandatory
    # focused test as the final suite. Targeted tests belong to implementation.
    need(not any(g["mandatory"] and "test" in g["covers"] and not g["full_suite"] for g in plan),
         "targeted final test gate is not a complete suite")
    return plan


def typed_check(value):
    need(isinstance(value,dict),"invalid typed check")
    allowed = {"id","path","operation","literals","mandatory"}
    need(set(value)<=allowed and ID.fullmatch(value.get("id","")) and not value["id"].startswith("HH-"),
         "invalid typed check fields")
    path = relative_path(value.get("path"))
    need(not sensitive(path),"actual environment credential file is not a source criterion")
    op = value.get("operation")
    need(op in ("exists","absent","contains","not_contains") and value.get("mandatory") is True,
         "invalid file check operation or optional acceptance")
    if op in ("contains","not_contains"):
        l = value.get("literals")
        need(isinstance(l,list) and 1<=len(l)<=32 and all(isinstance(s,str) and 0<len(s)<=1024 for s in l),
             "invalid literal criteria")
    else:
        need("literals" not in value,"unexpected literal criteria")
    return dict(value,kind="file_check",timeout_s=30)


def plan_for_packet(root,p,q,gates):
    extra = [typed_check(x) for x in q.get("file_checks",[])]
    extra += [{"id":"HH-DESIGN-"+str(i+1),"path":relative_path(path),"operation":"exists","mandatory":True,"kind":"file_check","timeout_s":30} for i,path in enumerate(q.get("design_changes",[]))]
    common = [{"id":"HH-SCOPE","kind":"scope","mandatory":True,"timeout_s":30},
              {"id":"HH-DIFF","kind":"diff","mandatory":True,"timeout_s":30}]
    app = applicable(gates,p,q.get("regression_phase",q["stage"]),q.get("gate_ids",[]))
    plan = common+extra+app
    ids = [g["id"] for g in plan]
    need(len(set(ids))==len(ids),"duplicate resolved gate ID")
    return plan


def file_check(root,g):
    path = safe_file(root,g["path"])
    op = g["operation"]
    if op=="absent":
        return not path.exists()
    if not path.is_file() or g["path"] not in source_names(root):
        return False
    if op=="exists":
        return True
    if path.stat().st_size>2*1024*1024:
        return False
    with path.open("rb") as stream:
        data = stream.read(2*1024*1024+1)
    if len(data)>2*1024*1024:
        return False
    if b"\x00" in data:
        return False
    text = data.decode("utf-8-sig").replace("\r\n","\n")
    matches = [x.replace("\r\n","\n") in text for x in g["literals"]]
    return all(matches) if op=="contains" else not any(matches)


def windows_job(proc):
    """Keep a handle to this gate's descendants even where taskkill cannot enumerate them."""
    import ctypes as ct
    from ctypes import wintypes as wt
    kernel=ct.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.restype=wt.HANDLE
    handle=getattr(proc,"_handle",None)
    if handle is None:
        return None
    job=kernel.CreateJobObjectW(None,None)
    if job:
        job=wt.HANDLE(job)
        if kernel.AssignProcessToJobObject(job,wt.HANDLE(handle)):
            return kernel,job
        kernel.CloseHandle(job)  # Parent policy may disallow nested jobs.
    return None


def terminate_tree(proc,job=None):
    if os.name=="nt":
        if not job or not job[0].TerminateJobObject(job[1],124):
            subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],
                           stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           timeout=20,check=False)
    else:
        try:
            os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=20)


def run_command(root,g):
    """Real argv execution. Raw output stays in disposable files; no log dumps."""
    start = time.monotonic()
    cwd = root if g.get("cwd",".")=="." else safe_file(root,g["cwd"])
    need(cwd.is_dir(),"adapter working directory missing")
    argv = list(g["argv"])
    resolved = shutil.which(argv[0])
    if resolved:
        argv[0] = resolved
    if argv[0].lower().endswith((".bat",".cmd")):
        need(not any(re.search(r'[&|<>^%!"\r\n]',part) for part in argv),"unsafe launcher argument")
    env = adapter_env(g)
    # Approved adapters must use isolated synthetic environment; credentials
    # never originate from harness config. No shell strings from packets.
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                                  start_new_session=os.name!="nt",
                                  creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
            timed_out=False
            job=windows_job(proc) if os.name=="nt" else None
            try:
                code=proc.wait(timeout=g["timeout_s"])
            except subprocess.TimeoutExpired:
                timed_out=True
                terminate_tree(proc,job)
                code=124
            except KeyboardInterrupt:
                terminate_tree(proc,job)
                raise
            finally:
                if job:
                    job[0].CloseHandle(job[1])
            tail=""
            if code:
                parts=[]
                for stream in (out,err):
                    stream.seek(0,os.SEEK_END)
                    stream.seek(max(0,stream.tell()-3000))
                    parts.append(stream.read(3000).decode("utf-8","replace"))
                tail=redact("\n".join(parts))
                if timed_out:
                    tail="command timed out\n"+tail
            return code,time.monotonic()-start,tail
    except OSError as exc:
        if exc.errno==errno.EAGAIN:
            raise ResourceLimit("RESOURCE_LIMIT: process unavailable; reconcile before retrying") from exc
        return 127,time.monotonic()-start,"approved executable unavailable"


def execute(root,g,*,packet=None):
    from .project import scope
    start=time.monotonic()
    try:
        if g["kind"]=="command":
            code,elapsed,tail=run_command(root,g)
        elif g["kind"]=="file_check":
            code=0 if file_check(root,g) else 1
            elapsed=time.monotonic()-start
            tail="" if code==0 else "declared source criterion not satisfied"
        elif g["kind"]=="scope":
            scope(root,packet["id"],packet)
            code,elapsed,tail=0,time.monotonic()-start,""
        elif g["kind"]=="diff":
            git(root,"diff","--check","HEAD","--")
            code,elapsed,tail=0,time.monotonic()-start,""
        else:
            raise Block("unknown gate type")
    except ResourceLimit as exc:
        # Same unavailable-execution category as a missing launcher, never PASS.
        # An arbitrary application printing 'EAGAIN' is not sufficient evidence.
        code,elapsed,tail=127,time.monotonic()-start,str(exc)[:500]
    except (Block,OSError,ValueError,subprocess.SubprocessError) as exc:
        code,elapsed,tail=1,time.monotonic()-start,str(exc)[:500]
    row={"id":g["id"],"mandatory":g["mandatory"],"status":"PASS" if code==0 else "FAIL",
         "exit":code,"seconds":round(elapsed,3),"definition":g}
    return row,tail
