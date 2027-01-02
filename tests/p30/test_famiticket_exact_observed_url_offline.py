#!/usr/bin/env python3
"""Pinned FamiTicket observation identity: synthetic values only, no source requests."""
import copy
import sys

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    env={}
    exec(compile(source,"<exact source>","exec"),env)
    valid={"list_url":env["LIST"],"list_detail_href":env["DETAIL"],"detail_url":env["DETAIL"],
           "list_title":env["TITLE"],"detail_title":env["TITLE"],"period_start":env["PERIOD"][0],
           "period_end":env["PERIOD"][1],"exhibition_hours":"10:00-18:00","venue":env["VENUE"],
           "prices":dict(env["PRICES"]),"purchase_control":"我要購票"}
    stamp="2026-11-02T10:00:00+08:00"
    cases=[("exact canonical",None,None,True)]
    for key in ("list_url","list_detail_href","detail_url"):
        url=valid[key]
        for label,value in [
            ("leading space"," "+url),("leading control","\x01"+url),
            ("embedded tab",url.replace("/Home","/Ho\tme",1)),
            ("embedded newline",url.replace("/Home","/Ho\nme",1)),
            ("empty fragment",url+"#"),("empty query",url+"?"),
            ("nonempty fragment",url+"#section"),("nonempty query",url+"?a=1"),
            ("wrong host",url.replace("www.famiticket.com.tw","example.invalid",1)),
            ("wrong path",url+"x"),("wrong scheme",url.replace("https:","http:",1)),
            ("case changed scheme",url.replace("https:","HTTPS:",1)),("non-string",None)]:
            cases.append((key+" "+label,key,value,False))
    passed=0
    for name,key,value,accepted in cases:
        obs=copy.deepcopy(valid)
        if key is not None: obs[key]=value
        before=copy.deepcopy(obs)
        d=env["inspect"](obs,stamp)
        ok=d["releaseState"]=="HARD_HOLD_NO_PUBLICATION" and d["published"] is False
        ok=ok and d["acceptedFields"]==d["ticketSessionIdsVerified"]==d["goldenAccepted"]==0 and obs==before
        if accepted:
            ok=ok and d["decision"]=="REVIEW_WITH_HOLD" and len(d["candidateFields"])==9
            ok=ok and all(f["source"]==env["DETAIL"] and f["decision"]=="REVIEW" for f in d["candidateFields"])
        else:
            ok=ok and d["decision"]=="HOLD_"+key.upper() and d["candidateFields"]==[]
        passed+=ok
        print(("PASS " if ok else "FAIL ")+name)
    print(f"FAMITICKET_EXACT_OBSERVED_URL {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: test_famiticket_exact_observed_url_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f: source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
