"""Optional offline comparison. Run against both checkouts with their own test fixtures."""
import json
from pathlib import Path
import statistics
import subprocess
import time
from unittest.mock import patch

import test_adaptive as fixture
from harness import __version__, common, context, design, handoff, publication


def measure(kind):
    case = fixture.Adaptive()
    case.setUp()
    try:
        pid, root = fixture.PID, case.root
        p, q = case.ready(web=True, level={"text": 0, "reuse": 1, "new": 2}[kind])
        template = common.read(root, "templates/project/project.json")
        if "frontend_mode" in template:
            case.put("project", dict(p, frontend_mode=template["frontend_mode"]))
            q["out_of_scope"] = "Preserve admin flow and backend."
        ref = "docs/project/architecture/contracts/C-ITEM.md"
        case.write_text(ref, "Status: APPROVED\nBACKEND stores once. INTEGRATION reads the saved choice.\n")
        req = case.get("requirements")
        req["items"][0]["spec_refs"] = [ref]
        case.put("requirements", req)
        q.update(architecture_refs=[ref], contract_hashes=context.lookup(root, "group", pid)["contract_hashes"],
                 allowed_paths=["app/label.txt"], acceptance=["Correct label fits"],
                 visual_scenarios=["Settings, member, open reminders"])
        if kind != "text":
            help_control = dict(id="help", source="app/help.js", variants=["hint"], gallery_locator="#help")
            q.update(components=["help"], allowed_paths=["app/settings.js"], acceptance=["Help leaves switch on"])
            case.write_text("app/settings.js", "showSettings()\n")
            if kind == "new":
                view = "docs/project/architecture/views/settings.md"
                case.write_text(view, "Status: APPROVED\nHelp beside reminders\n")
                q["architecture_refs"].append(view)
                q["allowed_paths"].append(help_control["source"])
                q.update(ui_scope="DESIGN", new_components=[help_control], design_changes=[help_control["source"]])
            else:
                kit = case.get("design")
                src = case.write_text(help_control["source"], "export const help = 'approved'\n")
                kit["sources"].append(dict(path=help_control["source"], sha256=design.source_digest(src)))
                kit["components"].append(help_control)
                case.put("design", kit)
        case.put("packets/"+pid, q)
        case.commit()
        case.git("remote", "add", "origin", "https://github.com/example/product.git")
        base = common.head(root)
        task = dict(id=1, user=dict(login="architect"), body=handoff.dispatch_header(pid, base))
        issue = dict(number=1, state="open", title="[HH1] "+pid, comments=1)
        route = context.route(root, "OC")
        docs = ["AGENTS.md", ".opencode/agents/hh-orchestrator.md"]
        docs += [n for n in route["read_now"] if n.startswith("docs/harness/")]
        size = sum((Path(common.__file__).resolve().parents[1]/n).stat().st_size for n in docs)
        with patch.object(handoff, "gh_json", side_effect=[issue, [task], issue, []]) as api, \
             patch.object(publication, "remote_head", side_effect=[base, None]) as heads, \
             patch.object(handoff, "parse", wraps=handoff.parse) as parse, \
             patch.object(subprocess, "run", wraps=subprocess.run) as git:
            start = time.perf_counter_ns()
            work = handoff.live(root, "OC", True)["work"]
            elapsed = (time.perf_counter_ns()-start)/1e6
            return (len(docs), size, len(json.dumps(work, ensure_ascii=False, separators=(",", ":")).encode()),
                    git.call_count, api.call_count + heads.call_count, parse.call_count), elapsed
    finally:
        case.doCleanups()


def main():
    print(__version__, "case docs bytes work_bytes git mock_remote parses median_ms min_ms max_ms")
    for kind in ("text", "new", "reuse"):
        measure(kind)
        data = [measure(kind) for _ in range(9)]
        records, times = zip(*data)
        assert len(set(records)) == 1
        print(kind, *records[0], *(round(f(times), 2) for f in (statistics.median, min, max)))


if __name__ == "__main__":
    main()
