"""Explicit local checkpoints only. No background collection or transcripts."""
import time
from .common import *

EVENTS=("cold","warm","first-edit","checked","coordination","local-tests","review",
        "ci","integrated","accepted","wait","failure","off")


def mark(root,event):
    need(event in EVENTS,"unknown milestone")
    path=".harness/.run/audit.json"
    now=time.monotonic_ns()
    if event in EVENTS[:2]:
        data={"session":event,"start":now,"events":[],"active":True}
    else:
        data=read(root,path)
        need(data["active"] and now>=data["start"],"start a fresh local observation")
        data["events"].append({"event":event,"elapsed_ms":(now-data["start"])//1000000})
        data["active"]=event!="off"
    write(root,path,data)
    return data
