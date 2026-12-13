"""Opt-in prepared local benchmark. No model, CI, network, or publication."""
import statistics
import time
import test_adaptive as fixture


def main():
    case=fixture.Adaptive()
    case.setUp()
    try:
        case.ready(level=0)
        path=case.root/"app/label.txt"
        edit=[]
        check=[]
        for i in range(31):
            path.write_bytes(b"Helo wrld\n")
            a=time.perf_counter_ns()
            path.write_bytes(path.read_bytes().replace(b"Helo",b"Hello").replace(b"wrld",b"world"))
            b=time.perf_counter_ns()
            result=fixture.remote.literal_check(case.root,fixture.PID)
            c=time.perf_counter_ns()
            if result["objectives"]!=2:
                raise RuntimeError("unexpected diff")
            if i:
                edit.append((b-a)/1e6)
                check.append((c-b)/1e6)
        for name,samples in (("script edit",edit),("literal check",check)):
            print(name, "ms median / min / max",statistics.median(samples),min(samples),max(samples))
    finally:
        case.doCleanups()


if __name__=="__main__":
    main()
