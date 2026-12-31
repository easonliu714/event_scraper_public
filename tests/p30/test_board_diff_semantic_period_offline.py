#!/usr/bin/env python3
"""Pure exact Board diff period-equivalence contract, existing synthetic LIST."""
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
    raw="""<EventList xmlns="https://media.taiwan.net.tw/standard/schema/2.0">
      <UpdateTime>2026-12-12T08:00:00+08:00</UpdateTime>
      <Events><Event><EventID>Event_A15010000H_999999</EventID>
      <EventName>測試市集</EventName><StartDateTime>2026-12-13T10:00:00+08:00</StartDateTime>
      <EndDateTime>2026-12-13T15:45:00+08:00</EndDateTime>
      <EventStatus>EventScheduled</EventStatus><UpdateTime>2026-12-11T08:00:00+08:00</UpdateTime>
      <PostalAddress><City>臺北市</City><Town>中正區</Town><StreetAddress>測試路1號</StreetAddress></PostalAddress>
      </Event></Events></EventList>""".encode()
    sha=lambda b:hashlib.sha256(b).hexdigest()
    utc=env["utc"]
    stamp=utc("2026-12-12T10:00:00Z")
    packet=env["tourism_7778_review"](listing=raw,event_id="Event_A15010000H_999999",as_of=stamp,
                  list_sha256=sha(raw),detail_hold="NOT_ATTEMPTED")
    ce_raw=json.dumps([{"ID":"board-1","Caption":"合成展覽","Venue":"示範展覽室","Category":"展覽",
                       "StartDate":"2026-12-01","EndDate":"2026-12-30"}],ensure_ascii=False).encode()
    ce=env["cultureexpress_151940_list_review"](raw=ce_raw,list_sha256=sha(ce_raw),catalogue=env["_CE_CATALOGUE"],
          observed_at=stamp,as_of=stamp)
    dump=lambda d:json.dumps(d,ensure_ascii=False).encode()
    def board(d):
        b=dump(d)
        return env["_build_open_data_review_board"]([(b,sha(b))],stamp)
    timed,dates=board(packet),board(ce)
    cases=[
       ("exact timed",timed,{},[]),
       ("equivalent offset start",timed,{"period_start":"2026-12-13T10:00:00+08:00"},[]),
       ("equivalent Z end",timed,{"period_end":"2026-12-13T07:45:00Z"},[]),
       ("equivalent minute and zero fraction",timed,{"period_start":"2026-12-13T02:00Z","period_end":"2026-12-13T07:45:00.000000Z"},[]),
       ("equivalent seconds nonzero offset",timed,{"period_start":"2026-12-12T21:00:00-05:00"},[]),
       ("one microsecond changed",timed,{"period_start":"2026-12-13T02:00:00.000001Z"},["period_start"]),
       ("end second changed",timed,{"period_end":"2026-12-13T07:45:01Z"},["period_end"]),
       ("invalid legacy offset not normalized",timed,{"period_start":"2026-12-13T11:00:00+08:60"},["period_start"]),
       ("unknown offset not normalized",timed,{"period_start":"2026-12-13T02:00:00-00:00"},["period_start"]),
       ("same date slash",dates,{"period_start":"2026/12/01","period_end":"2026/12/30"},[]),
       ("different date",dates,{"period_end":"2026/12/31"},["period_end"]),
       ("precision remains distinct",dates,{"period_precision":"LIST_TIMESTAMP_PERIOD_ONLY","period_start":"2026-12-01T00:00:00Z","period_end":"2026-12-30T00:00:00Z"},["period_start","period_end","period_precision"]),
    ]
    passed=0
    for name,base,changes,expected in cases:
        new=copy.deepcopy(base)
        new["as_of"]="2026-12-12T10:01:00+00:00"
        new["cards"][0].update(changes)
        a,b=dump(base),dump(new)
        result=env["diff_open_data_review_boards"](prior_raw=a,prior_sha256=sha(a),candidate_raw=b,candidate_sha256=sha(b))
        if expected:
            ok=result["counts"]["fields_changed"]==1 and result["changes"][0]["changed_fields"]==expected
        else:
            ok=result["counts"]["unchanged"]==1 and result["changes"]==[]
        ok=ok and result["lkg_action"]=="RETAIN_PINNED_PRIOR" and result["commit_permitted"] is False
        ok=ok and result["native_get"]==result["published_delta"]==0 and dump(base)==a and dump(new)==b
        passed+=ok
        print(("PASS " if ok else "FAIL ")+name)
    print(f"BOARD_DIFF_SEMANTIC_PERIOD {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: test_board_diff_semantic_period_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f: source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
