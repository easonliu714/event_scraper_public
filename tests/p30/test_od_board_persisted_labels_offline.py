#!/usr/bin/env python3
"""Pure persisted Board label validation and Diff; existing synthetic CE LIST."""
import ast
import copy
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    const={"HOLD","_TOURISM_7778","_TOURISM_LICENSE","_TOURISM_ID","_TOURISM_TZ",
           "_TOURISM_LIST_CAP","_TOURISM_DETAIL_CAP","_NTPC_CATALOGUE","_NTPC_ID",
           "_CE_CATALOGUE","_CE_KIND","_CE_CAP","_CE_MAX_ROWS","_CE_ID","_CE_CONTACT",
           "_CITY121340_CATALOGUE","_CITY121340_KIND","_MOC6478_CATALOGUE","_MOC6478_KIND","_MOC6478_UID","_OD_BOARD_KIND","_OD_CLOCK",
           "_OPEN_DATA_DETAIL_HOLDS","_ISOLATED_SNAPSHOT_MAX_BYTES","_OD_DIFF_FIELDS","_gov_od_DIGEST"}
    funcs={"utc","_tourism_match_hash","_tourism_list_record","_open_data_detail_is_held",
           "_mark_open_data_list_only","tourism_7778_review","_ce_safe_text","_ce_has_visible_label",
           "_ce_day","_ce_json","cultureexpress_151940_list_review","_od_board_catalogues",
           "_od_period_has_ended","_od_label_key","_od_board_row","_build_open_data_review_board",
           "_od_review_clock","_gov_od_hash","_gov_od_digest","_od_validate_all_expired_board",
           "_od_preview_period_endpoint","_open_data_review_preview_components","diff_open_data_review_boards"}
    tree=ast.parse(source)
    keep,seen=[],set()
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in funcs:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in const:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==const|funcs,(const|funcs)-seen
    env={"re":re,"hashlib":hashlib,"json":json,"datetime":datetime,"timedelta":timedelta,"timezone":timezone}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    stamp=env["utc"]("2026-12-12T10:00:00Z")
    ce_raw=json.dumps([{"ID":"board-1","Caption":"合成展覽","Venue":"示範展覽室","Category":"展覽",
                       "StartDate":"2026-12-01","EndDate":"2026-12-30"}],ensure_ascii=False).encode()
    ce=env["cultureexpress_151940_list_review"](raw=ce_raw,list_sha256=sha(ce_raw),catalogue=env["_CE_CATALOGUE"],
          observed_at=stamp,as_of=stamp)
    dump=lambda d:json.dumps(d,ensure_ascii=False).encode()
    raw=dump(ce)
    base=env["_build_open_data_review_board"]([(raw,sha(raw))],stamp)
    cases=[]
    for field in ("title","location"):
        for name,value in (("zero width","\u200b\u200d"),("blank glyph","\u2800\u3164"),("marks","\u0301\ufe0f")):
            cases.append((field+" "+name+" matched",field,value,"matched",False))
            cases.append((field+" "+name+" legacy",field,value,"legacy",False))
            cases.append((field+" "+name+" member only",field,value,"member",False))
        for name,value in (("visible multilingual","Cafe\u0301 台北 👩\u200d🎨"),("visible symbol","★"),("mixed filler","\u2800場館")):
            cases.append((field+" "+name+" matched",field,value,"matched",True))
            cases.append((field+" "+name+" legacy",field,value,"legacy",True))
    cases.append(("original",None,None,"matched",True))
    passed=0;total=0
    for name,field,value,mode,valid in cases:
        new=copy.deepcopy(base);new["as_of"]="2026-12-12T10:01:00+00:00"
        card=new["cards"][0];member=card["members"][0]
        if field and mode!="member":card[field]=value
        if field and mode in ("matched","member"):member["observed_labels"][field]=value
        if mode=="legacy":member.pop("observed_labels")
        a,b=dump(base),dump(new)
        for axis in ("preview","diff"):
            total+=1
            try:
                if axis=="preview":
                    returned,_,parts,count=env["_open_data_review_preview_components"](b,sha(b))
                    ok=valid and returned==new and len(parts)==count==1
                    if valid and field:ok=ok and value in parts[0]
                else:
                    result=env["diff_open_data_review_boards"](prior_raw=a,prior_sha256=sha(a),candidate_raw=b,candidate_sha256=sha(b))
                    ok=valid and result["lkg_action"]=="RETAIN_PINNED_PRIOR" and result["commit_permitted"] is False
                    ok=ok and result["native_get"]==result["published_delta"]==0
                    if valid and field:ok=ok and result["counts"]["fields_changed"]==1
                    else:ok=ok and result["counts"]["unchanged"]==1
            except ValueError as exc:
                expected="OD_PREVIEW_SOURCE_LABEL_BINDING_HOLD" if mode=="member" else "OD_PREVIEW_CARD_SCHEMA_HOLD"
                ok=not valid and str(exc)==expected
            ok=ok and dump(base)==a and dump(new)==b
            passed+=ok;print(("PASS " if ok else "FAIL ")+axis+" "+name)
    print(f"BOARD_PERSISTED_LABELS {passed}/{total}")
    return passed==total

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_od_board_persisted_labels_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
