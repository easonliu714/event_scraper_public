#!/usr/bin/env python3
"""EventRadar non-source race A1. Standard library only. No source access."""
import argparse
import base64
import datetime as dt
import email.utils
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO = "easonliu714/event_scraper_public"
BRANCH = "qa/eventradar-raw5-20261212-a1"
SCOPE = "validation-raw5-tainex-20261212-a1"
REF = "refs/heads/source-claims/" + SCOPE
REF_PATH = "/git/ref/heads/source-claims/" + SCOPE
WORKFLOW = ".github/workflows/eventradar_raw5_tainex_a1.yml"
BASE = "https://api.github.com/repos/" + REPO
RULESET = 27026973
RULESET_UPDATED = "2026-11-11T19:29:30.981+08:00"
CANDIDATES = {
    "termux": "ceb1d533ff88e57b686734b535db7131462c85d0",
    "runner": "b9eb7985cb6a8d8881cab1252271b0a9a69eef47",
}
SAFE_HEADERS = ("Date", "X-GitHub-Request-Id", "Content-Type", "Retry-After")
MAX_BODY = 256 * 1024
UTC = dt.timezone.utc

class Hold(Exception):
    pass

class Fail(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def require(condition, code):
    if not condition:
        raise Hold(code)

def api(method, path, token=None, payload=None):
    gets = {REF_PATH, "/rulesets/" + str(RULESET)}
    gets.update("/git/commits/" + sha for sha in CANDIDATES.values())
    get_run = bool(re.fullmatch(r"/actions/runs/[1-9][0-9]{0,19}", path))
    require((method == "GET" and (path in gets or get_run) and payload is None)
            or (method == "POST" and path == "/git/refs" and token
                and isinstance(payload, dict) and set(payload) == {"ref", "sha"}
                and payload["ref"] == REF and payload["sha"] in CANDIDATES.values()),
            "API_SCOPE")
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "EventRadar-NonSource-RAW5-A1",
               "Cache-Control": "no-cache"}
    if token:
        require(not re.search(r"\s", token), "TOKEN_FORMAT")
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
             data=None if payload is None else json.dumps(payload).encode("utf-8"))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    begin, monotonic = time.time_ns(), time.monotonic_ns()
    try:
        try:
            response = opener.open(req, timeout=12)
        except urllib.error.HTTPError as err:
            response = err
        with response:
            status = response.code
            safe = {k: response.headers[k] for k in SAFE_HEADERS if response.headers.get(k)}
            try:
                buf = response.read(MAX_BODY + 1)
                clipped = len(buf) > MAX_BODY
                raw = buf[:MAX_BODY]
                body_error = None
            except Exception as err:
                raw, clipped, body_error = b"", False, type(err).__name__
        return {"status": status, "headers": safe, "body_b64": base64.b64encode(raw).decode(),
                "body_sha256": hashlib.sha256(raw).hexdigest(), "truncated": clipped,
                "transport_error": body_error, "start_unix_ns": begin,
                "end_unix_ns": time.time_ns(), "elapsed_monotonic_ns": time.monotonic_ns()-monotonic}
    except Exception as err:
        return {"status": None, "transport_error": type(err).__name__, "headers": {},
                "body_b64": "", "body_sha256": hashlib.sha256(b"").hexdigest(), "truncated": False,
                "start_unix_ns": begin, "end_unix_ns": time.time_ns(),
                "elapsed_monotonic_ns": time.monotonic_ns()-monotonic}

def body(rec):
    require(not rec.get("transport_error") and rec.get("truncated") is False, "HTTP_BODY_INCOMPLETE")
    raw = base64.b64decode(rec["body_b64"], validate=True)
    require(hashlib.sha256(raw).hexdigest() == rec.get("body_sha256"), "HTTP_BODY_SHA")
    obj = json.loads(raw)
    require(isinstance(obj, dict), "HTTP_JSON_TYPE")
    return obj

def ok_rules(rec, full=True):
    require(rec["status"] == 200, "RULESET_READ")
    b = body(rec); c = b.get("conditions", {}).get("ref_name", {})
    require(b.get("id") == RULESET and b.get("target") == "branch"
            and b.get("enforcement") == "active"
            and c.get("include") == ["refs/heads/source-claims/*"] and c.get("exclude") == []
            and {r.get("type") for r in b.get("rules", [])} == {"update", "deletion", "non_fast_forward"},
            "RULESET_DRIFT")
    def canonical_utc(value):
        return dt.datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(UTC)
    require(isinstance(b.get("updated_at"), str)
            and canonical_utc(b["updated_at"]) == canonical_utc(RULESET_UPDATED), "RULESET_UPDATED_DRIFT")
    if full or "bypass_actors" in b:
        require(b.get("bypass_actors") == [], "FULL_RULESET_BYPASS_NOT_VERIFIED")
    if full or "current_user_can_bypass" in b:
        require(b.get("current_user_can_bypass") == "never", "ACTOR_BYPASS_NOT_VERIFIED")

def ok_absent(rec):
    require(rec.get("status") == 404 and body(rec).get("message") == "Not Found", "REF_NOT_FRESH")

def validate_candidate(rec, sha):
    require(rec["status"] == 200, "CANDIDATE_READ")
    obj = body(rec)
    require(obj.get("sha") == sha and isinstance(obj.get("message"), str), "CANDIDATE_SHA")
    require("non-source" in obj["message"].lower() or "non_source" in obj["message"].lower(),
            "CANDIDATE_NOT_NON_SOURCE")

def ref_sha(rec):
    require(rec.get("status") == 200, "WINNER_GET")
    x = body(rec)
    obj = x.get("object", {})
    require(x.get("ref") == REF and obj.get("type") == "commit"
            and obj.get("sha") in CANDIDATES.values(), "WINNER_BINDING")
    return obj["sha"]

def seconds(server_rec):
    stamp = server_rec.get("headers", {}).get("Date")
    require(stamp is not None, "GITHUB_DATE_MISSING")
    t = email.utils.parsedate_to_datetime(stamp)
    require(t.tzinfo is not None, "GITHUB_DATE_INVALID")
    return t.timestamp()

def clock_check(rec):
    lo = rec["start_unix_ns"]/1e9
    hi = rec["end_unix_ns"]/1e9
    require(0 <= hi-lo <= 3 and lo-2 <= seconds(rec) <= hi+2, "CLOCK_SKEW_OR_NETWORK")

def save(path, value):
    # Append-only evidence. Never replace an existing journal or response.
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)+"\n").encode()
    dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd)
        with os.fdopen(fd, "wb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.fsync(dfd)
    finally:
        os.close(dfd)

def private_root():
    home = Path.home().resolve(strict=True)
    root = home / ".eventradar-raw5-tainex-a1"
    root.mkdir(mode=0o700, exist_ok=True)
    v = root.lstat()
    require(stat.S_ISDIR(v.st_mode) and v.st_uid == os.getuid()
            and stat.S_IMODE(v.st_mode) == 0o700, "EVIDENCE_DIR_NOT_PRIVATE")
    return root

def gh_termux_token():
    try:
        r = subprocess.run(["gh", "auth", "token", "--hostname", "github.com"],
            timeout=10, check=True, capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as err:
        raise Hold("TERMUX_GH_AUTH_REQUIRED") from err
    tok = r.stdout.strip()
    require(bool(tok), "TERMUX_GH_AUTH_REQUIRED")
    return tok

def live_context(role):
    if role == "termux":
        require("com.termux" in sys.executable and (sys.platform.startswith("linux") or sys.platform == "android")
                and os.environ.get("GITHUB_ACTIONS") != "true", "TERMUX_CONTEXT")
        return {"executor": "Android-Termux"}, gh_termux_token()
    env = os.environ
    required = {"GITHUB_ACTIONS":"true", "GITHUB_REPOSITORY":REPO, "GITHUB_EVENT_NAME":"push",
                "GITHUB_REF":"refs/heads/"+BRANCH, "GITHUB_RUN_ATTEMPT":"1",
                "RUNNER_ENVIRONMENT":"github-hosted"}
    require(all(env.get(k)==v for k,v in required.items()), "RUNNER_CONTEXT")
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    require(event.get("created") is True and event.get("deleted") is False
            and event.get("ref") == "refs/heads/"+BRANCH, "RUNNER_NOT_NEW_BRANCH")
    run = env.get("GITHUB_RUN_ID", "")
    sha = env.get("GITHUB_SHA", "")
    require(re.fullmatch(r"[1-9][0-9]{0,19}",run) and re.fullmatch("[a-f0-9]{40}",sha)
            and bool(env.get("GITHUB_TOKEN")), "RUNNER_PROVENANCE")
    return {"executor":"GitHub-hosted", "run_id":run, "run_attempt":1, "head_sha":sha,
            "event":"push", "branch":BRANCH}, env["GITHUB_TOKEN"]

def parse_start(s):
    require(isinstance(s,str) and bool(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",s)),
            "START_NOT_UTC")
    return int(dt.datetime.fromisoformat(s[:-1]+"+00:00").timestamp())

def iso(sec):
    return dt.datetime.fromtimestamp(sec, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

def preflight(token, role):
    rules = api("GET", "/rulesets/"+str(RULESET), token if role=="termux" else None)
    ok_rules(rules, full=role=="termux")
    candidates = {}
    for role, sha in CANDIDATES.items():
        r = api("GET", "/git/commits/"+sha)
        validate_candidate(r, sha); candidates[role] = r
    absent = api("GET", REF_PATH, token)
    ok_absent(absent)
    clock_check(absent)
    return {"rules":rules, "candidates":candidates, "absence":absent}

def contender(role, start):
    root = private_root()
    require(not (root/"intent.json").exists() and not (root/"attempt.json").exists(), "ALREADY_CONSUMED_NO_RETRY")
    provenance, token = live_context(role)
    initial = preflight(token, role)
    if role == "runner":
        require(start is None, "RUNNER_HAS_FIXED_BARRIER_GENERATION")
        start = iso(int(time.time())+600)
    t = parse_start(start)
    require(45 <= t-time.time() <= 660, "LATE_OR_OUTSIDE_WINDOW")
    print("READY " + role + " START_AT_UTC=" + start + " REF=" + REF, flush=True)
    # Re-read close to the common barrier; never issue any POST during preparation.
    wait(t-18)
    near_rules=api("GET", "/rulesets/"+str(RULESET), token if role=="termux" else None)
    ok_rules(near_rules, full=role=="termux")
    near = api("GET", REF_PATH, token)
    ok_absent(near); clock_check(near)
    require(time.time() < t-3, "PRE_BARRIER_PREFLIGHT_LATE")
    initial["near_absence"]=near
    initial["near_rules"]=near_rules
    record = {"schema":"eventradar-raw5-a1-v1", "role":role, "ref":REF,
              "candidate_sha":CANDIDATES[role], "start_at_utc":start, "provenance":provenance,
              "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "preflight":initial}
    save(root/"intent.json", record)
    print("ARMED " + role + " START_AT_UTC=" + start, flush=True)
    wait(t)
    require(0 <= time.time()-t <= 1.5, "MISSED_BARRIER_CONSUMED")
    payload = {"ref":REF,"sha":CANDIDATES[role]}
    response = api("POST","/git/refs",token,payload)  # The only write call. Never retried.
    record["http"] = response
    record["post_payload"] = payload
    save(root/"attempt.json",record)
    print("ATTEMPT_RECORDED role=" + role + " HTTP=" + str(response["status"]), flush=True)

def wait(t):
    while True:
        remain=t-time.time()
        if remain <= 0: return
        time.sleep(min(remain,1.0))

def grade(a,b):
    require(a.get("role")=="termux" and b.get("role")=="runner", "TWO_ROLES_REQUIRED")
    require(a.get("start_at_utc")==b.get("start_at_utc"), "BARRIER_MISMATCH")
    start=parse_start(a["start_at_utc"])
    pinned=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for rec in (a,b):
        role=rec["role"]
        require(rec.get("schema")=="eventradar-raw5-a1-v1" and rec.get("ref")==REF
                and rec.get("candidate_sha")==CANDIDATES[role]
                and rec.get("post_payload")=={"ref":REF,"sha":CANDIDATES[role]}
                and rec.get("script_sha256")==pinned,"EVIDENCE_SCOPE")
        f=rec["preflight"]
        ok_rules(f["rules"], full=role=="termux"); ok_rules(f["near_rules"], full=role=="termux"); ok_absent(f["absence"]); ok_absent(f["near_absence"])
        clock_check(f["near_absence"])
        for who,sha in CANDIDATES.items(): validate_candidate(f["candidates"][who],sha)
        h=rec["http"]
        require(h["headers"].get("X-GitHub-Request-Id"),"REQUEST_ID_MISSING")
        require(start-0.1 <= h["start_unix_ns"]/1e9 <= start+1.6
                and 0 < h["elapsed_monotonic_ns"] <= 20e9
                and h["end_unix_ns"]>=h["start_unix_ns"],"BARRIER_WINDOW")
        require(abs(seconds(h)-start)<=21,"GITHUB_RESPONSE_DATE_WINDOW")
    h1,h2=a["http"],b["http"]
    if h1["status"]==h2["status"]==201:
        raise Fail("TWO_WINNERS")
    require(sorted(str(x["status"]) for x in (h1,h2))==["201","422"],"NOT_ONE_201_AND_ONE_422")
    require(h1["headers"]["X-GitHub-Request-Id"]!=h2["headers"]["X-GitHub-Request-Id"],"DUPLICATE_REQUEST_ID")
    require(max(h1["start_unix_ns"],h2["start_unix_ns"]) < min(h1["end_unix_ns"],h2["end_unix_ns"]),
            "CLIENT_INTERVALS_DO_NOT_OVERLAP")
    winner,loser=(a,b) if h1["status"]==201 else (b,a)
    w=body(winner["http"]); z=body(loser["http"])
    if w.get("ref")!=REF or w.get("object",{}).get("type")!="commit" or w.get("object",{}).get("sha")!=winner["candidate_sha"]:
        raise Fail("WINNER_HTTP_BINDING")
    require(z.get("message")=="Reference already exists", "422_NOT_EXACT_COLLISION")
    require(a.get("provenance",{}).get("executor")=="Android-Termux", "TERMUX_PROVENANCE")
    p=b.get("provenance",{})
    require(p.get("executor")=="GitHub-hosted" and p.get("run_attempt")==1 and p.get("branch")==BRANCH
            and bool(re.fullmatch(r"[1-9][0-9]{0,19}",p.get("run_id",""))),"RUNNER_PROVENANCE")
    return winner, p

def small_file(p):
    with open(p,"rb") as f:
        data=f.read(2_000_001)
    require(0<len(data)<=2_000_000,"EVIDENCE_FILE_SIZE")
    return json.loads(data)

def verify(args):
    sealed = {"schema":"eventradar-raw5-a1-assessment-v1","ref":REF,
              "source_authority":False, "source_gets":0, "claim_granted":False}
    try:
        a,b=small_file(args.termux),small_file(args.runner)
        winner,p=grade(a,b)
        read=api("GET",REF_PATH)
        run=api("GET","/actions/runs/"+p["run_id"])
        rc=api("GET","/rulesets/"+str(RULESET),gh_termux_token())
        cs=api("GET","/git/commits/"+winner["candidate_sha"])
        sealed["independent"]={"ref":read,"workflow_run":run,"ruleset":rc,"winner_commit":cs}
        ok_rules(rc); validate_candidate(cs,winner["candidate_sha"])
        if ref_sha(read)!=winner["candidate_sha"]: raise Fail("REMOTE_WINNER_MISMATCH")
        require(run["status"]==200,"RUN_READ")
        k=body(run)
        require(str(k.get("id"))==p["run_id"] and k.get("run_attempt")==1
                and k.get("head_branch")==BRANCH and k.get("head_sha")==p.get("head_sha")
                and k.get("event")=="push" and k.get("path")==WORKFLOW
                and k.get("status")=="completed" and k.get("conclusion")=="success", "RUN_BINDING")
        sealed.update(decision="PASS_NON_SOURCE_SAME_BARRIER_COLLISION_ONLY",
                      winner=winner["role"], winner_sha=winner["candidate_sha"],
                      limitations="Client clock/interval corroboration; not GitHub internal server scheduling or six-hour source admission.")
        code=0
    except Fail as e:
        sealed.update(decision="FAIL", reason=str(e)); code=3
    except (Hold,ValueError,TypeError,KeyError,OSError) as e:
        sealed.update(decision="HOLD",reason=str(e) if isinstance(e,Hold) else type(e).__name__); code=2
    save(Path(args.out).resolve(),sealed)
    print(json.dumps({k:v for k,v in sealed.items() if k!="independent"},ensure_ascii=False))
    return code

def main():
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest="cmd",required=True)
    s.add_parser("plan")
    s.add_parser("termux-preflight")
    c=s.add_parser("contend")
    c.add_argument("--role",required=True,choices=sorted(CANDIDATES))
    c.add_argument("--start-at")
    c.add_argument("--confirm",required=True,choices=[SCOPE])
    v=s.add_parser("verify")
    v.add_argument("--termux",required=True); v.add_argument("--runner",required=True)
    v.add_argument("--out",required=True)
    a=p.parse_args()
    if a.cmd=="plan":
        print(json.dumps({"decision":"PLAN_ONLY_NO_IO","ref":REF,"branch":BRANCH,
                          "candidates":CANDIDATES,"official_source_gets":0},indent=2))
        return 0
    try:
        if a.cmd=="verify": return verify(a)
        if a.cmd=="termux-preflight":
            _, tok = live_context("termux")
            preflight(tok,"termux")
            print("PASS_TERMUX_READ_ONLY_PREFLIGHT; NO_CREATE; NO_SOURCE_GET")
            return 0
        contender(a.role,a.start_at); return 0
    except (Hold,ValueError,TypeError,KeyError,OSError) as e:
        print("HOLD " + (str(e) if isinstance(e,Hold) else type(e).__name__) + " NO_RETRY",file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
