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


def private(path):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"unsafe credential file")
    if os.name=="nt":
        # Only accept explicit private ACLs. No inheritance from a shared directory.
        from .gates import adapter_env
        script="""$ErrorActionPreference='Stop'
$p=Join-Path (Get-Location) 'NAME'
$me=[Security.Principal.WindowsIdentity]::GetCurrent().User
$a=Get-Acl -LiteralPath $p
if((Get-Item -LiteralPath $p).Length -eq 0){
 $a.SetAccessRuleProtection($true,$false)
 $a.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($me,'FullControl','Allow'))
 Set-Acl -LiteralPath $p -AclObject $a
}
$a=Get-Acl -LiteralPath $p
if(!$a.AreAccessRulesProtected -or ($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | Where-Object {$_.IdentityReference -ne $me})){exit 1}"""
        exe=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        result=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-Command",script.replace("NAME",path.name)],
                              env=adapter_env({}),cwd=path.parent,capture_output=True,timeout=20)
        need(result.returncode==0,"private Windows ACL required")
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
