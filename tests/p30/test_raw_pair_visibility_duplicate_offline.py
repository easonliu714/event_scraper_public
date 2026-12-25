#!/usr/bin/env python3
"""Raw-pair synthetic HTML duplicate visibility attribute ambiguity; no HTTP or storage."""
import ast
import base64
import copy
import hashlib
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from types import SimpleNamespace
from urllib.parse import urljoin, urlsplit

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    names={"utc","_raw_source_detail_id","inspect_raw_pair","_RawPairHTML"}
    tree=ast.parse(source)
    keep=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    assert {n.name for n in keep}==names
    # Existing raw_pair_packet fixture uses these exact pinned source-reader constants.
    registry={"tainex":{"module":SimpleNamespace(LIST="https://www.tainex.com.tw/event",
        DETAIL="https://www.tainex.com.tw/event/691",TITLE="2026臺灣國際食品暨設備展"),
        "platform_id":"TAINEX","namespace":"event"},
        "famiticket":{"module":SimpleNamespace(LIST="https://www.famiticket.com.tw/Home",
        DETAIL="https://www.famiticket.com.tw/Home/Activity/Info/MABvAE4ALwBxAEkAcQB3ADkAawB0AHUASgBlAGwAZwA3AGkAOQBsAEwATwBsAHIAOQBpADIANQBuAEkAcQBmAHYAZwBOADAAegBlAE0AQQBtAEwAZwA9AA2",
        TITLE="2026TECA台北國際音響大展｜超越雙11音響週年慶"),"platform_id":"FAMITICKET","namespace":"Home/Activity/Info"}}
    env={"REGISTRY":registry,"datetime":datetime,"timezone":timezone,"urljoin":urljoin,
         "urlsplit":urlsplit,"HTMLParser":HTMLParser,"base64":base64,"hashlib":hashlib,"re":re}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    now=env["utc"]("2026-11-10T07:55:00Z")
    def pack(source,listing,detail):
        m=registry[source]["module"]
        return {"source":source,"list_url":m.LIST,"detail_url":m.DETAIL,"observed_at":"2026-11-09T08:00:00Z",
                "list_html_b64":base64.b64encode(listing.encode()).decode(),
                "detail_html_b64":base64.b64encode(detail.encode()).decode()}
    passed=total=0
    for source,spec in registry.items():
        m=spec["module"];good=m.DETAIL;other=good+"9";path=urlsplit(good).path
        valid=f'<a href="{good}">{m.TITLE}</a>'
        normal=f'<h1>{m.TITLE}</h1>'
        cases=[
          ("single visible",valid,normal,True,None),
          ("single hidden only",'<div class="hidden">'+valid+'</div>',normal,False,"RAW_LIST_EXACT_ID_TITLE_HOLD"),
          ("explicit hidden + valid",'<div hidden>'+valid+'</div>'+valid,normal,True,None),
          ("aria hidden then visible",'<div aria-hidden="true" aria-hidden="false">'+valid+'</div>',normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("aria visible then hidden",'<div aria-hidden="false" aria-hidden="true">'+valid+'</div>',normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("class hidden then visible",'<div class="hidden" class="other">'+valid+'</div>',normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("style hidden then visible",'<div style="display:none" style="display:block">'+valid+'</div>',normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("detail visibility conflict",valid,'<div style="visibility:hidden" STYLE="visibility:visible">'+normal+'</div>',False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("duplicate case-normalized aria",'<div ARIA-HIDDEN="true" aria-hidden="false">'+valid+'</div>',normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("conflict and separate valid",'<div class="hidden" class="present">other</div>'+valid,normal,False,"RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD"),
          ("semantically hidden duplicates",'<div class="hidden" class="sr-only">'+valid+'</div>'+valid,normal,True,None),
          ("semantically visible duplicates",'<div style="color:red" style="color:blue">'+valid+'</div>',normal,True,None),
          ("semantically identical aria",'<div aria-hidden="FALSE" aria-hidden=" false ">'+valid+'</div>',normal,True,None),
          ("explicit hidden dominates conflict",'<div hidden class="hidden" class="present">'+valid+'</div>'+valid,normal,True,None),
          ("inert dominates conflict",'<div inert aria-hidden="true" aria-hidden="false">'+valid+'</div>'+valid,normal,True,None),
          ("hidden subtree conflict ignored",'<div hidden><span style="display:none" style="display:block">'+valid+'</span></div>'+valid,normal,True,None),
          ("unrelated duplicate attrs",'<div title="one" title="two">'+valid+'</div>',normal,True,None),
        ]
        for label,listing,detail,accepted,reason in cases:
            p=pack(source,listing,detail);before=copy.deepcopy(p);total+=1
            try:
                d=env["inspect_raw_pair"](p,now)
                ok=accepted and d["decision"]=="REVIEW_RAW_PAIR_IDENTITY_ONLY" and d["source_title_unattested"]==m.TITLE
                ok=ok and d["accepted_fields"]==0 and d["lkg_promoted"] is False
                ok=ok and d["native_http_attested"] is False and d["commit_permitted"] is False and d["published"] is False
            except ValueError as exc:
                ok=not accepted and (str(exc)==reason or (reason=="RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD" and str(exc) in ("RAW_LIST_EXACT_ID_TITLE_HOLD","RAW_DETAIL_EXACT_TITLE_HOLD")))
            ok=ok and p==before
            passed+=ok
            print(("PASS " if ok else "FAIL ")+source+" "+label)
    print(f"RAW_PAIR_VISIBILITY_CONFLICT {passed}/{total}")
    return passed==total

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: test_raw_pair_visibility_duplicate_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f: source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
