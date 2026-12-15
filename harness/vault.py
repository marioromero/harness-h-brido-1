"""Local-only JSON strings, one KEY=value per line. Never source this file."""
import getpass
import stat
import sys
import warnings
from contextlib import contextmanager
from .common import *

KEY = re.compile(r"[A-Z][A-Z0-9_]{0,63}")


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
    for line in path.read_text(encoding="utf8").splitlines():
        key,_,raw=line.partition("=")
        need(KEY.fullmatch(key) and key not in data,"invalid credential key")
        value=json.loads(raw)
        valid(value)
        data[key]=value
    return data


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


def fields(root,service):
    name,env=service.split(".")
    need(re.fullmatch("[A-Z][A-Z0-9]{0,19}",name) and env in ("LOCAL","TEST","STAGING","PRODUCTION"),
         "invalid service or environment")
    config=read(root,".harness/delivery.json")["services"][service]
    if env=="PRODUCTION":
        need(config.get("authorization"),"specific authorization required")
    keys=config["fields"]
    need(isinstance(keys,list) and keys and len(keys)==len(set(keys)),"invalid fields")
    result={k:name+"_"+env+"_"+k for k in keys}
    need(all(KEY.fullmatch(k) and KEY.fullmatch(v) for k,v in result.items()),"invalid credential field")
    return result


def selected(root,service):
    """Trusted host adapter only. Never print, export globally or expose as a CLI."""
    keys=fields(root,service)
    with locked(root) as path:
        values=load(path)
        return {k:values[v] for k,v in keys.items()}


def wizard(root,service,edit=False):
    try:
        keys=fields(root,service)
        with locked(root) as path, warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            data=load(path)
            for label,key in keys.items():
                print(label,"PRESENT" if key in data else "MISSING")
                if not edit:
                    continue
                need(sys.stdin.isatty() and sys.stderr.isatty(),"use private terminal")
                value=getpass.getpass(label+" (Enter keeps current): ")
                if value:
                    valid(value)
                    need(value==getpass.getpass("Confirm: "),"confirmation mismatch")
                    data[key]=value
                    save(path,data)
            return {"connection":"NOT_CHECKED"}
    except (Exception,KeyboardInterrupt):
        raise Block("credential operation stopped; check private console, fields, permissions and lock") from None
