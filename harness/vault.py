"""Local-only JSON strings, one KEY=value per line. Never source this file."""
import getpass
import stat
import sys
import warnings
from contextlib import contextmanager
from .common import *

KEY = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
PURPOSES = {"USER":"Account identifying the authorized service user",
            "PASSWORD":"Authenticate the approved service account",
            "PASS":"Authenticate the approved service account",
            "TOKEN":"Authorize the service call with the assigned scope",
            "HOST":"Identify the approved endpoint",
            "PORT":"Select the approved service port"}


def guard(root):
    need(not any(sensitive(n) or n.startswith(".harness/.run/") for n in names(git(root,"ls-files","-z"))),
         "credential path tracked; stop, revoke/rotate and arrange authorized remediation")
    for name in ("scr.env","scr.env.lock","scr.env.tmp"):
        need(not (root/name).is_symlink() and (root/name).resolve()==root.resolve()/name,"redirected credentials")
        git(root,"check-ignore","-q","--",name)


def windows_acl(path,empty):
    """Install a protected, single user ACE on empty files. Check existing ACLs."""
    import ctypes as ct
    from ctypes import wintypes as wt
    api=ct.WinDLL("advapi32",use_last_error=True)
    kernel=ct.WinDLL("kernel32",use_last_error=True)
    ptr=ct.c_void_p
    ref=ct.byref
    token=wt.HANDLE()
    size=wt.DWORD()
    user=wt.LPWSTR()
    descriptor=ptr()
    mask=4  # DACL_SECURITY_INFORMATION

    def check(result):
        need(result,"Windows private ACL unavailable")

    # Use the actual process token, including on machines with localized names.
    check(api.OpenProcessToken(wt.HANDLE(-1),8,ref(token)))
    try:
        api.GetTokenInformation(token,1,None,0,ref(size))
        check(size.value)
        buf=ct.create_string_buffer(size.value)
        check(api.GetTokenInformation(token,1,buf,size,ref(size)))
        check(api.ConvertSidToStringSidW(ptr.from_buffer(buf),ref(user)))
        sddl="D:P(A;;FA;;;"+user.value+")"
    finally:
        if user:
            kernel.LocalFree(user)
        kernel.CloseHandle(token)

    def ace(sd):
        acl=ptr()
        entry=ptr()
        present=wt.BOOL()
        default=wt.BOOL()
        control=wt.WORD()
        rev=wt.DWORD()
        check(api.GetSecurityDescriptorControl(sd,ref(control),ref(rev)))
        check(control.value & 0x1000)
        check(api.GetSecurityDescriptorDacl(sd,ref(present),ref(acl),ref(default)))
        check(present.value and acl.value and ct.c_ushort.from_address(acl.value+4).value==1)
        check(api.GetAce(acl,0,ref(entry)))
        return ct.string_at(entry,ct.c_ushort.from_address(entry.value+2).value)

    check(api.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl,1,ref(descriptor),None))
    try:
        if empty:
            check(api.SetFileSecurityW(str(path),wt.DWORD(mask|0x80000000),descriptor))
        count=wt.DWORD()
        api.GetFileSecurityW(str(path),mask,None,0,ref(count))
        check(count.value)
        actual=ct.create_string_buffer(count.value)
        check(api.GetFileSecurityW(str(path),mask,actual,count,ref(count)))
        check(ace(actual)==ace(descriptor))
    finally:
        kernel.LocalFree(descriptor)


def private(path):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"unsafe credential file")
    if os.name=="nt":
        windows_acl(path,st.st_size==0)
    else:
        need(st.st_uid==os.getuid() and not st.st_mode & 0o077,"owner-only permissions required")


def prepare(root):
    guard(root)
    path=root/"scr.env"
    if not path.exists():
        path.touch(mode=0o600,exist_ok=False)
    private(path)
    return path


@contextmanager
def locked(root):
    path=prepare(root)
    lock=root/"scr.env.lock"
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        yield path
    finally:
        lock.unlink()


def valid(value):
    need(isinstance(value,str) and 0<len(value)<=16384 and value.isprintable(),
         "invalid secret format")


def load(path):
    private(path)
    data={}
    try:
        for line in path.read_text(encoding="utf8").splitlines():
            key,_,raw=line.partition("=")
            need(KEY.fullmatch(key) and key not in data,"invalid credential key")
            value=json.loads(raw)
            valid(value)
            data[key]=value
        return data
    except (ValueError,RecursionError):
        # Parsing errors can carry the raw document or bytes.
        pass
    raise Block("repair the private credential file locally")


def save(path,data):
    tmp=path.with_name("scr.env.tmp")
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"w",encoding="utf8",newline="\n") as stream:
            private(tmp)
            for key,value in data.items():
                valid(value)
                stream.write(key+"="+json.dumps(value)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def _service(root,service):
    need(isinstance(service,str) and
         re.fullmatch(r"[A-Z][A-Z0-9]{0,19}\.(LOCAL|TEST|STAGING|PRODUCTION)",service),
         "invalid service or environment")
    config=read(root,".harness/delivery.json").get("services",{}).get(service)
    need(isinstance(config,dict),"review the approved service in delivery.json")
    if service.endswith(".PRODUCTION"):
        need(config.get("authorization"),"specific production authorization required")
    keys=config.get("fields")
    need(isinstance(keys,list) and keys and all(isinstance(k,str) and KEY.fullmatch(k) for k in keys)
         and len(keys)==len(set(keys)),"invalid credential fields")
    result={k:service.replace(".","_")+"_"+k for k in keys}
    need(all(KEY.fullmatch(v) for v in result.values()),"invalid credential field length")
    return result,config


def fields(root,service):
    return _service(root,service)[0]


def selected(root,service):
    """Trusted host adapter only. Never print, export globally or expose as a CLI."""
    keys=fields(root,service)
    with locked(root) as path:
        values=load(path)
        return {k:values[v] for k,v in keys.items()}


def private_host():
    need(not any(os.environ.get(k,"").lower() not in ("","0","false")
                 for k in ("CI","GITHUB_ACTIONS")),"use isolated CI service configuration")


def verified(root,service,probe,*,assist=False):
    """Private adapter only. Bind the callback to the approved target and grants.

    It must be read-only, bounded and silent. Never discover or run a probe
    from project data. Return the checked values only to the calling adapter.
    """
    private_host()
    need(isinstance(service,str) and not service.endswith(".PRODUCTION"),
         "choose an approved non-production service")
    try:
        values=selected(root,service)
    except KeyError:
        if not assist:
            raise Block("owner: run credentials "+service+" --ensure privately") from None
        wizard(root,service,ensure=True)
        values=selected(root,service)
    try:
        status=probe(values.copy())
    except KeyboardInterrupt:
        status="CANCELLED"
    except Exception:
        # A provider exception may include credentials, a URL or a response body.
        status=None
    if type(status) is str:
        if status=="OK":
            return values
        if status=="CANCELLED":
            raise Block("cancelled: resume the private verification when ready")
        if status in ("INVALID","EXPIRED"):
            raise Block(status+": owner: rotate only the rejected field in the private terminal")
        if status=="INSUFFICIENT":
            raise Block("INSUFFICIENT: ask the service administrator for the approved minimum grant on "+service)
    raise Block("NOT_VERIFIED: retry the private read-only check when the service is available")


def wizard(root,service,edit=False,*,ensure=False,rotate=None):
    """Private input only. Keep --edit semantics and the original file format."""
    try:
        need(sum((edit,ensure,rotate is not None))<=1,"choose one credential mode")
        keys,config=_service(root,service)
        need(not ensure or not service.endswith(".PRODUCTION"),
             "use the separately authorized production procedure")
        need(rotate is None or rotate in keys,"choose an approved field name")
        purposes=config.get("purposes",{})
        need(isinstance(purposes,dict) and purposes.keys()<=keys.keys() and
             all(isinstance(v,str) and v.strip() and v.isprintable() and len(v)<=200
                 and redact(v)==v for v in purposes.values()),"review public field purposes")
        with locked(root) as path, warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            data=load(path)
            need(rotate is None or keys[rotate] in data,"field missing: fill missing fields first")
            for label,key in keys.items():
                if rotate is not None and label!=rotate:
                    continue
                print(label,"PRESENT" if key in data else "MISSING")
                if not (edit or rotate or (ensure and key not in data)):
                    continue
                need(sys.stdin.isatty() and sys.stderr.isatty(),"use a private terminal")
                purpose=purposes.get(label) or PURPOSES.get(label,"Required by the approved service adapter")
                print(service,"-",purpose,file=sys.stderr)
                hint="Enter keeps current" if edit else "Enter cancels"
                value=getpass.getpass(label+" ("+hint+"): ")
                if not value and edit:
                    continue
                if not value:
                    raise KeyboardInterrupt
                valid(value)
                need(value==getpass.getpass("Confirm: "),"confirmation mismatch: retry privately")
                data[key]=value
                save(path,data)
            missing=[label for label,key in keys.items() if key not in data]
            return {"status":"MISSING" if missing else "CONFIGURED","missing":missing,
                    "connection":"NOT_CHECKED","next_step":"FILL_MISSING" if missing else "VERIFY_TARGET_AND_GRANTS"}
    except (KeyboardInterrupt,EOFError):
        raise Block("cancelled: confirmed fields retained, resume privately") from None
    except Block:
        raise
    except Exception:
        pass
    raise Block("credential operation stopped: inspect private configuration and lock locally")
