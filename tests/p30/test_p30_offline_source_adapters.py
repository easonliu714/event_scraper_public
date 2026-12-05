"""No-network, source-owned KKTIX and ACCUPASS LIST->DETAIL adapter regressions."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.p30_offline_source_adapters import replay_offline_sources


class TwoProviderOfflineAdapterTests(unittest.TestCase):
    def _fixture(self, root):
        stamp = "2026-11-23T10:00:00+08:00"
        manifest = {"mode": "SEALED_OFFLINE_REPLAY_ONLY", "sources": {}}
        for provider, base, path in (
            ("kktix", "https://kktix.com", "/events/abc123"),
            ("accupass", "https://www.accupass.com", "/event/abc123"),
        ):
            title = "已封存同一活動 ID 測試 " + provider
            entry_url = base + path
            if provider == "kktix":
                listing = ('<a href="' + path + '" title="' + title +
                           '"><span class="name">' + title + '</span></a>').encode()
            else:
                listing = ('<a href="' + path + '"><h3>' + title +
                           '</h3></a>').encode()
            detail = ('<article><h1>' + title + '</h1>'
                      '<p>日期／票價尚未驗證</p></article>').encode()
            lp, dp = provider + "_list.html", provider + "_detail.html"
            (root / lp).write_bytes(listing)
            (root / dp).write_bytes(detail)
            def receipt(raw, url):
                return {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url": url,
                        "body_sha256": hashlib.sha256(raw).hexdigest(),
                        "observed_at": stamp}
            manifest["sources"][provider] = {
                "list_file": lp, "list_receipt": receipt(listing, base + "/"),
                "details": {"abc123": {
                    "detail_file": dp, "receipt": receipt(detail, entry_url)}},
            }
        return manifest

    def test_venue_capture_producer_order_sealing_and_fail_closed(self):
        from scripts.p30_offline_source_adapters import (
            produce_venue_native_capture, review_venue_native_capture,
            commit_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            for provider, listing, detail, html in (
                ("twtc", "https://twtc.com.tw/exhibition?p=home",
                 "https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home",
                 '<table><tr><td>11/06 ~ 11/09</td><td><a href="https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home">活動測試61000</a></td><td>主辦</td></tr></table>'),
                ("cksmh", "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr",
                 "https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000",
                 '<a href="https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000">活動測試61000</a>'),
            ):
                robots = listing.split("/", 3)[0] + "//" + listing.split("/", 3)[2] + "/robots.txt"
                urls = [robots, listing, detail]
                def response(url, stamp, mime, body):
                    return dict(requested_url=url, final_url=url, http_status=200,
                                observed_at=stamp, content_type=mime, body=body)
                original = {
                    robots: response(robots, "2026-11-29T21:00:00+08:00", "text/plain",
                                     b"User-agent: *\nDisallow:\nCrawl-delay: 10\n"),
                    listing: response(listing, "2026-11-29T21:00:10+08:00", "text/html", html.encode()),
                    detail: response(detail, "2026-11-29T21:00:20+08:00", "text/html",
                                     "<h1>活動測試61000</h1><p>展出日期：2026/11/06 ~ 2026/11/09</p>".encode())}
                calls = []
                def run(data, mode="ISOLATED_TRANSPORT_REPLAY_ONLY"):
                    calls.clear()
                    def transport(url):
                        calls.append(url)
                        return data[url]
                    return produce_venue_native_capture(provider=provider, run_id="replay-run-01",
                        executor_id="fixture-executor-01", fixture_transport=transport,
                        output_root=root, mode=mode)
                with self.assertRaisesRegex(ValueError, "VENUE_CAPTURE_PREFLIGHT_HOLD"):
                    run(original, "LIVE")
                self.assertEqual(calls, [])
                result = run(original)
                self.assertEqual(calls, urls)
                self.assertEqual(result["diagnostics"]["decision"], "ISOLATED_CAPTURE_REVIEW_ONLY")
                self.assertFalse(result["diagnostics"]["native_get_allowed"])
                dest = Path(result["directory"])
                self.assertEqual((dest / "list.html").read_bytes(), original[listing]["body"])
                self.assertEqual((dest / "detail.html").read_bytes(), original[detail]["body"])
                self.assertEqual((dest / "robots.txt").read_bytes(), original[robots]["body"])
                capture = json.loads((dest / "capture.json").read_text(encoding="utf-8"))
                report = review_venue_native_capture(capture, dest)
                self.assertEqual(report, result["report"])
                self.assertEqual(report["scope"], "VENUE_NATIVE_CAPTURE_REVIEW_ONLY")
                with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_AUTHORITY_HOLD"):
                    commit_offline_candidate_lkg(report, root)
                self.assertFalse((root / "_isolated_multi_source_candidates").exists())
                cases = [
                    (robots, "body", b"User-agent: *\nDisallow: /\n",
                     "VENUE_CAPTURE_ROBOTS_LIST_DENIED_HOLD", 1),
                    (robots, "body", b"User-agent: *\nDisallow:\nCrawl-delay: 90\n",
                     "VENUE_CAPTURE_ROBOTS_RATE_HOLD", 1),
                    (listing, "http_status", 403, "VENUE_CAPTURE_HTTP_403_STOP", 2),
                    (listing, "http_status", 429, "VENUE_CAPTURE_HTTP_429_STOP", 2),
                    (listing, "final_url", "https://example.org/", "VENUE_CAPTURE_REDIRECT_HOLD", 2),
                    (listing, "observed_at", "2026-11-29T21:00:01+08:00",
                     "VENUE_CAPTURE_REQUEST_GAP_HOLD", 2),
                    (detail, "http_status", 429, "VENUE_CAPTURE_HTTP_429_STOP", 3),
                    (detail, "body", b"<h1>Wrong event</h1>", "VENUE_CAPTURE_IDENTITY_REVIEW_HOLD", 3),
                ]
                for url, key, value, reason, count in cases:
                    bad = copy.deepcopy(original)
                    bad[url][key] = value
                    held = run(bad)
                    self.assertEqual(calls, urls[:count])
                    self.assertEqual(held["diagnostics"]["decision"], "HOLD")
                    self.assertEqual(held["diagnostics"]["hold_reason"], reason)
                    self.assertFalse(held["diagnostics"]["native_get_allowed"])
                    self.assertNotEqual(held["directory"], result["directory"])
                self.assertEqual((dest / "list.html").read_bytes(), original[listing]["body"])
            self.assertFalse((root / "docs").exists())

    def test_venue_native_capture_receipts_readonly_cli_and_negatives(self):
        from scripts.p30_offline_source_adapters import review_venue_native_capture
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sid = "61000"
            stamp = "2026-11-26T21:00:00+08:00"
            for provider, list_url, detail_url, html in (
                ("twtc", "https://twtc.com.tw/exhibition?p=home",
                 "https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home",
                 '<table><tr><td>11/06 ~ 11/09</td><td><a href="https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home">活動測試61000</a></td><td>主辦</td></tr></table>'),
                ("cksmh", "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr",
                 "https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000",
                 '<a href="https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000">活動測試61000</a>'),
            ):
                def record(name, body, url, observed_at=stamp):
                    (root / name).write_bytes(body)
                    return {"body_file": name, "receipt": {
                        "requested_url": url, "final_url": url, "http_status": 200,
                        "content_type": "text/html; charset=utf-8",
                        "body_sha256": hashlib.sha256(body).hexdigest(),
                        "observed_at": observed_at, "run_id": "native-run-001",
                        "executor_id": "native-executor-001"}}
                capture = {"kind": "VENUE_NATIVE_CAPTURE_REVIEW_V1", "provider": provider,
                           "list": record(provider + "-list.html", html.encode(), list_url),
                           "details": {sid: record(provider + "-detail.html",
                               "<h1>活動測試61000</h1><p>展出日期：2026/11/06 ~ 2026/11/09</p>".encode(),
                               detail_url)}}
                report = review_venue_native_capture(capture, root)
                self.assertEqual(report["listed_identities"][provider], [provider + ":" + sid])
                self.assertEqual(report["native_capture_review"]["list_receipt"],
                                 capture["list"]["receipt"])
                self.assertEqual(report["native_capture_review"]["detail_receipts"][sid],
                                 capture["details"][sid]["receipt"])
                self.assertEqual(report["native_capture_review"]["executor_provenance"],
                                 "UNVERIFIED_CALLER_SUPPLIED")
                self.assertFalse(report["native_capture_review"]["native_get_allowed"])
                self.assertFalse(report["native_capture_review"]["candidate_commit_allowed"])
                self.assertEqual((report["new_official_get"], report["accepted_fields"],
                                  report["published"]), (0, 0, 0))
                if provider == "twtc":
                    self.assertEqual(report["records"]["twtc:" + sid]["fields"]["activity_period"]["value"],
                                     ["2026-11-06", "2026-11-09"])
                for key, value, reason in (
                    ("final_url", "https://example.org/", "VENUE_NATIVE_REDIRECT_HOLD"),
                    ("http_status", 429, "VENUE_NATIVE_TRANSPORT_RECEIPT_HOLD"),
                    ("content_type", "application/json", "VENUE_NATIVE_TRANSPORT_RECEIPT_HOLD"),
                    ("body_sha256", "0" * 64, "SOURCE_RECEIPT_PROVENANCE_HOLD"),
                    ("run_id", "other-run-001", "VENUE_NATIVE_CAPTURE_RUN_OR_TIME_HOLD"),
                    ("observed_at", "2026-11-26T20:00:00+08:00", "VENUE_NATIVE_CAPTURE_RUN_OR_TIME_HOLD"),
                ):
                    bad = copy.deepcopy(capture)
                    bad["details"][sid]["receipt"][key] = value
                    with self.assertRaisesRegex(ValueError, reason):
                        review_venue_native_capture(bad, root)
                bad = copy.deepcopy(capture)
                bad["details"]["61001"] = bad["details"].pop(sid)
                with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_DETAIL_NOT_IN_LIST_HOLD"):
                    review_venue_native_capture(bad, root)
                cap = root / (provider + "-capture.json")
                cap.write_text(json.dumps(capture, ensure_ascii=False), encoding="utf-8")
                command = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                           "--venue-native-capture", str(cap), "--fixture-root", str(root)]
                self.assertEqual(json.loads(subprocess.check_output(command, text=True)), report)
                denied = subprocess.run(command + ["--candidate-root", str(root)],
                                        capture_output=True, text=True)
                self.assertNotEqual(denied.returncode, 0)
                self.assertIn("CAS is forbidden", denied.stderr)
                self.assertFalse((root / "_isolated_multi_source_candidates").exists())
                self.assertFalse((root / "docs").exists())

    def test_venue_backlog_restart_archive_fairness_and_legacy_compatibility(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg,load_offline_candidate_lkg,
            rollback_offline_candidate_lkg,select_partition_pending,
            build_partition_archive_batch)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            stamp="2026-11-26T21:00:00+08:00"
            ids=[str(61000+i) for i in range(23)]
            def receipt(raw,url):
                return {"evidence_class":"SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url":url,"observed_at":stamp,
                        "body_sha256":hashlib.sha256(raw).hexdigest()}
            def seed(provider):
                if provider=="twtc":
                    base="https://twtc.com.tw/exhibition_more.aspx?id="
                    url=lambda sid:base+sid+"&p=home"
                    list_url="https://twtc.com.tw/exhibition?p=home"
                    html="<table>"+"".join('<tr><td>11/06 ~ 11/09</td><td><a href="'+url(sid)+'">活動測試'+sid+'</a></td><td>主辦</td></tr>' for sid in ids)+"</table>"
                else:
                    base="https://event.culture.tw/mocweb/reg/CKSMH/"
                    url=lambda sid:base+"Detail.init.ctr?actId="+sid
                    list_url=base+"Query.list.ctr"
                    html="".join('<a href="'+url(sid)+'">活動測試'+sid+'</a>' for sid in ids)
                raw=html.encode()
                lp=provider+".html"
                (root/lp).write_bytes(raw)
                listing={"list_file":lp,"list_receipt":receipt(raw,list_url)}
                details={}
                for sid in ids:
                    body=("<h2>活動測試"+sid+"</h2><p>展出日期：2026/11/06 ~ 2026/11/09</p>").encode()
                    name=provider+"-"+sid+".html"
                    (root/name).write_bytes(body)
                    details[sid]={"detail_file":name,"receipt":receipt(body,url(sid))}
                return {"kind":provider.upper()+"_SEALED_ARCHIVE_INDEX_V1",
                        "lists":[listing],"details":details}
            t,c=seed("twtc"),seed("cksmh")
            manifest={"mode":"SEALED_OFFLINE_REPLAY_ONLY","sources":{
                "twtc":dict(t["lists"][0],details={}),
                "cksmh":dict(c["lists"][0],details={})}}
            first=commit_offline_candidate_lkg(replay_offline_sources(manifest,root),root)
            snap=load_offline_candidate_lkg(root,first["sha256"])
            self.assertEqual(first["pending_by_provider"],{"twtc":23,"cksmh":23})
            self.assertEqual(select_partition_pending(snap,20,"twtc"),ids[:20])
            self.assertEqual(select_partition_pending(snap,20,"cksmh"),ids[:20])
            # Same numeric IDs in two sources are independently tracked.
            plan=build_partition_archive_batch(snap,t,root,20)
            self.assertEqual(sorted(plan["sources"]["twtc"]["details"]),ids[:20])
            # A failed supplied DETAIL is counted, not accepted.
            bad=copy.deepcopy(plan)
            bad["sources"]["twtc"]["details"][ids[0]]["receipt"]["body_sha256"]="0"*64
            second=commit_offline_candidate_lkg(replay_offline_sources(bad,root),root,first["sha256"])
            snap=load_offline_candidate_lkg(root,second["sha256"])
            self.assertEqual(select_partition_pending(snap,20,"twtc"),ids[20:]+ids[:1])
            self.assertEqual(select_partition_pending(snap,20,"cksmh"),ids[:20])
            ledger=snap["partition_inventory"]["providers"]
            self.assertEqual(ledger["twtc"]["detail_attempts"][ids[0]]["count"],1)
            self.assertEqual(ledger["cksmh"]["detail_attempts"],{})
            # Exercise the fixed CLI in a fresh process, then resume the other source.
            index=root/"twtc-index.json"
            index.write_text(json.dumps(t),encoding="utf-8")
            command=[sys.executable,"-m","scripts.p30_offline_source_adapters",
                     "--archive-index",str(index),"--fixture-root",str(root),
                     "--candidate-root",str(root),"--expected-sha",second["sha256"]]
            run=json.loads(subprocess.check_output(command,text=True))
            third=run["candidate_commit"]
            self.assertEqual(third["pending_by_provider"]["twtc"],0)
            self.assertEqual(third["pending_by_provider"]["cksmh"],23)
            snap=load_offline_candidate_lkg(root,third["sha256"])
            self.assertEqual(len(snap["candidates"]),23)
            self.assertEqual(snap["partition_inventory"]["providers"]["twtc"]["detail_attempts"][ids[0]]["count"],2)
            cp=build_partition_archive_batch(snap,c,root,20)
            fourth=commit_offline_candidate_lkg(replay_offline_sources(cp,root),root,third["sha256"])
            snap=load_offline_candidate_lkg(root,fourth["sha256"])
            self.assertEqual(len(snap["candidates"]),43)
            self.assertEqual(select_partition_pending(snap,20,"cksmh"),ids[20:])
            self.assertEqual(select_partition_pending(snap,20,"twtc"),[])
            self.assertEqual(snap["accepted_fields"],0)
            self.assertEqual(snap["published"],0)
            rollback_offline_candidate_lkg(root,first["sha256"],fourth["sha256"])
            self.assertEqual(load_offline_candidate_lkg(root,first["sha256"])["candidates"],{})
            self.assertFalse((root/"docs/data.json").exists())

    def test_cksmh_shared_candidate_distinct_sessions_registration_and_identity(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg,
            rollback_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = "https://event.culture.tw/mocweb/reg/CKSMH/"
            list_url = base + "Query.list.ctr"
            stamp = "2026-11-26T12:00:00+08:00"
            ids = ["61021", "61024", "51331", "61004"]
            titles = ["講座測試", "新書分享測試", "常設展測試", "日期未公告測試"]
            def url(sid):
                return base+"Detail.init.ctr?actId="+sid
            def receipt(raw, source):
                return {"evidence_class":"SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url":source,"observed_at":stamp,
                        "body_sha256":hashlib.sha256(raw).hexdigest()}
            listing = "".join('<a href="Detail.init.ctr?actId='+sid+'">'+title+'</a>'
                              for sid,title in zip(ids,titles)).encode()
            (root/"cksmh-list.html").write_bytes(listing)
            entry={"list_file":"cksmh-list.html","list_receipt":receipt(listing,list_url),"details":{}}
            manifest={"mode":"SEALED_OFFLINE_REPLAY_ONLY","sources":{"cksmh":entry}}
            def put(sid,body):
                raw=body.encode()
                name=sid+".html"
                (root/name).write_bytes(raw)
                return {"detail_file":name,"receipt":receipt(raw,url(sid))}
            lecture=('<h2>講座測試</h2><h3>場次資料</h3>'
                '<div>場次: 2026/11/07 (六) 1400-1600</div>'
                '<p>報 名 期 間 2026/10/16 11:30 ~ 2026/11/07 16:00</p>'
                '<p>場 地 中正紀念堂1樓演藝廳</p>'
                '<div>場次: 2026/11/13 (五) 1400-1600</div>'
                '<p>報 名 期 間 2026/10/16 11:30 ~ 2026/11/13 16:00</p>'
                '<p>場 地 中正紀念堂1樓圖書室</p>'
                '<h3>活動內容介紹</h3><p>摘要</p>')
            entry["details"]={ids[0]:put(ids[0],lecture)}
            first=replay_offline_sources(manifest,root)
            self.assertEqual(len(first["listed_identities"]["cksmh"]),4)
            f=first["records"]["cksmh:61021"]["fields"]
            self.assertEqual(f["show_start"]["value"],"2026-11-07T14:00+08:00")
            self.assertEqual(len(f["sessions"]["value"]),2)
            self.assertEqual(f["registration_windows"]["value"][0]["start"],"2026-10-16T11:30")
            self.assertNotEqual(f["sessions"]["value"][0]["venue"],f["sessions"]["value"][1]["venue"])
            self.assertIsNone(f["venue"]["value"])
            a=commit_offline_candidate_lkg(first,root)
            entry["details"]={
                ids[1]:put(ids[1],'<h2>新書分享測試</h2><h3>場次資料</h3>'
                           '<p>場次: 2026/11/04 14:40 ~ 2026/11/04 16:00</p>'
                           '<p>報名期間 2026/10/01 10:00 ~ 2026/10/29 12:00</p>'),
                ids[2]:put(ids[2],'<h2>常設展測試</h2><h3>活動內容介紹</h3>2025/11/24 ~ 2030/11/24'),
                ids[3]:put(ids[3],'<h2>日期未公告測試</h2><h3>場次資料</h3>'
                           '<p>場次: 未公告 報名期間 2026/10/16 11:30 ~ 2026/11/07 16:00</p>')}
            b=commit_offline_candidate_lkg(replay_offline_sources(manifest,root),root,a["sha256"])
            saved=load_offline_candidate_lkg(root,b["sha256"])
            self.assertEqual(len(saved["candidates"]),4)
            self.assertEqual(saved["candidates"]["cksmh:61021"]["fields"]["show_start"]["value"],
                             "2026-11-07T14:00+08:00")
            for sid in ids[2:]:
                self.assertIsNone(saved["candidates"]["cksmh:"+sid]["held_fields"]["show_start"]["value"])
            self.assertEqual(saved["accepted_fields"],0)
            self.assertEqual(saved["published"],0)
            bad=put(ids[0],"<h2>其他活動</h2>")
            entry["details"]={ids[0]:bad}
            wrong=replay_offline_sources(manifest,root)
            self.assertEqual(wrong["holds"]["cksmh:61021"],"SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD")
            bad=put(ids[0],lecture)
            bad["receipt"]["source_url"]=url(ids[1])
            entry["details"]={ids[0]:bad}
            wrong=replay_offline_sources(manifest,root)
            self.assertEqual(wrong["holds"]["cksmh:61021"],"SOURCE_RECEIPT_PROVENANCE_HOLD")
            conflict=listing+('<a href="'+url(ids[0])+'">另一個名稱</a>').encode()
            (root/"cksmh-list.html").write_bytes(conflict)
            entry["list_receipt"]=receipt(conflict,list_url)
            entry["details"]={}
            held=replay_offline_sources(manifest,root)
            self.assertEqual(held["source_states"]["cksmh"],"HOLD_LIST")
            self.assertEqual(commit_offline_candidate_lkg(held,root,b["sha256"])["sha256"],b["sha256"])
            rollback_offline_candidate_lkg(root,a["sha256"],b["sha256"])
            self.assertEqual(len(load_offline_candidate_lkg(root,a["sha256"])["candidates"]),1)
            self.assertFalse((root/"docs/data.json").exists())

    def test_twtc_variable_list_batched_dates_and_sibling_retention(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stamp = "2026-11-25T20:00:00+08:00"
            base = "https://twtc.com.tw"
            list_url = base + "/exhibition?p=home"
            ids = [str(29418+i) for i in range(23)]
            def receipt(raw, url):
                return {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url": url, "observed_at": stamp,
                        "body_sha256": hashlib.sha256(raw).hexdigest()}
            def title(sid):
                return "展覽測試活動" + sid
            def url(sid):
                return base + "/exhibition_more.aspx?id=" + sid + "&p=home"
            def row(sid, period="11/06 ~ 11/09", suffix=""):
                return ('<tr><td>'+period+'</td><td><a href="'+url(sid)+'">'+
                        title(sid)+'</a>'+suffix+'</td><td>主辦</td></tr>')
            listing = ("<table>"+ "".join(row(sid, "延期未定" if sid==ids[-1]
                                            else "11/06 ~ 11/09") for sid in ids)+"</table>").encode()
            (root/"twtc.html").write_bytes(listing)
            entry = {"list_file":"twtc.html","list_receipt":receipt(listing,list_url),"details":{}}
            manifest = {"mode":"SEALED_OFFLINE_REPLAY_ONLY","sources":{"twtc":entry}}
            def detail(sid, period="2026/11/06 ~ 2026/11/09"):
                raw = ("<h2>"+title(sid)+"</h2><p>展出日期："+period+"</p>").encode()
                name = sid+".html"
                (root/name).write_bytes(raw)
                return {"detail_file":name,"receipt":receipt(raw,url(sid))}
            entry["details"] = {sid:detail(sid) for sid in ids[:20]}
            first = replay_offline_sources(manifest,root)
            self.assertEqual(len(first["listed_identities"]["twtc"]),23)
            self.assertEqual(len(first["records"]),20)
            self.assertEqual(first["records"]["twtc:"+ids[0]]["fields"]["activity_period"]["value"],
                             ["2026-11-06","2026-11-09"])
            self.assertIsNone(first["records"]["twtc:"+ids[0]]["fields"]["show_start"]["value"])
            a = commit_offline_candidate_lkg(first, root)
            entry["details"] = {sid:detail(sid) for sid in ids[20:]}
            entry["details"][ids[20]] = detail(ids[20],"2026/11/07 ~ 2026/11/09")
            b = commit_offline_candidate_lkg(replay_offline_sources(manifest,root), root,a["sha256"])
            saved = load_offline_candidate_lkg(root,b["sha256"])
            self.assertEqual(len(saved["candidates"]),23)
            self.assertEqual(saved["candidates"]["twtc:"+ids[0]]["fields"]["activity_period"]["role"],
                             "EXHIBITION_PERIOD")
            self.assertEqual(saved["candidates"]["twtc:"+ids[20]]["held_fields"]["activity_period"]["hold_reason"],
                             "SOURCE_TWTC_LIST_DETAIL_PERIOD_CONFLICT_HOLD")
            self.assertEqual(saved["candidates"]["twtc:"+ids[-1]]["held_fields"]["activity_period"]["hold_reason"],
                             "SOURCE_TWTC_POSTPONED_HOLD")
            self.assertEqual(saved["accepted_fields"],0)
            self.assertEqual(saved["published"],0)
            conflict = ("<table>"+row(ids[0],suffix='<a href="'+url(ids[1])+'">詳情</a>')+"</table>").encode()
            (root/"twtc.html").write_bytes(conflict)
            entry["list_receipt"] = receipt(conflict,list_url)
            entry["details"] = {}
            hold = replay_offline_sources(manifest,root)
            self.assertEqual(hold["source_states"]["twtc"],"HOLD_LIST")
            self.assertEqual(commit_offline_candidate_lkg(hold,root,b["sha256"])["sha256"],b["sha256"])
            self.assertFalse((root/"docs/data.json").exists())

    def test_partition_archive_index_fixed_batch_cli_and_fail_closed(self):
        from scripts.p30_offline_source_adapters import (
            build_partition_archive_batch, load_offline_candidate_lkg,
            commit_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = "https://www.accupass.com/"
            ids = ["id%02d" % i for i in range(26)]
            def receipt(raw, url):
                return {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url": url, "observed_at": "2026-11-25T12:00:00+08:00",
                        "body_sha256": hashlib.sha256(raw).hexdigest()}
            def listing(name, area, group):
                raw = "".join('<a href="/event/%s"><h3>%s</h3></a>' %
                              (sid, sid) for sid in group).encode()
                (root / name).write_bytes(raw)
                return {"list_file": name,
                        "list_receipt": receipt(raw, base + "?area=" + area)}
            north = listing("north.html", "north", ids[:13])
            south = listing("south.html", "south", ids[13:])
            archive = {"kind": "ACCUPASS_SEALED_ARCHIVE_INDEX_V1",
                       "lists": [north, south], "details": {}}
            for sid in ids:
                raw = ("<h1>" + sid + "</h1>").encode()
                filename = sid + ".html"
                (root / filename).write_bytes(raw)
                archive["details"][sid] = {"detail_file": filename,
                    "receipt": receipt(raw, base + "event/" + sid)}
            dest = root / "isolated"
            discovery = {"mode": "SEALED_OFFLINE_REPLAY_ONLY", "sources": {
                "accupass": {"lists": [north, south], "details": {}}}}
            first = commit_offline_candidate_lkg(
                replay_offline_sources(discovery, root), dest)
            snapshot = load_offline_candidate_lkg(dest, first["sha256"])
            manifest = build_partition_archive_batch(snapshot, archive, root)
            self.assertEqual(list(manifest["sources"]["accupass"]["details"]), ids[:20])
            self.assertEqual(manifest["sources"]["accupass"]["lists"], [north, south])
            self.assertEqual(load_offline_candidate_lkg(dest, first["sha256"]), snapshot)
            bad = copy.deepcopy(archive)
            del bad["details"][ids[0]]
            with self.assertRaisesRegex(ValueError, "SOURCE_ARCHIVE_DETAIL_MISSING_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["details"][ids[0]]["detail_file"] = "../outside.html"
            with self.assertRaisesRegex(ValueError, "SOURCE_FIXTURE_PATH_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["details"][ids[0]]["receipt"]["body_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "SOURCE_RECEIPT_PROVENANCE_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["details"][ids[0]]["receipt"]["source_url"] = base + "event/" + ids[1]
            with self.assertRaisesRegex(ValueError, "SOURCE_RECEIPT_PROVENANCE_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["lists"] = [south]
            with self.assertRaisesRegex(ValueError, "SOURCE_ARCHIVE_LIST_MISSING_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["lists"][0]["list_receipt"]["observed_at"] = "2026-11-25T13:00:00+08:00"
            with self.assertRaisesRegex(ValueError, "SOURCE_ARCHIVE_PAGE_NOT_IN_LEDGER_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            bad = copy.deepcopy(archive)
            bad["lists"].append(north)
            with self.assertRaisesRegex(ValueError, "SOURCE_ARCHIVE_DUPLICATE_PAGE_URL_HOLD"):
                build_partition_archive_batch(snapshot, bad, root)
            self.assertEqual(load_offline_candidate_lkg(dest, first["sha256"]), snapshot)

            # The reusable archive index drives two separate CLI processes,
            # with no manual manifest reconstruction and exact CAS readback.
            index = root / "archive.json"
            index.write_text(json.dumps(archive), encoding="utf-8")
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--archive-index", str(index), "--fixture-root", str(root),
                   "--candidate-root", str(dest), "--expected-sha"]
            second_report = json.loads(subprocess.check_output(
                cmd + [first["sha256"]], text=True))
            second = second_report["candidate_commit"]
            self.assertEqual(second_report["archive_batch"]["event_ids"], ids[:20])
            self.assertEqual(second["pending_details"], 6)
            stale = subprocess.run(cmd + [first["sha256"]], capture_output=True, text=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("SOURCE_CANDIDATE_READ_CAS_HOLD", stale.stderr)
            third_report = json.loads(subprocess.check_output(
                cmd + [second["sha256"]], text=True))
            third = third_report["candidate_commit"]
            self.assertEqual(third_report["archive_batch"]["event_ids"], ids[20:])
            self.assertEqual(third["pending_details"], 0)
            finished = load_offline_candidate_lkg(dest, third["sha256"])
            self.assertEqual(len(finished["candidates"]), 26)
            self.assertTrue(all(x["count"] == 1 for x in
                                finished["partition_inventory"]["detail_attempts"].values()))
            self.assertEqual(finished["accepted_fields"], 0)
            self.assertEqual(finished["published"], 0)
            with self.assertRaisesRegex(ValueError, "SOURCE_ARCHIVE_NO_PENDING_HOLD"):
                build_partition_archive_batch(finished, archive, root)
            self.assertFalse((dest / "docs" / "data.json").exists())

    def test_partition_failed_batch_does_not_starve_unattempted_ids(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg,
            rollback_offline_candidate_lkg, select_partition_pending)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = "https://www.accupass.com/"
            ids = ["id%02d" % i for i in range(26)]
            raw = "".join('<a href="/event/%s"><h3>%s</h3></a>' %
                          (sid, sid) for sid in ids).encode()
            (root / "north.html").write_bytes(raw)
            def receipt(body, url):
                return {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url": url, "observed_at": "2026-11-25T08:00:00+08:00",
                        "body_sha256": hashlib.sha256(body).hexdigest()}
            entry = {"list_file": "north.html",
                     "list_receipt": receipt(raw, base + "?area=north"), "details": {}}
            manifest = {"mode": "SEALED_OFFLINE_REPLAY_ONLY",
                        "sources": {"accupass": entry}}
            def commit(expected=None):
                return commit_offline_candidate_lkg(
                    replay_offline_sources(manifest, root), root, expected)
            def fail(batch):
                entry["details"] = {}
                for sid in batch:
                    body = ("<h1>" + sid + "</h1>").encode()
                    (root / (sid + ".html")).write_bytes(body)
                    item = receipt(body, base + "event/" + sid)
                    item["body_sha256"] = "0" * 64
                    entry["details"][sid] = {"detail_file": sid + ".html", "receipt": item}
            first = commit()
            self.assertEqual(first["next_detail_ids"], ids[:20])
            fail(ids[:20])
            second = commit(first["sha256"])
            saved = load_offline_candidate_lkg(root, second["sha256"])
            self.assertEqual(second["pending_details"], 26)
            self.assertEqual(second["next_detail_ids"][:6], ids[20:])
            self.assertEqual(select_partition_pending(saved, 6), ids[20:])
            attempts = saved["partition_inventory"]["detail_attempts"]
            self.assertEqual(set(attempts), set(ids[:20]))
            self.assertEqual(attempts[ids[0]], {"count": 1,
                "last_outcome": "SOURCE_RECEIPT_PROVENANCE_HOLD"})
            # Discovery-only replays do not manufacture attempts.
            entry["details"] = {}
            self.assertEqual(commit(second["sha256"])["sha256"], second["sha256"])
            fail(ids[20:])
            third = commit(second["sha256"])
            self.assertEqual(third["next_detail_ids"], ids[:20])
            fail(ids[:20])
            fourth = commit(third["sha256"])
            self.assertEqual(fourth["next_detail_ids"][:6], ids[20:])
            snap = load_offline_candidate_lkg(root, fourth["sha256"])
            self.assertEqual(snap["partition_inventory"]["detail_attempts"][ids[0]]["count"], 2)
            # Recovery marks the explicit successful replay, not field acceptance.
            sid = ids[20]
            body = ("<h1>" + sid + "</h1>").encode()
            entry["details"] = {sid: {"detail_file": sid + ".html",
                "receipt": receipt(body, base + "event/" + sid)}}
            recovered = commit(fourth["sha256"])
            current = load_offline_candidate_lkg(root, recovered["sha256"])
            self.assertEqual(recovered["pending_details"], 25)
            self.assertEqual(current["partition_inventory"]["detail_attempts"][sid],
                             {"count": 2, "last_outcome": "DETAIL_REVIEW_ONLY"})
            self.assertNotIn(sid, recovered["next_detail_ids"])
            self.assertEqual(current["accepted_fields"], 0)
            forged = copy.deepcopy(current)
            forged["partition_inventory"]["detail_attempts"][ids[0]]["count"] = -1
            with self.assertRaisesRegex(ValueError, "SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD"):
                select_partition_pending(forged)
            forged = replay_offline_sources(manifest, root)
            forged["partition_inventory"]["accupass"]["detail_attempt_ids"] = []
            with self.assertRaisesRegex(ValueError, "SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD"):
                commit_offline_candidate_lkg(forged, root, recovered["sha256"])
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_CAS_HOLD"):
                commit(fourth["sha256"])
            rollback_offline_candidate_lkg(root, second["sha256"], recovered["sha256"])
            self.assertEqual(load_offline_candidate_lkg(root, second["sha256"]), saved)
            # A legacy snapshot without attempt metadata still validates.
            legacy = copy.deepcopy(saved)
            del legacy["partition_inventory"]["detail_attempts"]
            legacy["partition_inventory"]["detail_backlog"] = sorted(ids)
            self.assertEqual(select_partition_pending(legacy), ids[:20])
            self.assertFalse((root / "docs" / "data.json").exists())

    def test_accupass_partition_backlog_persists_across_cli_batches_and_restart(self):
        from scripts.p30_offline_source_adapters import (
            load_offline_candidate_lkg, rollback_offline_candidate_lkg,
            select_partition_pending, commit_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = "https://www.accupass.com/"
            stamp = "2026-11-24T10:00:00+08:00"
            def receipt(raw, url):
                return {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                        "source_url": url, "observed_at": stamp,
                        "body_sha256": hashlib.sha256(raw).hexdigest()}
            ids = ["id%02d" % i for i in range(26)]
            raw = "".join('<a href="/event/%s"><h3>%s</h3></a>' %
                          (sid, sid) for sid in ids).encode()
            (root / "north.html").write_bytes(raw)
            entry = {"list_file": "north.html",
                     "list_receipt": receipt(raw, base + "?area=north"),
                     "details": {}}
            manifest = {"mode": "SEALED_OFFLINE_REPLAY_ONLY",
                        "sources": {"accupass": entry}}
            mf = root / "manifest.json"
            dest = root / "isolated"
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--manifest", str(mf), "--fixture-root", str(root),
                   "--candidate-root", str(dest)]
            def run(expected=None):
                mf.write_text(json.dumps(manifest), encoding="utf-8")
                extra = [] if expected is None else ["--expected-sha", expected]
                return json.loads(subprocess.check_output(cmd + extra, text=True))[
                    "candidate_commit"]
            def fill(batch):
                entry["details"] = {}
                for sid in batch:
                    body = ("<h1>" + sid + "</h1>").encode()
                    filename = sid + ".html"
                    (root / filename).write_bytes(body)
                    entry["details"][sid] = {"detail_file": filename,
                        "receipt": receipt(body, base + "event/" + sid)}
            first = run()
            self.assertEqual(first["pending_details"], 26)
            initial = load_offline_candidate_lkg(dest, first["sha256"])
            self.assertEqual(initial["candidates"], {})
            self.assertEqual(select_partition_pending(initial), ids[:20])
            fill(first["next_detail_ids"])
            second = run(first["sha256"])
            self.assertEqual(second["pending_details"], 6)
            self.assertEqual(second["next_detail_ids"], ids[20:])
            middle = load_offline_candidate_lkg(dest, second["sha256"])
            self.assertEqual(len(middle["candidates"]), 20)
            fill(second["next_detail_ids"])
            third = run(second["sha256"])
            self.assertEqual(third["pending_details"], 0)
            finished = load_offline_candidate_lkg(dest, third["sha256"])
            self.assertEqual(len(finished["candidates"]), 26)
            self.assertEqual(finished["partition_inventory"]["items"][ids[0]]["status"],
                             "DETAIL_REVIEW_ONLY")
            self.assertEqual(finished["candidates"]["accupass:" + ids[0]],
                             middle["candidates"]["accupass:" + ids[0]])
            # An identical archived LIST with no newly supplied detail is
            # idempotent. An explicitly failed DETAIL is not equivalent.
            entry["details"] = {}
            self.assertEqual(run(third["sha256"])["sha256"], third["sha256"])
            fill([ids[0]])
            entry["details"][ids[0]]["receipt"]["body_sha256"] = "0" * 64
            failed = run(third["sha256"])
            self.assertEqual(failed["next_detail_ids"], [ids[0]])
            # A different partition adds an ID without losing older pending work.
            other = b'<a href="/event/south"><h3>South</h3></a>'
            (root / "south.html").write_bytes(other)
            manifest["sources"]["accupass"] = {
                "list_file": "south.html",
                "list_receipt": receipt(other, base + "?area=south"), "details": {}}
            fifth = run(failed["sha256"])
            self.assertEqual(fifth["next_detail_ids"], ["south", ids[0]])
            saved = load_offline_candidate_lkg(dest, fifth["sha256"])
            self.assertEqual(len(saved["partition_inventory"]["items"]), 27)
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_CAS_HOLD"):
                commit_offline_candidate_lkg(replay_offline_sources(manifest, root),
                                             dest, third["sha256"])
            forged = copy.deepcopy(saved)
            forged["partition_inventory"]["detail_backlog"] = []
            with self.assertRaisesRegex(ValueError, "SOURCE_PARTITION_LEDGER_SCHEMA_HOLD"):
                select_partition_pending(forged)
            rollback_offline_candidate_lkg(dest, second["sha256"], fifth["sha256"])
            self.assertEqual(load_offline_candidate_lkg(dest, second["sha256"]), middle)
            self.assertFalse((dest / "docs" / "data.json").exists())

    def test_accupass_partition_union_backlog_and_non_destructive_cas(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            entry = fixture["sources"]["accupass"]
            template = entry["list_receipt"]
            base = "https://www.accupass.com/"
            def listing(name, url, raw):
                (root / name).write_bytes(raw)
                return {"list_file": name, "list_receipt": {
                    **template, "source_url": url,
                    "body_sha256": hashlib.sha256(raw).hexdigest()}}
            north = listing("north.html", base + "?area=north",
                            (root / entry["list_file"]).read_bytes())
            # The identical event appears in several regions/categories.
            # Only the second page carries this particular observed UTM edge.
            edge = base + "event/abc123?utm_source=web"
            title = "已封存同一活動 ID 測試 accupass"
            south = listing("south.html", base + "?area=south",
                            ('<a href="' + edge + '"><h3>' + title +
                             '</h3></a>' + ''.join(
                                 '<a href="/event/s%d"><h3>South %d</h3></a>' % (i, i)
                                 for i in range(25))).encode())
            broken = listing("center.html", base + "?area=center",
                             b'<a href="/event/center"><h3>Center</h3></a>')
            broken["list_receipt"]["body_sha256"] = "0" * 64
            detail = copy.deepcopy(entry["details"]["abc123"])
            detail["receipt"]["source_url"] = edge
            manifest = {"mode": fixture["mode"], "sources": {"accupass": {
                "lists": [north, south, broken], "details": {"abc123": detail}}}}
            report = replay_offline_sources(manifest, root)
            inv = report["partition_inventory"]["accupass"]
            self.assertEqual(report["source_states"]["accupass"], "REVIEW_PARTITION_ONLY")
            self.assertEqual(inv["coverage"], "PARTIAL_NOT_PROVIDER_COMPLETE")
            self.assertEqual(len(inv["event_ids"]), 26)
            self.assertEqual(len(inv["detail_backlog"]), 25)
            self.assertEqual(len(inv["pages"]), 2)
            self.assertEqual(inv["failed_pages"]["2"], "SOURCE_RECEIPT_PROVENANCE_HOLD")
            self.assertEqual(set(report["records"]), {"accupass:abc123"})
            evidence = report["records"]["accupass:abc123"]["source_evidence"]
            self.assertEqual(evidence["list_url"], base + "?area=south")
            self.assertEqual(evidence["list_body_sha256"], south["list_receipt"]["body_sha256"])
            self.assertEqual(evidence["list_link_urls"], [edge])
            first = commit_offline_candidate_lkg(report, root)
            baseline = load_offline_candidate_lkg(root, first["sha256"])

            # A later category-only observation must not erase an event
            # outside that category. A new ID is independently admitted.
            category = listing("learning.html", base + "?area=north&channel=1",
                               b'<a href="/event/new_id"><h3>New event</h3></a>')
            body = b'<h1>New event</h1>'
            (root / "new.html").write_bytes(body)
            new_detail = {"detail_file": "new.html", "receipt": {
                **template, "source_url": base + "event/new_id",
                "body_sha256": hashlib.sha256(body).hexdigest()}}
            partial = {"mode": fixture["mode"], "sources": {"accupass": {
                **category, "details": {"new_id": new_detail}}}}
            next_report = replay_offline_sources(partial, root)
            second = commit_offline_candidate_lkg(next_report, root, first["sha256"])
            stored = load_offline_candidate_lkg(root, second["sha256"])
            self.assertEqual(set(stored["candidates"]), {"accupass:abc123", "accupass:new_id"})
            self.assertEqual(stored["candidates"]["accupass:abc123"],
                             baseline["candidates"]["accupass:abc123"])

            # No arbitrary query or duplicate partition URL; conflicting
            # titles across pages cannot be silently overwritten.
            invalid = copy.deepcopy(manifest)
            invalid["sources"]["accupass"]["lists"] = [north, north]
            denied = replay_offline_sources(invalid, root)
            self.assertEqual(denied["holds"]["accupass"], "SOURCE_PARTITION_DUPLICATE_URL_HOLD")
            conflict = listing("conflict.html", base + "?area=north&channel=2",
                               b'<a href="/event/abc123"><h3>Different title</h3></a>')
            invalid["sources"]["accupass"]["lists"] = [north, conflict]
            denied = replay_offline_sources(invalid, root)
            self.assertEqual(denied["holds"]["accupass"], "SOURCE_LIST_DUPLICATE_IDENTITY_HOLD")
            invalid["sources"]["accupass"]["lists"] = [
                listing("unknown.html", base + "?area=north&page=2",
                        b'<a href="/event/abc123"><h3>Unknown query</h3></a>')]
            denied = replay_offline_sources(invalid, root)
            self.assertEqual(denied["partition_inventory"]["accupass"]["failed_pages"]["0"],
                             "SOURCE_RECEIPT_PROVENANCE_HOLD")
            self.assertEqual(denied["records"], {})
            self.assertEqual(load_offline_candidate_lkg(root, second["sha256"]), stored)
            self.assertFalse((root / "docs" / "data.json").exists())

    def test_independent_provider_cli_candidate_cas_without_synthetic_sibling(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            single = copy.deepcopy(fixture)
            del single["sources"]["kktix"]
            report = replay_offline_sources(single, root)
            self.assertEqual(report["source_states"]["kktix"], "NOT_ATTEMPTED")
            self.assertEqual(report["listed_identities"]["kktix"], [])
            self.assertNotIn("kktix", report["holds"])
            self.assertEqual(report["counts"]["sources"], 1)
            self.assertEqual(set(report["records"]), {"accupass:abc123"})
            for sources in ({}, {"unknown": single["sources"]["accupass"]}):
                with self.assertRaisesRegex(ValueError, "SOURCE_DUAL_ADAPTER_MANIFEST_HOLD"):
                    replay_offline_sources(dict(single, sources=sources), root)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(single), encoding="utf-8")
            dest = root / "isolated"
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--manifest", str(manifest), "--fixture-root", str(root),
                   "--candidate-root", str(dest)]
            created = json.loads(subprocess.check_output(cmd, text=True))
            first = created["candidate_commit"]["sha256"]
            stored = load_offline_candidate_lkg(dest, first)
            self.assertEqual(set(stored["candidates"]), {"accupass:abc123"})
            sibling = copy.deepcopy(fixture)
            del sibling["sources"]["accupass"]
            manifest.write_text(json.dumps(sibling), encoding="utf-8")
            advanced = json.loads(subprocess.check_output(
                cmd + ["--expected-sha", first], text=True))
            second = advanced["candidate_commit"]["sha256"]
            updated = load_offline_candidate_lkg(dest, second)
            self.assertEqual(set(updated["candidates"]), {"accupass:abc123", "kktix:abc123"})
            self.assertEqual(updated["candidates"]["accupass:abc123"],
                             stored["candidates"]["accupass:abc123"])
            stale = subprocess.run(cmd + ["--expected-sha", first], capture_output=True, text=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("SOURCE_CANDIDATE_CAS_HOLD", stale.stderr)
            self.assertEqual(load_offline_candidate_lkg(dest, second), updated)
            forged = copy.deepcopy(report)
            forged["source_states"]["accupass"] = "NOT_ATTEMPTED"
            forged["listed_identities"]["accupass"] = []
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_IDENTITY_HOLD"):
                commit_offline_candidate_lkg(forged, dest, second)
            forged["source_states"]["accupass"] = "FORGED"
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_AUTHORITY_HOLD"):
                commit_offline_candidate_lkg(forged, dest, second)
            self.assertEqual(load_offline_candidate_lkg(dest, second), updated)
            self.assertEqual((advanced["new_official_get"], advanced["accepted_fields"],
                              advanced["published"]), (0, 0, 0))
            self.assertFalse((dest / "docs" / "data.json").exists())

    def test_accupass_observed_search_url_and_canonical_candidate_lineage(self):
        # Reuse the historical #236 exact UTM contract; fixture is NOT
        # official raw evidence. This tests the cross-branch integration.
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["accupass"]
            canonical = "https://www.accupass.com/event/abc123"
            query = "?utm_campaign=accu_e_&utm_medium=search_result_&utm_source=web"
            original = (root / entry["list_file"]).read_bytes()
            def seal(suffix, observed_url):
                body = original.replace(b'/event/abc123"', ("/event/abc123" + suffix + '"').encode())
                (root / entry["list_file"]).write_bytes(body)
                entry["list_receipt"]["body_sha256"] = hashlib.sha256(body).hexdigest()
                entry["list_receipt"]["source_url"] = "https://www.accupass.com/search"
                entry["details"]["abc123"]["receipt"]["source_url"] = observed_url
                return replay_offline_sources(manifest, root)
            report = seal(query, canonical + query)
            row = report["records"]["accupass:abc123"]
            self.assertEqual(row["detail_source_url"], canonical)
            self.assertEqual(row["source_evidence"]["detail_observed_url"], canonical + query)
            self.assertEqual(row["source_evidence"]["list_link_urls"], [canonical + query])
            self.assertEqual(row["source_evidence"]["list_url"], "https://www.accupass.com/search")
            self.assertEqual(row["source_evidence"]["list_body_sha256"],
                             entry["list_receipt"]["body_sha256"])
            saved = commit_offline_candidate_lkg(report, root)
            candidate = load_offline_candidate_lkg(root, saved["sha256"])["candidates"]["accupass:abc123"]
            self.assertEqual(candidate["source_evidence"], row["source_evidence"])
            self.assertEqual(candidate["detail_source_url"], canonical)
            self.assertEqual((report["new_official_get"], report["accepted_fields"],
                              report["published"]), (0, 0, 0))
            # A canonical request and a LIST-discovery URL are distinct.
            self.assertIn("accupass:abc123", seal(query, canonical)["records"])
            for suffix in ("?utm_source=other", "?utm_source=web&utm_source=web",
                           "?session=abc", "?utm_other=web", "#fragment"):
                rejected = seal(suffix, canonical + suffix)
                self.assertNotIn("accupass:abc123", rejected["records"])
                self.assertIn("kktix:abc123", rejected["records"])
            mismatched = seal(query, canonical + "?utm_source=web")
            self.assertEqual(mismatched["holds"]["accupass:abc123"],
                             "SOURCE_RECEIPT_PROVENANCE_HOLD")
            forged = copy.deepcopy(report)
            forged["records"]["accupass:abc123"]["source_evidence"]["detail_observed_url"] = (
                "https://www.accupass.com/event/other")
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_SOURCE_EVIDENCE_HOLD"):
                commit_offline_candidate_lkg(forged, root, saved["sha256"])

    def test_list_card_conflicting_title_assertions_hold_provider_only(self):
        # Source LIST identity is not trustworthy when the same anchor
        # advertises conflicting visible and attribute titles. Keep the
        # healthy sibling; never infer or publish a disputed event.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            baseline = replay_offline_sources(manifest, root)
            self.assertEqual(len(baseline["records"]), 2)
            for provider in ("kktix", "accupass"):
                entry = manifest["sources"][provider]
                original = (root / entry["list_file"]).read_bytes()
                title = ("已封存同一活動 ID 測試 " + provider)
                if provider == "kktix":
                    changed = original.replace(
                        ('title="' + title + '"').encode(),
                        b'title="CONFLICTING LIST TITLE"')
                else:
                    changed = original.replace(
                        b'<h3>', b'title="CONFLICTING LIST TITLE"><h3>', 1)
                    # Ensure the new title attribute is inside the anchor.
                    changed = changed.replace(
                        b'<a href="/event/abc123">title="CONFLICTING LIST TITLE">',
                        b'<a href="/event/abc123" title="CONFLICTING LIST TITLE">')
                self.assertNotEqual(changed, original)
                (root / entry["list_file"]).write_bytes(changed)
                entry["list_receipt"]["body_sha256"] = hashlib.sha256(changed).hexdigest()
                report = replay_offline_sources(manifest, root)
                self.assertEqual(report["source_states"][provider], "HOLD_LIST")
                self.assertEqual(report["holds"][provider],
                                 "SOURCE_LIST_CARD_TITLE_CONFLICT_HOLD")
                self.assertNotIn(provider + ":abc123", report["records"])
                other = "accupass" if provider == "kktix" else "kktix"
                self.assertIn(other + ":abc123", report["records"])
                self.assertEqual((report["new_official_get"], report["accepted_fields"],
                                  report["published"]), (0, 0, 0))
                (root / entry["list_file"]).write_bytes(original)
                entry["list_receipt"]["body_sha256"] = hashlib.sha256(original).hexdigest()
            self.assertEqual(len(replay_offline_sources(manifest, root)["records"]), 2)

    def test_jsonld_same_id_title_fallback_without_h1(self):
        # Archived JS-rendered DETAIL may have no H1. A unique same-ID Event
        # assertion can establish title identity, but never a mismatched,
        # duplicate, or cross-provider identity.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["kktix"]["details"]["abc123"]
            title = "已封存同一活動 ID 測試 kktix"
            event = {"@type": "Event", "url": "https://kktix.com/events/abc123",
                     "name": title, "startDate": "2026-12-01T19:30:00+08:00",
                     "location": {"@type": "Place", "name": "離線場館"}}
            def replay(objects):
                raw = ("<article><div id='app'></div><script type='application/ld+json'>" +
                       json.dumps({"@graph": objects}, ensure_ascii=False) +
                       "</script></article>").encode()
                (root / entry["detail_file"]).write_bytes(raw)
                entry["receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
                return replay_offline_sources(manifest, root)
            accepted = replay([event])
            self.assertEqual(accepted["records"]["kktix:abc123"]["fields"]["title"]["decision"], "REVIEW")
            self.assertEqual(accepted["records"]["kktix:abc123"]["fields"]["venue"]["value"], "離線場館")
            self.assertEqual(accepted["records"]["accupass:abc123"]["fields"]["title"]["decision"], "REVIEW")
            self.assertEqual((accepted["new_official_get"], accepted["accepted_fields"],
                              accepted["published"]), (0, 0, 0))
            for invalid in ([dict(event, name="錯誤標題")],
                            [dict(event, url="https://kktix.com/events/other")],
                            [event, dict(event)],
                            [dict(event, url="https://www.accupass.com/event/abc123")],
                            []):
                degraded = replay(invalid)
                self.assertNotIn("kktix:abc123", degraded["records"])
                self.assertIn("kktix:abc123", degraded["holds"])
                self.assertIn("accupass:abc123", degraded["records"])

    def test_structured_same_event_show_and_venue_review_and_candidate_restart(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["kktix"]["details"]["abc123"]
            title = "已封存同一活動 ID 測試 kktix"
            event = {"@context": "https://schema.org", "@type": "Event",
                     "url": "https://kktix.com/events/abc123", "name": title,
                     "startDate": "2026-12-01T19:30:00+08:00",
                     "location": {"@type": "Place", "name": "測試展演廳"}}
            def seal(obj):
                raw = ("<article><h1>" + title + "</h1><script type='application/ld+json'>" +
                       json.dumps(obj, ensure_ascii=False) + "</script></article>").encode()
                (root / entry["detail_file"]).write_bytes(raw)
                entry["receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
            seal(event)
            report = replay_offline_sources(manifest, root)
            fields = report["records"]["kktix:abc123"]["fields"]
            self.assertEqual(fields["show_start"]["value"], event["startDate"])
            self.assertEqual(fields["venue"]["value"], "測試展演廳")
            self.assertEqual(fields["price"]["decision"], "HOLD")
            self.assertEqual(fields["show_start"]["decision"], "REVIEW")
            committed = commit_offline_candidate_lkg(report, root)
            saved = load_offline_candidate_lkg(root, committed["sha256"])
            self.assertEqual(saved["candidates"]["kktix:abc123"]["fields"]["venue"]["value"], "測試展演廳")
            self.assertEqual(saved["candidates"]["kktix:abc123"]["fields"]["show_start"]["decision"], "REVIEW_ONLY_NOT_ACCEPTED")
            self.assertEqual((report["new_official_get"], report["accepted_fields"], report["published"]), (0, 0, 0))
            for invalid in (
                dict(event, url="https://kktix.com/events/other"),
                dict(event, startDate="2026-12-01T19:30:00"),
                {key: value for key, value in event.items() if key != "startDate"},
                dict(event, startDate="not-a-date"),
                dict(event, name="Other event"),
            ):
                seal(invalid)
                degraded = replay_offline_sources(manifest, root)["records"]["kktix:abc123"]["fields"]
                self.assertEqual(degraded["show_start"]["decision"], "HOLD")
                self.assertEqual(degraded["venue"]["decision"], "HOLD")
            # A valid event start with no venue keeps only the independently
            # evidenced show time in REVIEW, never invents a venue.
            seal({key: value for key, value in event.items() if key != "location"})
            partial_fields = replay_offline_sources(manifest, root)["records"]["kktix:abc123"]["fields"]
            self.assertEqual(partial_fields["show_start"]["decision"], "REVIEW")
            self.assertEqual(partial_fields["venue"]["decision"], "HOLD")
            seal(event)
            raw = (root / entry["detail_file"]).read_text()
            raw = raw.replace("</article>", "<script type='application/ld+json'>" +
                              json.dumps(event, ensure_ascii=False) + "</script></article>")
            (root / entry["detail_file"]).write_text(raw)
            entry["receipt"]["body_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
            ambiguous = replay_offline_sources(manifest, root)["records"]["kktix:abc123"]["fields"]
            self.assertEqual(ambiguous["show_start"]["decision"], "HOLD")
            self.assertEqual(ambiguous["venue"]["decision"], "HOLD")

    def test_jsonld_graph_same_id_and_duplicate_fail_closed(self):
        # Realistic schema.org @graph is parsed without trusting unrelated
        # Event nodes or accepting duplicate same-ID event assertions.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["kktix"]["details"]["abc123"]
            title = "已封存同一活動 ID 測試 kktix"
            event = {"@type": ["Thing", "Event"],
                     "url": "https://kktix.com/events/abc123",
                     "name": title, "startDate": "2026-12-01T19:30:00+08:00",
                     "location": {"@type": "Place", "name": "圖譜展演廳"}}
            unrelated = dict(event, url="https://kktix.com/events/unrelated")
            def replay(graph):
                raw = ("<article><h1>" + title +
                       "</h1><script type='application/ld+json'>" +
                       json.dumps({"@context": "https://schema.org",
                                   "@graph": graph}, ensure_ascii=False) +
                       "</script></article>").encode()
                (root / entry["detail_file"]).write_bytes(raw)
                entry["receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
                return replay_offline_sources(manifest, root)
            report = replay([unrelated, event])
            fields = report["records"]["kktix:abc123"]["fields"]
            self.assertEqual(fields["show_start"]["decision"], "REVIEW")
            self.assertEqual(fields["venue"]["value"], "圖譜展演廳")
            self.assertEqual(report["accepted_fields"], 0)
            self.assertEqual(report["published"], 0)
            duplicate = replay([event, dict(event)])
            self.assertEqual(duplicate["records"]["kktix:abc123"]["fields"]["show_start"]["decision"], "HOLD")
            self.assertEqual(duplicate["records"]["kktix:abc123"]["fields"]["venue"]["decision"], "HOLD")
            wrong = replay([unrelated])
            self.assertEqual(wrong["records"]["kktix:abc123"]["fields"]["show_start"]["decision"], "HOLD")
            self.assertEqual(wrong["records"]["kktix:abc123"]["fields"]["venue"]["decision"], "HOLD")
            self.assertEqual(set(wrong["records"]), {"kktix:abc123", "accupass:abc123"})

    def test_jsonld_graph_local_place_reference_review_and_ambiguous_hold(self):
        # Real JSON-LD @graph Event.location often refers to a separate Place.
        # Only an unambiguous local graph reference may supply venue evidence.
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["kktix"]["details"]["abc123"]
            title = "已封存同一活動 ID 測試 kktix"
            event = {"@type": "Event", "url": "https://kktix.com/events/abc123",
                     "name": title, "startDate": "2026-12-01T19:30:00+08:00",
                     "location": {"@id": "#venue"}}
            place = {"@id": "#venue", "@type": "Place", "name": "獨立圖譜場館"}
            def replay(nodes):
                raw = ("<article><h1>" + title +
                       "</h1><script type='application/ld+json'>" +
                       json.dumps({"@context": "https://schema.org",
                                   "@graph": nodes}, ensure_ascii=False) +
                       "</script></article>").encode()
                (root / entry["detail_file"]).write_bytes(raw)
                entry["receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
                return replay_offline_sources(manifest, root)
            report = replay([event, place])
            fields = report["records"]["kktix:abc123"]["fields"]
            self.assertEqual(fields["venue"]["value"], "獨立圖譜場館")
            self.assertEqual(fields["show_start"]["decision"], "REVIEW")
            saved = commit_offline_candidate_lkg(report, root)
            snap = load_offline_candidate_lkg(root, saved["sha256"])
            self.assertEqual(snap["candidates"]["kktix:abc123"]["fields"]["venue"]["value"],
                             "獨立圖譜場館")
            self.assertEqual(snap["candidates"]["accupass:abc123"]["fields"]["title"]["decision"],
                             "REVIEW_ONLY_NOT_ACCEPTED")
            for nodes in ([event], [event, place, dict(place, name="偽造場館")],
                          [event, dict(place, **{"@id": "#other"})]):
                degraded = replay(nodes)["records"]["kktix:abc123"]["fields"]
                self.assertEqual(degraded["venue"]["decision"], "HOLD")
                self.assertEqual(degraded["show_start"]["decision"], "REVIEW")
            self.assertEqual((report["new_official_get"], report["accepted_fields"],
                              report["published"]), (0, 0, 0))

    def test_jsonld_place_reference_is_document_local(self):
        # A matching @id in a second script must not supply an Event venue.
        # A same-document Place with a multi-type schema remains supported.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            entry = manifest["sources"]["kktix"]["details"]["abc123"]
            title = "已封存同一活動 ID 測試 kktix"
            event = {"@type": "Event", "url": "https://kktix.com/events/abc123",
                     "name": title, "startDate": "2026-12-01T19:30:00+08:00",
                     "location": {"@id": "#venue"}}
            place = {"@id": "#venue", "@type": ["Thing", "Place"],
                     "name": "同文件場館"}
            def replay(documents):
                scripts = "".join("<script type='application/ld+json'>" +
                                  json.dumps(document, ensure_ascii=False) +
                                  "</script>" for document in documents)
                raw = ("<article><h1>" + title + "</h1>" + scripts +
                       "</article>").encode()
                (root / entry["detail_file"]).write_bytes(raw)
                entry["receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
                return replay_offline_sources(manifest, root)
            split = replay([{"@graph": [event]}, {"@graph": [place]}])
            self.assertEqual(split["records"]["kktix:abc123"]["fields"]["venue"]["decision"], "HOLD")
            self.assertEqual(split["records"]["kktix:abc123"]["fields"]["show_start"]["decision"], "REVIEW")
            self.assertEqual(split["records"]["accupass:abc123"]["fields"]["title"]["decision"], "REVIEW")
            joined = replay([{"@graph": [event, place]}])
            self.assertEqual(joined["records"]["kktix:abc123"]["fields"]["venue"]["value"], "同文件場館")
            self.assertEqual((joined["new_official_get"], joined["accepted_fields"],
                              joined["published"]), (0, 0, 0))
            # Inline multi-type Place must use the same admission predicate
            # as a same-document @id-resolved Place, not silently HOLD.
            inline = dict(event, location={"@type": ["Thing", "Place"],
                                           "name": "內嵌場館"})
            inline_report = replay([{"@graph": [inline]}])
            self.assertEqual(
                inline_report["records"]["kktix:abc123"]["fields"]["venue"]["value"],
                "內嵌場館")
            self.assertEqual(
                inline_report["records"]["kktix:abc123"]["fields"]["venue"]["decision"],
                "REVIEW")
            # Multiple Place declarations in one location must fail closed.
            ambiguous = dict(event, location={"@type": ["Place", "Place"],
                                              "name": "不可信場館"})
            ambiguous_report = replay([{"@graph": [ambiguous]}])
            self.assertEqual(
                ambiguous_report["records"]["kktix:abc123"]["fields"]["venue"]["decision"],
                "HOLD")
            # A duplicate same-document Place ID is ambiguous even with matching names.
            duplicate = replay([{"@graph": [event, place, dict(place)]}])
            self.assertEqual(duplicate["records"]["kktix:abc123"]["fields"]["venue"]["decision"], "HOLD")

    def test_two_platforms_same_id_are_independent_and_never_publish(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            result = replay_offline_sources(fixture, root)
            self.assertEqual(set(result["records"]), {"kktix:abc123", "accupass:abc123"})
            self.assertEqual(result["counts"]["review_identities"], 2)
            self.assertEqual(result["source_states"], {
                "kktix": "REVIEW_IDENTITY_ONLY",
                "accupass": "REVIEW_IDENTITY_ONLY", "twtc": "NOT_ATTEMPTED", "cksmh": "NOT_ATTEMPTED"})
            for provider in ("kktix", "accupass"):
                row = result["records"][provider + ":abc123"]
                title = row["fields"]["title"]
                self.assertEqual(row["event_id"], "abc123")
                self.assertEqual(title["role"], "EVENT_TITLE")
                self.assertEqual(title["decision"], "REVIEW")
                self.assertEqual(title["source_url"], row["detail_source_url"])
                self.assertEqual(title["event_id"], "abc123")
                self.assertRegex(title["source_body_sha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(title["observed_at"], "2026-11-23T10:00:00+08:00")
                self.assertEqual(title["hold_reason"],
                                 "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE")
                for field in ("date", "show_start", "price", "venue", "image"):
                    self.assertIsNone(row["fields"][field]["value"])
                    self.assertEqual(row["fields"][field]["decision"], "HOLD")
            self.assertEqual((result["new_official_get"], result["accepted_fields"],
                              result["published"]), (0, 0, 0))
            self.assertEqual(result["release_state"], "HARD_HOLD_NO_PUBLICATION")
            self.assertFalse((root / "docs" / "data.json").exists())

    def test_swapped_detail_and_missing_list_hold_own_provider(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            source = fixture["sources"]
            source["accupass"]["details"]["abc123"]["detail_file"] = (
                source["kktix"]["details"]["abc123"]["detail_file"])
            result = replay_offline_sources(fixture, root)
            self.assertEqual(set(result["records"]), {"kktix:abc123"})
            self.assertEqual(result["holds"]["accupass:abc123"],
                             "SOURCE_RECEIPT_PROVENANCE_HOLD")
            self.assertEqual(result["records"]["kktix:abc123"]["fields"]["title"]["decision"],
                             "REVIEW")
            # LIST failure affects only its own source and never creates an
            # empty publication or silently inherits the other source's ID.
            source["accupass"]["list_file"] = "does_not_exist.html"
            result = replay_offline_sources(fixture, root)
            self.assertEqual(result["source_states"]["accupass"], "HOLD_LIST")
            self.assertEqual(set(result["records"]), {"kktix:abc123"})
            self.assertEqual(result["holds"]["accupass"], "SOURCE_FIXTURE_IO_HOLD")
            self.assertEqual(result["published"], 0)

    def test_title_conflict_tamper_empty_list_and_path_escape_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            data = fixture["sources"]["kktix"]
            body = b"<article><h1>Unrelated event</h1></article>"
            (root / "kktix_detail.html").write_bytes(body)
            data["details"]["abc123"]["receipt"]["body_sha256"] = hashlib.sha256(body).hexdigest()
            result = replay_offline_sources(fixture, root)
            self.assertEqual(result["holds"]["kktix:abc123"],
                             "SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD")
            self.assertEqual(set(result["records"]), {"accupass:abc123"})
            data["list_file"] = "../foreign-secret.html"
            result = replay_offline_sources(fixture, root)
            self.assertEqual(result["source_states"]["kktix"], "HOLD_LIST")
            self.assertEqual(result["holds"]["kktix"], "SOURCE_FIXTURE_PATH_HOLD")
            data["list_file"] = "kktix_list.html"
            raw = b"<html><body>No event links</body></html>"
            (root / "kktix_list.html").write_bytes(raw)
            data["list_receipt"]["body_sha256"] = hashlib.sha256(raw).hexdigest()
            result = replay_offline_sources(fixture, root)
            self.assertEqual(result["source_states"]["kktix"], "HOLD_EMPTY_LIST")
            self.assertEqual(result["published"], 0)
            bad = copy.deepcopy(fixture)
            bad["sources"]["accupass"]["details"]["different_id"] = (
                bad["sources"]["accupass"]["details"].pop("abc123"))
            with self.assertRaisesRegex(ValueError, "SOURCE_DETAIL_ID_NOT_IN_LIST_HOLD"):
                replay_offline_sources(bad, root)

    def test_actual_cli_read_only_and_repeatable(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
            command = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                       "--manifest", str(manifest), "--fixture-root", str(root)]
            a = subprocess.check_output(command, text=True)
            b = subprocess.check_output(command, text=True)
            self.assertEqual(a, b)
            result = json.loads(a)
            self.assertEqual(result["counts"]["review_identities"], 2)
            self.assertEqual(result["published"], 0)
            self.assertEqual(set(path.name for path in root.iterdir()), {
                "manifest.json", "kktix_list.html", "kktix_detail.html",
                "accupass_list.html", "accupass_detail.html"})


    def test_shared_core_candidate_cas_restart_sibling_hold_and_rollback(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg,
            rollback_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            initial = replay_offline_sources(manifest, root)
            first = commit_offline_candidate_lkg(initial, root)
            snap = load_offline_candidate_lkg(root, first["sha256"])
            self.assertEqual(set(snap["candidates"]), {"kktix:abc123", "accupass:abc123"})
            self.assertEqual(snap["candidates"]["kktix:abc123"]["fields"]["title"]["decision"],
                             "REVIEW_ONLY_NOT_ACCEPTED")
            self.assertEqual(snap["candidates"]["accupass:abc123"]["held_fields"]["price"]["decision"], "HOLD")
            self.assertFalse(snap["candidates"]["kktix:abc123"]["source_current"])
            manifest["sources"]["accupass"]["list_file"] = "missing.html"
            second_report = replay_offline_sources(manifest, root)
            second = commit_offline_candidate_lkg(second_report, root, first["sha256"])
            self.assertEqual(set(load_offline_candidate_lkg(root, second["sha256"])["candidates"]),
                             {"kktix:abc123", "accupass:abc123"})
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_CAS_HOLD"):
                commit_offline_candidate_lkg(second_report, root, "0" * 64)
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_ROLLBACK_CAS_HOLD"):
                rollback_offline_candidate_lkg(root, first["sha256"], "0" * 64)
            restored = rollback_offline_candidate_lkg(root, first["sha256"], second["sha256"])
            self.assertEqual(restored["sha256"], first["sha256"])
            self.assertEqual(load_offline_candidate_lkg(root, first["sha256"]), snap)
            self.assertFalse((root / "docs" / "data.json").exists())

    def test_listed_missing_detail_withdraws_old_review_but_keeps_identity_and_sibling(self):
        # The multi-source writer must not let one unavailable DETAIL block
        # updates to an otherwise verified LIST and a healthy second adapter.
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture = self._fixture(root)
            original_detail = copy.deepcopy(
                fixture["sources"]["accupass"]["details"]["abc123"])
            initial_report = replay_offline_sources(fixture, root)
            first = commit_offline_candidate_lkg(initial_report, root)
            baseline = load_offline_candidate_lkg(root, first["sha256"])
            self.assertEqual(
                initial_report["listed_identities"]["accupass"], ["accupass:abc123"])
            # Event remains LIST-identified but its DETAIL is now missing.
            fixture["sources"]["accupass"]["details"].pop("abc123")
            partial = replay_offline_sources(fixture, root)
            self.assertEqual(partial["holds"]["accupass:abc123"],
                             "SOURCE_DETAIL_NOT_PROVIDED_HOLD")
            self.assertNotIn("accupass:abc123", partial["records"])
            second = commit_offline_candidate_lkg(partial, root, first["sha256"])
            saved = load_offline_candidate_lkg(root, second["sha256"])
            self.assertEqual(set(saved["candidates"]),
                             {"accupass:abc123", "kktix:abc123"})
            self.assertEqual(saved["candidates"]["kktix:abc123"],
                             baseline["candidates"]["kktix:abc123"])
            held = saved["candidates"]["accupass:abc123"]
            self.assertEqual(held["fields"], {})
            self.assertFalse(held["source_current"])
            self.assertEqual(held["detail_replay_hold_reason"],
                             "SOURCE_DETAIL_NOT_PROVIDED_HOLD")
            self.assertEqual(held["held_fields"]["title"]["decision"], "HOLD")
            self.assertIsNone(held["held_fields"]["title"]["value"])
            self.assertEqual(held["held_fields"]["title"]["hold_reason"],
                             "SOURCE_DETAIL_NOT_PROVIDED_HOLD")
            self.assertEqual(
                held["held_fields"]["title"]["source_body_sha256"],
                baseline["candidates"]["accupass:abc123"]["fields"]["title"]
                        ["source_body_sha256"])
            # Forging an unsupported HOLD or pretending that an unlisted ID
            # remains present must not bypass the destructive-removal gate.
            wrong = copy.deepcopy(partial)
            wrong["listed_identities"]["accupass"] = []
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_DESTRUCTIVE_REMOVAL_HOLD"):
                commit_offline_candidate_lkg(wrong, root, second["sha256"])
            wrong = copy.deepcopy(partial)
            wrong["holds"]["accupass:abc123"] = "UNTRUSTED_FORCE_KEEP"
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_DESTRUCTIVE_REMOVAL_HOLD"):
                commit_offline_candidate_lkg(wrong, root, second["sha256"])
            self.assertEqual(load_offline_candidate_lkg(root, second["sha256"]), saved)
            # DETAIL recovers; its source-owned title returns as REVIEW only.
            fixture["sources"]["accupass"]["details"]["abc123"] = original_detail
            recovered = replay_offline_sources(fixture, root)
            third = commit_offline_candidate_lkg(recovered, root, second["sha256"])
            restored = load_offline_candidate_lkg(root, third["sha256"])
            self.assertEqual(restored, baseline)
            self.assertEqual(
                restored["candidates"]["accupass:abc123"]["fields"]["title"]
                        ["decision"], "REVIEW_ONLY_NOT_ACCEPTED")
            # LIST has a *different* event now: this is genuine unverified
            # removal, not a missing DETAIL for the original event.
            new_list = b'<a href="/event/new_id"><h3>Other event</h3></a>'
            (root / "accupass_list.html").write_bytes(new_list)
            fixture["sources"]["accupass"]["list_receipt"]["body_sha256"] = (
                hashlib.sha256(new_list).hexdigest())
            fixture["sources"]["accupass"]["details"] = {}
            removed = replay_offline_sources(fixture, root)
            self.assertEqual(removed["listed_identities"]["accupass"],
                             ["accupass:new_id"])
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_DESTRUCTIVE_REMOVAL_HOLD"):
                commit_offline_candidate_lkg(removed, root, third["sha256"])
            self.assertEqual(load_offline_candidate_lkg(root, third["sha256"]),
                             restored)
            self.assertFalse((root / "docs" / "data.json").exists())

    def test_shared_core_rejects_tampered_candidate_and_destructive_identity(self):
        from scripts.p30_offline_source_adapters import (
            commit_offline_candidate_lkg, load_offline_candidate_lkg)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self._fixture(root)
            report = replay_offline_sources(manifest, root)
            first = commit_offline_candidate_lkg(report, root)
            forged = copy.deepcopy(report)
            forged["records"]["kktix:abc123"]["fields"]["price"]["value"] = 100
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_FIELD_AUTHORITY_HOLD"):
                commit_offline_candidate_lkg(forged, root, first["sha256"])
            forged = copy.deepcopy(report)
            forged["records"]["kktix:abc123"]["detail_source_url"] = (
                "https://www.accupass.com/event/abc123")
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_SOURCE_URL_HOLD"):
                commit_offline_candidate_lkg(forged, root, first["sha256"])
            forged = copy.deepcopy(report)
            forged["records"].pop("kktix:abc123")
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_DESTRUCTIVE_REMOVAL_HOLD"):
                commit_offline_candidate_lkg(forged, root, first["sha256"])
            path = root / "_isolated_multi_source_candidates" / "candidate_lkg.json"
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "SOURCE_CANDIDATE_READ_CAS_HOLD"):
                load_offline_candidate_lkg(root, first["sha256"])



    def test_venue_remote_once_ruleset_atomic_readback_and_rollback(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        from scripts import p30_offline_source_adapters as adapter
        now = datetime.now(timezone.utc)
        grant = dict(provider="twtc", run_id="native-test-remote-001",
                     not_before=(now-timedelta(minutes=1)).isoformat(),
                     expires_at=(now+timedelta(minutes=30)).isoformat())
        policy = dict(id=adapter.VENUE_CLAIM_RULESET, source=adapter.VENUE_CLAIM_REPO,
                      target="branch", enforcement="active",
                      conditions={"ref_name": {"include": ["refs/heads/source-claims/*"],
                                               "exclude": []}},
                      bypass_actors=[], current_user_can_bypass="never",
                      rules=[{"type": t} for t in ("update", "deletion", "non_fast_forward")])
        digest = hashlib.sha256(grant["run_id"].encode()).hexdigest()
        ref = "refs/heads/source-claims/venue-once-twtc-" + digest
        pointed = {"ref": ref, "object": {"type": "commit", "sha": adapter.VENUE_CLAIM_ANCHOR}}
        with patch.object(adapter, "_venue_gh_call", side_effect=[
                (200, policy, now), (201, pointed, now), (200, pointed, now),
                (200, policy, now)]) as gh:
            out = adapter._acquire_venue_remote_once(grant)
        self.assertEqual(out["ref"], ref)
        self.assertEqual(out["grant_sha256"], adapter._venue_grant_sha(grant))
        self.assertEqual(gh.call_count, 4)
        self.assertEqual(gh.call_args_list[1].args, ("POST",
            "repos/" + adapter.VENUE_CLAIM_REPO + "/git/refs",
            {"ref": ref, "sha": adapter.VENUE_CLAIM_ANCHOR}))
        for failure in ((422, {}, now), (201, pointed, now-timedelta(hours=2))):
            with patch.object(adapter, "_venue_gh_call",
                              side_effect=[(200, policy, now), failure]) as gh:
                with self.assertRaisesRegex(ValueError, "VENUE_REMOTE_CLAIM_STATUS_OR_CLOCK_HOLD"):
                    adapter._acquire_venue_remote_once(grant)
                self.assertEqual(gh.call_count, 2)
        with patch.object(adapter, "_venue_gh_call",
                          return_value=(200, dict(policy, bypass_actors=[{"actor_id": 1}]), now)) as gh:
            with self.assertRaisesRegex(ValueError, "VENUE_REMOTE_RULESET_HOLD"):
                adapter._acquire_venue_remote_once(grant)
            gh.assert_called_once()
        with patch.object(adapter, "_venue_gh_call", side_effect=[
                (200, policy, now), (201, pointed, now),
                (200, dict(pointed, object={"type": "commit", "sha": "0"*40}), now)]):
            with self.assertRaisesRegex(ValueError, "VENUE_REMOTE_CLAIM_READBACK_HOLD"):
                adapter._acquire_venue_remote_once(grant)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            root.chmod(0o700)
            st = root.stat()
            full = dict(grant, kind="VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                        executor_id="test-executor-remote", root=str(root),
                        root_dev=st.st_dev, root_ino=st.st_ino)
            with patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256",
                              frozenset({adapter._venue_grant_sha(full)})), \
                    patch.object(adapter, "_acquire_venue_remote_once",
                                 side_effect=ValueError("REMOTE_ALREADY_EXISTS")), \
                    patch("http.client.HTTPSConnection") as connection:
                with self.assertRaisesRegex(ValueError, "REMOTE_ALREADY_EXISTS"):
                    adapter.run_venue_native_once(full, root)
                connection.assert_not_called()
                self.assertTrue(list(root.glob("*.consumed.json")))
                self.assertFalse(list(root.glob("*.pending.json")))

    def test_native_once_robots_404_real_result_contract(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch, MagicMock
        from scripts import p30_offline_source_adapters as adapter
        self.assertIsInstance(adapter.VENUE_NATIVE_OWNER_GRANT_SHA256, frozenset)
        self.assertLessEqual(len(adapter.VENUE_NATIVE_OWNER_GRANT_SHA256), 1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            root.chmod(0o700)
            st = root.stat()
            now = datetime.now(timezone.utc)
            grant = dict(kind="VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                         provider="twtc", run_id="native-robots404-test",
                         executor_id="test-executor-404", root=str(root),
                         root_dev=st.st_dev, root_ino=st.st_ino,
                         not_before=(now-timedelta(minutes=1)).isoformat(),
                         expires_at=(now+timedelta(minutes=30)).isoformat())
            digest = adapter._venue_grant_sha(grant)
            response = MagicMock()
            response.status = 404
            response.getheader.side_effect = lambda key, default=None: default
            with patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256",
                              frozenset({digest})), \
                    patch.object(adapter, "_acquire_venue_remote_once",
                                 return_value={"decision": "MOCK_REMOTE_CLAIM"}), \
                    patch("http.client.HTTPSConnection") as conn:
                conn.return_value.getresponse.return_value = response
                result = adapter.run_venue_native_once(grant, root)
                conn.assert_called_once()
                conn.return_value.request.assert_called_once()
                self.assertEqual(conn.return_value.request.call_args.args,
                                 ("GET", "/robots.txt"))
                response.read.assert_not_called()
            d = result["diagnostics"]
            n = result["native_attempt_review"]
            self.assertEqual(d["hold_reason"], "VENUE_CAPTURE_ROBOTS_UNAVAILABLE_404_HOLD")
            self.assertEqual(d["native_min_request_gap_seconds"], 60)
            self.assertEqual(n["network_attempts"], 1)
            self.assertEqual(n["observed_http_responses"], 1)
            self.assertFalse(n["attempts"][0]["response_body_read"])
            self.assertIsNone(n["attempts"][0]["body_sha256"])
            self.assertFalse(n["formal_publish_allowed"])
            self.assertFalse(n["candidate_commit_allowed"])
            self.assertIsNone(result["report"])
            self.assertFalse(list(root.glob("*-1.pending.json")))
            saved = json.loads((root / ("venue-native-" + digest +
                                         "-0.response.json")).read_text())
            self.assertFalse(saved["response_body_read"])
            self.assertIsNone(saved["body_sha256"])
            terminal = json.loads((root / ("venue-native-" + digest +
                                            ".result.json")).read_text())
            self.assertEqual(terminal, n)
            self.assertEqual(terminal["capture_directory"], Path(result["directory"]).name)
            self.assertEqual(set(terminal["capture_artifacts"]), {"diagnostics.json"})
            raw = (root / terminal["capture_directory"] / "diagnostics.json").read_bytes()
            self.assertEqual(terminal["capture_artifacts"]["diagnostics.json"],
                             {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})

    def test_native_once_owner_pin_claim_and_https_stop(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch, MagicMock
        from scripts import p30_offline_source_adapters as adapter
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            root.chmod(0o700)
            now = datetime.now(timezone.utc)
            st = root.stat()
            grant = dict(kind="VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                         provider="twtc", run_id="native-test-001",
                         executor_id="test-executor-001", root=str(root),
                         root_dev=st.st_dev, root_ino=st.st_ino,
                         not_before=(now-timedelta(minutes=1)).isoformat(),
                         expires_at=(now+timedelta(minutes=30)).isoformat())
            self.assertIsInstance(adapter.VENUE_NATIVE_OWNER_GRANT_SHA256, frozenset)
            self.assertLessEqual(len(adapter.VENUE_NATIVE_OWNER_GRANT_SHA256), 1)
            with patch("http.client.HTTPSConnection") as connection, \
                    patch.object(adapter, "_acquire_venue_remote_once",
                                 return_value={"decision": "MOCK_REMOTE_CLAIM"}) as remote:
                with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_OWNER_PIN_HOLD"):
                    adapter.run_venue_native_once(grant, root)
                connection.assert_not_called()
                self.assertEqual(list(root.iterdir()), [])
                grantfile = root / "grant.json"
                grantfile.write_text(json.dumps(grant), encoding="utf-8")
                cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                       "--venue-native-once", str(grantfile), "--native-output-root", str(root)]
                denied = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                self.assertNotEqual(denied.returncode, 0)
                self.assertIn("VENUE_NATIVE_OWNER_PIN_HOLD", denied.stderr)
                self.assertEqual(list(root.iterdir()), [grantfile])
                cas = subprocess.run(cmd + ["--candidate-root", str(root)],
                                     capture_output=True, text=True, timeout=30)
                self.assertNotEqual(cas.returncode, 0)
                self.assertIn("CAS is forbidden", cas.stderr)
                digest = adapter._venue_grant_sha(grant)
                with patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256", frozenset({digest})):
                    tampered = dict(grant, run_id="other-run-001")
                    with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_OWNER_PIN_HOLD"):
                        adapter.run_venue_native_once(tampered, root)
                    with tempfile.TemporaryDirectory() as other:
                        with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_EXECUTOR_ROOT_HOLD"):
                            adapter.run_venue_native_once(grant, Path(other).resolve())
                    connection.assert_not_called()
                    response = MagicMock()
                    response.status = 429
                    response.getheader.side_effect = lambda k, default=None: (
                        "120" if k == "Retry-After" else default)
                    connection.return_value.getresponse.return_value = response
                    result = adapter.run_venue_native_once(grant, root)
                    connection.assert_called_once()
                    self.assertEqual(connection.call_args.args, ("twtc.com.tw",))
                    connection.return_value.request.assert_called_once()
                    self.assertEqual(connection.return_value.request.call_args.args,
                                     ("GET", "/robots.txt"))
                    response.read.assert_not_called()
                    native = result["native_attempt_review"]
                    self.assertEqual(native["decision"], "HOLD")
                    self.assertEqual(native["network_attempts"], 1)
                    self.assertEqual(native["attempts"][0]["retry_after"], "120")
                    self.assertFalse(native["attempts"][0]["response_body_read"])
                    self.assertIsNone(native["attempts"][0]["body_sha256"])
                    self.assertEqual(result["diagnostics"]["hold_reason"],
                                     "VENUE_CAPTURE_HTTP_429_STOP")
                    prefix = "venue-native-" + digest
                    remote.assert_called_once_with(grant)
                    for suffix in (".consumed.json", ".remote-claim.json", "-0.pending.json",
                                   "-0.response.json", ".result.json"):
                        self.assertTrue((root / (prefix + suffix)).is_file())
                    self.assertFalse((root / (prefix + "-1.pending.json")).exists())
                    self.assertTrue((root / "venue-native-twtc.source-consumed.json").is_file())
                    self.assertEqual(native["observed_http_responses"], 1)
                    self.assertIsNone(result["diagnostics"]["new_official_get"])
                    self.assertEqual(result["diagnostics"]["transport_scope"],
                                     "OWNER_PINNED_SINGLE_EXECUTOR_REVIEW")
                    with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_GRANT_ALREADY_CONSUMED_HOLD"):
                        adapter.run_venue_native_once(grant, root)
                    connection.assert_called_once()
                next_grant = dict(grant, run_id="native-test-next")
                with patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256",
                                  frozenset({adapter._venue_grant_sha(next_grant)})):
                    with self.assertRaisesRegex(ValueError, "VENUE_NATIVE_SOURCE_ALREADY_CONSUMED_HOLD"):
                        adapter.run_venue_native_once(next_grant, root)
                connection.assert_called_once()
                self.assertFalse((root / "docs").exists())
                self.assertFalse((root / "_isolated_multi_source_candidates").exists())

    def test_native_once_full_protocol_with_mock_https(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch, MagicMock
        from scripts import p30_offline_source_adapters as adapter
        now = datetime.now(timezone.utc)
        class AdvancingClock(datetime):
            @classmethod
            def now(cls, tz=None):
                cls.tick += timedelta(seconds=65)
                return cls.tick
        AdvancingClock.tick = now
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            root.chmod(0o700)
            st = root.stat()
            grant = dict(kind="VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                         provider="cksmh", run_id="native-test-002",
                         executor_id="test-executor-001", root=str(root),
                         root_dev=st.st_dev, root_ino=st.st_ino,
                         not_before=now.isoformat(),
                         expires_at=(now+timedelta(minutes=50)).isoformat())
            bodies = [b"User-agent: *\nDisallow:\nCrawl-delay: 10\n",
                      '<a href="https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000">活動測試61000</a>'.encode(),
                      "<h1>活動測試61000</h1><p>展出日期：2026/11/06 ~ 2026/11/09</p>".encode()]
            connections = []
            for i, body in enumerate(bodies):
                conn = MagicMock()
                response = conn.getresponse.return_value
                response.status = 200
                mime = "text/plain" if i == 0 else "text/html"
                response.getheader.side_effect = lambda k, default=None, m=mime: (
                    m if k == "Content-Type" else default)
                response.read.return_value = body
                connections.append(conn)
            claim = dict(ref="refs/heads/source-claims/venue-once-cksmh-" +
                         hashlib.sha256(grant["run_id"].encode()).hexdigest(),
                         anchor_sha=adapter.VENUE_CLAIM_ANCHOR,
                         ruleset_id=adapter.VENUE_CLAIM_RULESET,
                         grant_sha256=adapter._venue_grant_sha(grant),
                         decision="REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK",
                         created_at=now.isoformat())
            with patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256",
                              frozenset({adapter._venue_grant_sha(grant)})), \
                    patch.object(adapter, "datetime", AdvancingClock), \
                    patch.object(adapter, "_acquire_venue_remote_once",
                                 return_value=claim), \
                    patch("time.sleep"), \
                    patch("http.client.HTTPSConnection", side_effect=connections) as connection:
                result = adapter.run_venue_native_once(grant, root)
            self.assertEqual(connection.call_count, 3)
            self.assertEqual([c.request.call_args.args for c in connections],
                             [("GET", "/robots.txt"),
                              ("GET", "/mocweb/reg/CKSMH/Query.list.ctr"),
                              ("GET", "/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000")])
            native = result["native_attempt_review"]
            self.assertEqual(native["decision"], "NATIVE_CAPTURE_REVIEW_ONLY")
            self.assertEqual(native["network_attempts"], 3)
            self.assertEqual(native["observed_http_responses"], 3)
            self.assertEqual(result["diagnostics"]["decision"], "NATIVE_CAPTURE_REVIEW_ONLY")
            self.assertEqual(result["diagnostics"]["observed_http_responses"], 3)
            self.assertFalse(native["formal_publish_allowed"])
            self.assertFalse(native["candidate_commit_allowed"])
            self.assertIn("cksmh:61000", result["report"]["records"])
            dest = Path(result["directory"])
            for name, body in zip(("robots.txt", "list.html", "detail.html"), bodies):
                self.assertEqual((dest / name).read_bytes(), body)
            digest = adapter._venue_grant_sha(grant)
            terminal = json.loads((root / ("venue-native-" + digest +
                                            ".result.json")).read_text())
            self.assertEqual(terminal, native)
            self.assertEqual(terminal["capture_directory"], dest.name)
            self.assertEqual(set(terminal["capture_artifacts"]),
                             {"diagnostics.json", "capture.json", "robots.txt",
                              "list.html", "detail.html"})
            for name, evidence in terminal["capture_artifacts"].items():
                raw = (root / terminal["capture_directory"] / name).read_bytes()
                self.assertEqual(evidence, {"sha256": hashlib.sha256(raw).hexdigest(),
                                            "bytes": len(raw)})
            result_file = root / ("venue-native-" + digest + ".result.json")
            result_sha = hashlib.sha256(result_file.read_bytes()).hexdigest()
            verified = adapter.verify_venue_terminal_receipt(root, digest, result_sha)
            self.assertEqual(verified["native_decision"], "NATIVE_CAPTURE_REVIEW_ONLY")
            self.assertEqual(verified["observed_http_responses"], 3)
            self.assertEqual(set(verified["verified_members"]), set(terminal["capture_artifacts"]))
            self.assertFalse(verified["formal_publish_allowed"])
            # Swap a complete directory with a different run while keeping the receipt unchanged.
            saved = root / "saved-capture"
            dest.rename(saved)
            dest.mkdir()
            for member in saved.iterdir():
                (dest / member.name).write_bytes(member.read_bytes())
            d = json.loads((dest / "diagnostics.json").read_text())
            d["run_id"] = "different-run"
            (dest / "diagnostics.json").write_text(json.dumps(d))
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_MEMBER_SHA_HOLD"):
                adapter.verify_venue_terminal_receipt(root, digest, result_sha)

    def test_source_admission_404_distinct_from_denial_and_cksmh_routes(self):
        from scripts import p30_offline_source_adapters as adapter
        check = adapter.evaluate_source_admission
        self.assertEqual(check(robots_status=404)["decision"], "REVIEW")
        good = dict(terms_review="VERIFIED_COMPATIBLE", independent_scope=True,
                    claim_verified=True, budget_verified=True)
        self.assertEqual(check(robots_status=404, **good)["decision"],
                         "ELIGIBLE_FOR_CONTROLLED_ADMISSION_REVIEW")
        for status in (401, 403, 429):
            self.assertEqual(check(robots_status=status, **good)["decision"], "STOP")
        for status in (None, 301, 500, 503, 410):
            self.assertEqual(check(robots_status=status, **good)["decision"], "HOLD")
        self.assertEqual(check(robots_status=200, **good)["decision"], "HOLD")
        self.assertEqual(check(robots_status=404, robots_rules_allow=False, **good)["decision"], "STOP")
        self.assertEqual(check(robots_status=404, host_stop=True, **good)["decision"], "STOP")
        self.assertEqual(check(robots_status=404, terms_review="DENIED")["decision"], "STOP")
        for key in ("independent_scope", "claim_verified", "budget_verified"):
            self.assertEqual(check(robots_status=404, **dict(good, **{key: False}))["decision"], "REVIEW")
        self.assertFalse(check(robots_status=404, **good)["native_get_allowed"])
        routes = adapter.plan_cksmh_source_routes(["event.culture.tw"])["routes"]
        self.assertEqual([x["format"] for x in routes],
                         ["OFFICIAL_JSON", "OFFICIAL_VENUE_HTML", "OFFICIAL_REGISTRATION_HTML"])
        self.assertEqual(routes[2]["decision"], "HOST_STOP")
        self.assertTrue(all(not x["native_get_allowed"] for x in routes))

    def test_moc_robots_conservative_group_pattern_and_rate(self):
        from scripts.p30_offline_source_adapters import moc_robots_list_allowed
        cases = (
            ("User-agent: *\nDisallow:\n", True),
            ("User-agent: *\nDisallow: /unrelated/\nCrawl-delay: 60\nRequest-rate: 1/60\n", True),
            ("User-agent: *\nAllow: /\nDisallow: /\n", False),
            ("User-agent: *\nDisallow:\n\nUser-agent: *\nDisallow: /\n", False),
            ("User-agent: *\nDisallow: /*.json$\n", False),
            ("User-agent: *\nDisallow: /%66rontsite\n", False),
            ("User-agent: *\nCrawl-delay: 60\nCrawl-delay: 61\n", False),
            ("User-agent: *\nRequest-rate: 2/120\n", False),
            ("User-agent: *\nRequest-rate: invalid\n", False),
            ("User-agent: *\nDisallow /\n", False),
            ("Disallow: /\nUser-agent: *\n", False),
            ("User-agent: *\nUnknown-policy: deny\n", False),
        )
        for rules, expected in cases:
            with self.subTest(rules=rules):
                self.assertEqual(moc_robots_list_allowed(rules.encode()), expected)


    def test_moc_native_list_once_claim_budget_404_and_stops(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch, MagicMock
        from scripts import p30_offline_source_adapters as adapter
        body = json.dumps([{"UID": "moc1", "title": "測試",
                            "showInfo": [{"locationName": "中正紀念堂"}]}],
                          ensure_ascii=False).encode()
        for case, status, approved, expected, requests in (
                ("allow", 200, False, "NATIVE_LIST_CAPTURE_REVIEW_ONLY", 2),
                ("404-reviewed", 404, True, "NATIVE_LIST_CAPTURE_REVIEW_ONLY", 2),
                ("404-no-scope", 404, False, "HOLD", 1),
                ("403", 403, True, "HOLD", 1),
                ("429", 429, True, "HOLD", 1),
                ("redirect", 302, True, "HOLD", 1),
                ("503", 503, True, "HOLD", 1),
                ("denied", 200, True, "HOLD", 1),
                ("wildcard-denied", 200, True, "HOLD", 1),
                ("allow-before-deny", 200, True, "HOLD", 1)):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                root = Path(td).resolve() / "moc-list-fixture"
                root.mkdir(mode=0o700)
                st, now = root.stat(), datetime.now(timezone.utc)
                grant = dict(kind="MOC_LIST_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                             provider="moc_open_data", run_id="moc-list-fixture-" + case,
                             executor_id="fixture-executor", root=str(root),
                             root_dev=st.st_dev, root_ino=st.st_ino,
                             not_before=(now-timedelta(minutes=1)).isoformat(),
                             expires_at=(now+timedelta(minutes=40)).isoformat(),
                             list_url=adapter.MOC_LIST_URL, robots_url=adapter.MOC_ROBOTS_URL,
                             terms_evidence_sha256="a" * 64, robots404_review_approved=approved)
                digest = adapter._venue_grant_sha(grant)
                claim = dict(ref="refs/heads/source-claims/venue-once-moc_open_data-" +
                             hashlib.sha256(grant["run_id"].encode()).hexdigest(),
                             grant_sha256=digest, anchor_sha=adapter.VENUE_CLAIM_ANCHOR,
                             created_at=now.isoformat(),
                             ruleset_id=adapter.VENUE_CLAIM_RULESET,
                             decision="REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK")
                connections = []
                robots = {"denied": b"User-agent: *\nDisallow: /\n",
                          "wildcard-denied": b"User-agent: *\nDisallow: /*\n",
                          "allow-before-deny": b"User-agent: *\nAllow: /\nDisallow: /\n"}.get(
                              case, b"User-agent: *\nDisallow:\n")
                for code, mime, raw in ((status, "text/plain", robots),
                                        (200, "application/json", body)):
                    conn = MagicMock()
                    response = conn.getresponse.return_value
                    response.status = code
                    response.getheader.side_effect = lambda k, default=None, m=mime: (
                        m if k == "Content-Type" else default)
                    response.read.return_value = raw
                    connections.append(conn)
                with patch.object(adapter, "MOC_LIST_OWNER_GRANT_SHA256", frozenset()), \
                        patch("http.client.HTTPSConnection") as conn:
                    with self.assertRaisesRegex(ValueError, "OWNER_PIN"):
                        adapter.run_moc_list_native_once(grant, root)
                    conn.assert_not_called()
                    self.assertFalse(list(root.iterdir()))
                # Bind the outer timestamp after class creation: the method name
                # now shadows the enclosing name during class-body evaluation.
                class Clock(datetime):
                    @classmethod
                    def now(cls, tz=None):
                        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)
                Clock.current = now
                def advance(seconds):
                    Clock.current += timedelta(seconds=seconds)
                with patch.object(adapter, "datetime", Clock), \
                        patch.object(adapter, "MOC_LIST_OWNER_GRANT_SHA256", frozenset({digest})), \
                        patch.object(adapter, "VENUE_NATIVE_OWNER_GRANT_SHA256", frozenset()), \
                        patch.object(adapter, "_acquire_venue_remote_once", return_value=claim) as acquire, \
                        patch("time.sleep", side_effect=advance) as sleep, \
                        patch("http.client.HTTPSConnection", side_effect=connections) as conn:
                    result = adapter.run_moc_list_native_once(grant, root)
                    self.assertEqual(result["decision"], expected)
                    self.assertEqual(result["network_attempts"], requests)
                    self.assertEqual(conn.call_count, requests)
                    acquire.assert_called_once_with(grant)
                    if requests == 2:
                        sleep.assert_called_once_with(60)
                        self.assertEqual((root / "list.json").read_bytes(), body)
                        self.assertEqual(result["cksmh_review_identities"], 1)
                    else:
                        sleep.assert_not_called()
                        self.assertFalse((root / "list.json").exists())
                    if status != 200:
                        connections[0].getresponse.return_value.read.assert_not_called()
                    self.assertEqual(result["detail_gets"], 0)
                    self.assertFalse(result["formal_publish_allowed"])
                    for name, meta in result["artifacts"].items():
                        raw = (root / name).read_bytes()
                        self.assertEqual(meta, {"sha256": hashlib.sha256(raw).hexdigest(),
                                                "bytes": len(raw)})
                    self.assertEqual(json.loads((root / "result.json").read_bytes()), result)
                    result_sha = hashlib.sha256((root / "result.json").read_bytes()).hexdigest()
                    if requests == 2:
                        verified = adapter.verify_moc_list_terminal_receipt(root, digest, result_sha)
                        self.assertEqual(verified["decision"], "MOC_TERMINAL_INTEGRITY_REVIEW_ONLY")
                        self.assertFalse(verified["formal_publish_allowed"])
                        with self.assertRaisesRegex(ValueError, "RESULT_SHA"):
                            adapter.verify_moc_list_terminal_receipt(root, digest, "0" * 64)
                        member = root / "list.json"
                        original = member.read_bytes()
                        member.write_bytes(original + b" ")
                        with self.assertRaisesRegex(ValueError, "MEMBER_SHA"):
                            adapter.verify_moc_list_terminal_receipt(root, digest, result_sha)
                        member.write_bytes(original)
                        extra = root / "unexpected.json"
                        extra.write_text("{}", encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "INDEX"):
                            adapter.verify_moc_list_terminal_receipt(root, digest, result_sha)
                        extra.unlink()
                    else:
                        with self.assertRaisesRegex(ValueError, "NOT_SUCCESS"):
                            adapter.verify_moc_list_terminal_receipt(root, digest, result_sha)
                    with self.assertRaisesRegex(ValueError, "ROOT_NOT_FRESH_PRIVATE"):
                        adapter.run_moc_list_native_once(grant, root)
                    self.assertEqual(conn.call_count, requests)
        self.assertFalse(adapter.MOC_DETAIL_CONTRACT["native_detail_allowed"])

    def test_moc_list_detail_integrated_review_and_negative_contract(self):
        from scripts.p30_offline_source_adapters import evaluate_list_detail
        row = {"UID": "uid01", "titile": "測試活動", "startDate": "2026/12/02",
               "showinfo": [{"locationName": "國立中正紀念堂", "location": "測試地址",
                             "time": "2026/12/02 10:00", "Price": "免費"},
                            {"locationName": "其他場館", "Price": "900"},
                            {"locationName": "中正紀念堂／第二展廳",
                             "time": "2026/12/03 11:00"}]}
        stamp = "2026-12-02T08:00:00+08:00"

        def args(rows, detail):
            a, b = [json.dumps(x, ensure_ascii=False).encode() for x in (rows, detail)]
            return dict(list_raw=a, detail_raw=b, list_sha=hashlib.sha256(a).hexdigest(),
                        detail_sha=hashlib.sha256(b).hexdigest(), list_observed_at=stamp,
                        detail_observed_at=stamp, expected_uid="uid01")

        base = args([row], row)
        result = evaluate_list_detail(**base)
        self.assertEqual(result["identity"], "cksmh_moc_open_data:uid01")
        self.assertEqual([s["source_session_index"] for s in result["sessions"]], [0, 2])
        self.assertEqual(result["sessions"][0]["fields"]["price"]["value"], "免費")
        self.assertIsNone(result["fields"]["title"]["source_url"])
        self.assertFalse(result["native_get_allowed"] or result["candidate_commit_allowed"]
                         or result["formal_publish_allowed"])
        self.assertEqual((result["new_official_get"], result["accepted_fields"], result["published"]),
                         (0, 0, 0))
        self.assertEqual(evaluate_list_detail(**args([row], [row]))["decision"],
                         "SAME_UID_OFFLINE_REVIEW_ONLY")
        changed = copy.deepcopy(row)
        changed["startDate"] = "2026/12/03"
        changed["showinfo"][0]["Price"] = "999"
        conflict = evaluate_list_detail(**args([row], changed))
        self.assertEqual(conflict["fields"]["startDate"]["hold_reason"], "LIST_DETAIL_PERIOD_CONFLICT")
        self.assertEqual(conflict["sessions"][0]["fields"]["price"]["hold_reason"],
                         "LIST_DETAIL_PRICE_CONFLICT")
        mutations = [
            ("DETAIL_UID_MISMATCH", lambda d: d.update(UID="other")),
            ("TITLE_CONFLICT", lambda d: d.update(titile="其他")),
            ("ALIAS_CONFLICT", lambda d: d.update(title="其他")),
            ("VENUE_IDENTITY", lambda d: d.update(showinfo=[{"locationName": "其他場館"}])),
            ("LIST_DETAIL_SESSION_CONFLICT", lambda d: d["showinfo"][0].update(time="different")),
            ("ALIAS_CONFLICT", lambda d: d["showinfo"][0].update(price="999")),
            ("SESSION_IDENTITY_TYPE", lambda d: d["showinfo"][0].update(time=1000)),
            ("DUPLICATE_SESSION_IDENTITY", lambda d: d["showinfo"].append(copy.deepcopy(d["showinfo"][0]))),
        ]
        for reason, mutate in mutations:
            with self.subTest(reason=reason):
                detail = copy.deepcopy(row)
                mutate(detail)
                with self.assertRaisesRegex(ValueError, reason):
                    evaluate_list_detail(**args([row], detail))
        for reason, case in (
                ("LIST_SCHEMA_OR_EMPTY", args([], row)),
                ("LIST_UID_MISSING_OR_DUPLICATE", args([row, row], row)),
                ("DETAIL_CARDINALITY", args([row], [row, row])),
                ("BODY_SHA", dict(base, detail_sha="0" * 64)),
                ("DETAIL_BEFORE_LIST", dict(base, detail_observed_at="2026-12-01T08:00:00+08:00")),
                ("TIME_OFFSET", dict(base, detail_observed_at="2026-12-02T08:00:00"))):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                evaluate_list_detail(**case)
        raw = b'{"UID":"uid01","UID":"uid02"}'
        with self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_KEY"):
            evaluate_list_detail(**dict(base, detail_raw=raw,
                                        detail_sha=hashlib.sha256(raw).hexdigest()))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "list.json").write_bytes(base["list_raw"])
            (root / "detail.json").write_bytes(base["detail_raw"])
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--moc-list-detail-review", str(root / "list.json"),
                   "--moc-detail", str(root / "detail.json"), "--moc-list-sha", base["list_sha"],
                   "--moc-detail-sha", base["detail_sha"], "--moc-list-observed-at", stamp,
                   "--moc-detail-observed-at", stamp, "--moc-uid", "uid01"]
            self.assertEqual(json.loads(subprocess.check_output(cmd, text=True)), result)
            self.assertEqual(set(p.name for p in root.iterdir()), {"list.json", "detail.json"})
            for extra in (["--candidate-root", td], ["--native-output-root", td],
                          ["--batch-limit", "1"]):
                self.assertNotEqual(subprocess.run(cmd + extra, capture_output=True).returncode, 0)

    def test_cksmh_open_data_offline_uid_session_and_cli(self):
        from scripts import p30_offline_source_adapters as adapter
        stamp = "2026-12-01T12:00:00+08:00"
        rows = [
            {"UID":"api001","title":"展覽測試","startDate":"2026/12/01",
             "showInfo":[{"locationName":"國立中正紀念堂","location":"臺北市中山南路21號",
                          "time":"2026/12/02 10:00","price":"免費參觀"},
                         {"locationName":"其他展館","price":"900"},
                         {"locationName":"中正紀念堂／第二展廳","time":"2026/12/03 11:00"}]},
            {"UID":"api002","title":"中正紀念堂主題講座","showInfo":[{"locationName":"其他展館"}]},
            {"UID":"api003","title":"重複","showInfo":[{"locationName":"中正紀念堂"}]},
            {"UID":"api003","title":"重複異動","showInfo":[{"locationName":"中正紀念堂"}]},
        ]
        raw = json.dumps(rows, ensure_ascii=False).encode()
        sha = hashlib.sha256(raw).hexdigest()
        result = adapter.replay_cksmh_open_data(raw, expected_sha256=sha, observed_at=stamp)
        self.assertEqual(set(result["records"]), {"cksmh_moc_open_data:api001"})
        self.assertEqual(result["holds"]["api003"], "DUPLICATE_UID_HOLD")
        item = result["records"]["cksmh_moc_open_data:api001"]
        self.assertEqual([s["source_session_index"] for s in item["sessions"]], [0, 2])
        self.assertEqual(item["sessions"][0]["fields"]["price"]["value"], "免費參觀")
        self.assertEqual(item["cross_source_identity"], "UNVERIFIED")
        self.assertFalse(item["formal_field_pass"])
        self.assertEqual((result["new_official_get"],result["accepted_fields"],result["published"]), (0,0,0))
        with self.assertRaisesRegex(ValueError, "SHA_OR_SIZE_HOLD"):
            adapter.replay_cksmh_open_data(raw + b" ", expected_sha256=sha, observed_at=stamp)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fixture.json"
            path.write_bytes(raw)
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--cksmh-open-data-replay", str(path), "--open-data-sha", sha,
                   "--open-data-observed-at", stamp]
            self.assertEqual(json.loads(subprocess.check_output(cmd, text=True)), result)
            bad = subprocess.run(cmd + ["--candidate-root", td], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)

    def test_moc_toolkit_v100_real_pinned_checkout_wrapper(self):
        # Exercise the shipped wrapper without changing its pins or mocking git/python.
        # CI has full history; a missing historical object must fail, not silently skip.
        # Terms are synthetic local bytes only, never source authorization.
        import os
        from scripts import p30_offline_source_adapters as adapter
        repo = Path(__file__).resolve().parents[2]
        wrapper = repo / "toolkits/p0_moc_list_local_admission_v100/run_admission.sh"
        pinned_head = "e994acbe60acfa7aa544e1d3f7f0b0f5023e98af"
        pinned_source = "b78c8d1bbafc57ef4f37f2db1d3f0393b67637af"
        pinned_test = "fb6a08c4269c3d9654b3313a1d7f5100133b598b"
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GIT_", "PYTHON"))}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                   PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])

        def git(*args):
            return subprocess.run(
                ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *args],
                check=True, capture_output=True, text=True, env=env, timeout=60
            ).stdout.strip()

        self.assertTrue(wrapper.is_file())
        self.assertEqual(git("rev-parse", pinned_head + ":scripts/p30_offline_source_adapters.py"),
                         pinned_source)
        self.assertEqual(git("rev-parse", pinned_head + ":tests/p30/test_p30_offline_source_adapters.py"),
                         pinned_test)
        with tempfile.TemporaryDirectory(prefix="eventradar-moc-wrapper-") as td:
            base = Path(td).resolve()
            checkout = base / "checkout"
            state = base / "moc-list-wrapper-fixture"
            state.mkdir(mode=0o700)
            terms = base / "terms.txt"
            raw = b"synthetic local terms fixture; no official authority"
            terms.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            # Existing local objects only; no fetch, official GET, grant or Claim.
            git("worktree", "add", "--detach", str(checkout), pinned_head)
            try:
                args = ["bash", str(wrapper), str(checkout), str(state), str(terms),
                        digest, "moc-list-wrapper-fixture"]
                def run():
                    return subprocess.run(args, cwd=base, env=env,
                                          capture_output=True, text=True, timeout=45)
                result = run()
                self.assertEqual(result.returncode, 0, result.stderr)
                evidence = json.loads(result.stdout)
                self.assertEqual(evidence["decision"], "LOCAL_ADMISSION_EVIDENCE_ONLY")
                self.assertEqual(evidence["source_head"], pinned_head)
                self.assertEqual(evidence["source_blob"], pinned_source)
                self.assertEqual(evidence["test_blob"], pinned_test)
                self.assertEqual(evidence["terms_evidence_sha256"], digest)
                self.assertEqual(evidence["scope_authorization"], "NOT_GRANTED")
                self.assertEqual(evidence["terms_review"], "OWNER_REVIEW_REQUIRED")
                self.assertEqual(evidence["source_gets"], 0)
                self.assertEqual(evidence["proposed_scope"]["same_id_detail"], 0)
                for key in ("native_get_allowed", "formal_publish_allowed",
                            "candidate_commit_allowed", "owner_pin_active",
                            "robots404_review_approved"):
                    self.assertIs(evidence[key], False)
                self.assertEqual(evidence.pop("evidence_sha256"),
                                 adapter._venue_grant_sha(evidence))
                self.assertEqual(list(state.iterdir()), [])
                terms.write_bytes(b"tampered local terms fixture")
                rejected = run()
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn("MOC_LIST_ADMISSION_TERMS_MISMATCH_HOLD", rejected.stderr)
                self.assertEqual(list(state.iterdir()), [])
                print("PASS_REAL_PINNED_MOC_TOOLKIT_WRAPPER_SYNTHETIC_TERMS_NO_GET")
            finally:
                # Remove only the temporary checkout created by this test.
                git("worktree", "remove", str(checkout))

    def test_moc_local_admission_pinned_terms_and_private_root_cli(self):
        import shutil
        from scripts import p30_offline_source_adapters as adapter
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            checkout = base / "checkout"
            checkout.mkdir()
            paths = ("scripts/p30_offline_source_adapters.py",
                     "tests/p30/test_p30_offline_source_adapters.py")
            for path, original in zip(paths, (Path(adapter.__file__), Path(__file__))):
                dest = checkout / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, dest)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(checkout), *args],
                                               text=True).strip()
            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "MOC admission fixture")
            head = git("rev-parse", "HEAD")
            source_pin, test_pin = [git("rev-parse", "HEAD:" + path) for path in paths]
            state = base / "moc-list-fixture"
            state.mkdir(mode=0o700)
            terms = base / "terms.txt"
            raw = b"synthetic terms evidence; not authority"
            terms.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            args = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                    "--moc-local-admission-root", str(state),
                    "--admission-checkout", str(checkout), "--admission-head", head,
                    "--admission-source-blob", source_pin, "--admission-test-blob", test_pin,
                    "--admission-run-id", "moc-list-fixture-001",
                    "--admission-executor-id", "fixture-executor",
                    "--moc-terms-file", str(terms), "--moc-terms-sha", digest]
            def run(argv):
                return subprocess.run(argv, cwd=checkout, capture_output=True, text=True)
            def reject(argv, reason):
                proc = run(argv)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(reason, proc.stderr)
            if adapter.VENUE_NATIVE_OWNER_GRANT_SHA256 or adapter.MOC_LIST_OWNER_GRANT_SHA256:
                reject(args, "MOC_LIST_ADMISSION_ACTIVE_GRANT_HOLD")
                self.assertEqual(list(state.iterdir()), [])
                return
            proc = run(args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            evidence = json.loads(proc.stdout)
            self.assertEqual(evidence["provider"], "moc_open_data")
            self.assertEqual(evidence["scope_authorization"], "NOT_GRANTED")
            self.assertEqual(evidence["terms_review"], "OWNER_REVIEW_REQUIRED")
            self.assertEqual(evidence["terms_evidence_sha256"], digest)
            self.assertEqual(evidence["proposed_scope"]["same_id_detail"], 0)
            self.assertEqual(evidence["source_gets"], 0)
            for key in ("native_get_allowed", "formal_publish_allowed",
                        "candidate_commit_allowed", "owner_pin_active",
                        "robots404_review_approved"):
                self.assertIs(evidence[key], False)
            self.assertEqual((evidence["root_dev"], evidence["root_ino"]),
                             (state.stat().st_dev, state.stat().st_ino))
            self.assertEqual(evidence.pop("evidence_sha256"), adapter._venue_grant_sha(evidence))
            reject(args + ["--candidate-root", str(state)], "CAS forbidden")
            reject(args + ["--batch-limit", "1"], "CAS forbidden")
            wrong = list(args)
            wrong[wrong.index("--admission-head") + 1] = "0" * 40
            reject(wrong, "MOC_LIST_ADMISSION_HEAD_HOLD")
            terms.write_bytes(b"tampered")
            reject(args, "MOC_LIST_ADMISSION_TERMS_MISMATCH_HOLD")
            terms.write_bytes(raw)
            alias = base / "terms-alias"
            alias.symlink_to(terms)
            wrong = list(args)
            wrong[wrong.index("--moc-terms-file") + 1] = str(alias)
            reject(wrong, "MOC_LIST_ADMISSION_TERMS_PATH_HOLD")
            state.chmod(0o755)
            reject(args, "MOC_LIST_ADMISSION_PRIVATE_ROOT_HOLD")
            state.chmod(0o700)
            marker = state / "consumed.json"
            marker.write_bytes(b"retained")
            reject(args, "MOC_LIST_ADMISSION_NONEMPTY_ROOT_HOLD")
            self.assertEqual(marker.read_bytes(), b"retained")

    def test_cksmh_local_admission_cli_pinned_checkout_and_private_empty_state(self):
        import shutil
        from unittest.mock import patch
        from scripts import p30_offline_source_adapters as adapter
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            checkout = base / "checkout"
            checkout.mkdir()
            paths = ("scripts/p30_offline_source_adapters.py",
                     "tests/p30/test_p30_offline_source_adapters.py")
            for path, original in zip(paths, (Path(adapter.__file__), Path(__file__))):
                dest = checkout / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original, dest)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(checkout), *args],
                                               text=True).strip()
            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "admission fixture")
            head = git("rev-parse", "HEAD")
            source_pin, test_pin = [git("rev-parse", "HEAD:" + path) for path in paths]
            state = base / "p0_cksmh_native_admission_v100" / "native_state"
            state.parent.mkdir()
            state.mkdir(mode=0o700)
            args = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                    "--cksmh-local-admission-root", str(state),
                    "--admission-checkout", str(checkout), "--admission-head", head,
                    "--admission-source-blob", source_pin, "--admission-test-blob", test_pin,
                    "--admission-run-id", "cksmh-fixture-001",
                    "--admission-executor-id", "fixture-executor"]
            # The actual pinned CLI must refuse local admission while any grant is active.
            # Only the isolated synthetic checkout's positive regression mocks the pin.
            active = adapter.VENUE_NATIVE_OWNER_GRANT_SHA256
            if active:
                blocked = subprocess.run(args, cwd=checkout, capture_output=True, text=True)
                self.assertNotEqual(blocked.returncode, 0)
                self.assertIn("CKSMH_ADMISSION_ACTIVE_GRANT_HOLD", blocked.stderr)
                self.assertEqual(list(state.iterdir()), [])
            def run(argv):
                if active:
                    fixture_only = (
                        "import sys; from unittest.mock import patch; "
                        "from scripts import p30_offline_source_adapters as a; "
                        "p=patch.object(a, 'VENUE_NATIVE_OWNER_GRANT_SHA256', frozenset()); "
                        "p.start(); raise SystemExit(a.main(sys.argv[1:]))"
                    )
                    argv = [sys.executable, "-c", fixture_only, *argv[3:]]
                return subprocess.run(argv, cwd=checkout, capture_output=True, text=True)
            proc = run(args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            evidence = json.loads(proc.stdout)
            self.assertEqual(evidence["decision"], "LOCAL_ADMISSION_EVIDENCE_ONLY")
            self.assertEqual(evidence["scope_authorization"], "NOT_GRANTED")
            self.assertEqual(evidence["source_gets"], 0)
            self.assertFalse(evidence["native_get_allowed"])
            self.assertFalse(evidence["formal_publish_allowed"])
            self.assertFalse(evidence["candidate_commit_allowed"])
            self.assertFalse(evidence["owner_pin_active"])
            self.assertEqual(evidence["cross_host_exclusivity"], "OWNER_ATTESTATION_REQUIRED")
            digest = evidence.pop("evidence_sha256")
            self.assertEqual(digest, adapter._venue_grant_sha(evidence))
            self.assertEqual((evidence["root_dev"], evidence["root_ino"]),
                             (state.stat().st_dev, state.stat().st_ino))
            self.assertEqual(list(state.iterdir()), [])
            def reject(argv, reason):
                proc = run(argv)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(reason, proc.stderr)
            wrong = list(args)
            wrong[wrong.index("--admission-head") + 1] = "0" * 40
            reject(wrong, "CKSMH_ADMISSION_HEAD_HOLD")
            reject(args + ["--candidate-root", str(state)], "CAS is forbidden")
            state.chmod(0o755)
            reject(args, "CKSMH_ADMISSION_PRIVATE_ROOT_HOLD")
            state.chmod(0o700)
            marker = state / "retained.consumed.json"
            marker.write_bytes(b"retained")
            reject(args, "CKSMH_ADMISSION_NONEMPTY_ROOT_HOLD")
            self.assertEqual(marker.read_bytes(), b"retained")
            # Only the synthetic fixture marker is removed for the next test.
            marker.unlink()
            twtc = base / "p0_twtc_native_admission_v100"
            twtc.mkdir(mode=0o700)
            wrong = list(args)
            wrong[wrong.index("--cksmh-local-admission-root") + 1] = str(twtc)
            reject(wrong, "CKSMH_ADMISSION_ROOT_HOLD")
            symlink = base / "alias"
            symlink.symlink_to(state, target_is_directory=True)
            wrong[wrong.index("--cksmh-local-admission-root") + 1] = str(symlink)
            reject(wrong, "CKSMH_ADMISSION_ROOT_HOLD")
            with (checkout / paths[1]).open("ab") as out:
                out.write(b"\\n# tampered")
            reject(args, "CKSMH_ADMISSION_BLOB_HOLD")
            self.assertEqual(list(state.iterdir()), [])

    def test_terminal_receipt_offline_restart_and_tamper(self):
        from scripts import p30_offline_source_adapters as adapter
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            grant = dict(kind="VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1",
                         provider="cksmh", run_id="terminal-test-001", executor_id="fixture-executor",
                         root=str(root), root_dev=1, root_ino=2,
                         not_before="2026-12-01T10:00:00+08:00",
                         expires_at="2026-12-01T11:00:00+08:00")
            g = adapter._venue_grant_sha(grant)
            p = "venue-native-" + g
            def put(path, value):
                path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
            claim = dict(ref="refs/heads/source-claims/venue-once-cksmh-" +
                         hashlib.sha256(grant["run_id"].encode()).hexdigest(),
                         anchor_sha=adapter.VENUE_CLAIM_ANCHOR,
                         ruleset_id=adapter.VENUE_CLAIM_RULESET, grant_sha256=g,
                         decision="REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK",
                         created_at="2026-12-01T02:01:00+00:00")
            put(root / (p + ".consumed.json"), dict(grant=grant, grant_sha256=g,
                state="CONSUMED_BEFORE_GET"))
            put(root / "venue-native-cksmh.source-consumed.json",
                dict(grant_sha256=g, source_host="event.culture.tw", state="SOURCE_ONCE_CONSUMED"))
            put(root / (p + ".remote-claim.json"), claim)
            pending = dict(url="https://event.culture.tw/robots.txt",
                           attempted_at="2026-12-01T02:02:00+00:00")
            response = dict(http_status=404, observed_at="2026-12-01T02:02:01+00:00",
                            response_body_read=False, body_sha256=None, retry_after=None)
            put(root / (p + "-0.pending.json"), pending)
            put(root / (p + "-0.response.json"), response)
            dest = root / "venue-capture-test"
            dest.mkdir()
            diagnostic = dict(kind="VENUE_NATIVE_CAPTURE_DIAGNOSTICS_V1", provider="cksmh",
                              run_id=grant["run_id"], executor_id=grant["executor_id"],
                              decision="HOLD", network_attempts=1, observed_http_responses=1,
                              native_get_allowed=False, formal_publish_allowed=False)
            put(dest / "diagnostics.json", diagnostic)
            def pin(path):
                raw = path.read_bytes()
                return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            result = dict(kind="VENUE_NATIVE_ATTEMPT_REVIEW_V1", grant_sha256=g,
                          remote_claim=claim, attempts=[dict(pending, **response)],
                          network_attempts=1, observed_http_responses=1, decision="HOLD",
                          formal_publish_allowed=False, candidate_commit_allowed=False,
                          capture_directory=dest.name,
                          capture_artifacts={"diagnostics.json": pin(dest / "diagnostics.json")})
            terminal = root / (p + ".result.json")
            put(terminal, result)
            expected = pin(terminal)["sha256"]
            good = adapter.verify_venue_terminal_receipt(root, g, expected)
            self.assertEqual(good["decision"], "INTEGRITY_MATCH_REVIEW_ONLY")
            self.assertEqual(good["native_decision"], "HOLD")
            self.assertFalse(good["native_get_allowed"])
            self.assertFalse(good["candidate_commit_allowed"])
            self.assertFalse(good["formal_publish_allowed"])
            cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                   "--venue-terminal-root", str(root), "--terminal-grant-sha", g,
                   "--terminal-result-sha", expected]
            self.assertEqual(json.loads(subprocess.check_output(cmd, text=True)), good)
            denied = subprocess.run(cmd + ["--candidate-root", str(root)],
                                    capture_output=True, text=True)
            self.assertNotEqual(denied.returncode, 0)
            original = (dest / "diagnostics.json").read_bytes()
            (dest / "diagnostics.json").write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_MEMBER_SHA_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, expected)
            (dest / "diagnostics.json").unlink()
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_MEMBER_SET_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, expected)
            other = root / "other.json"
            other.write_bytes(original)
            (dest / "diagnostics.json").symlink_to(other)
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_READ_OR_SCHEMA_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, expected)
            (dest / "diagnostics.json").unlink()
            (dest / "diagnostics.json").write_bytes(original)
            altered = dict(result)
            altered.pop("capture_artifacts")
            put(terminal, altered)
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_RESULT_SHA_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, expected)
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_INDEX_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, pin(terminal)["sha256"])
            put(terminal, result)
            # Re-sealed but wrong run must still fail independent linkage.
            put(dest / "diagnostics.json", dict(diagnostic, run_id="wrong-run"))
            result["capture_artifacts"]["diagnostics.json"] = pin(dest / "diagnostics.json")
            put(terminal, result)
            with self.assertRaisesRegex(ValueError, "VENUE_TERMINAL_DIAGNOSTIC_HOLD"):
                adapter.verify_venue_terminal_receipt(root, g, pin(terminal)["sha256"])
            self.assertFalse((root / "_isolated_multi_source_candidates").exists())
            self.assertFalse((root / "docs").exists())

    def test_transcript_cli_positive_and_stop_contract(self):
        import base64
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            for provider, listing, detail, html in (
                ("twtc", "https://twtc.com.tw/exhibition?p=home",
                 "https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home",
                 '<table><tr><td>11/06 ~ 11/09</td><td><a href="https://twtc.com.tw/exhibition_more.aspx?id=61000&p=home">活動測試61000</a></td><td>主辦</td></tr></table>'),
                ("cksmh", "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr",
                 "https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000",
                 '<a href="https://event.culture.tw/mocweb/reg/CKSMH/Detail.init.ctr?actId=61000">活動測試61000</a>'),
            ):
                robots = listing.split("/", 3)[0] + "//" + listing.split("/", 3)[2] + "/robots.txt"
                bodies = [b"User-agent: *\nDisallow:\nCrawl-delay: 10\n", html.encode(),
                          "<h1>活動測試61000</h1><p>展出日期：2026/11/06 ~ 2026/11/09</p>".encode()]
                urls = [robots, listing, detail]
                rows = [dict(requested_url=url, final_url=url, http_status=200,
                             content_type="text/plain" if i == 0 else "text/html",
                             observed_at="2026-11-30T07:00:%02d+08:00" % (i * 10),
                             body_base64=base64.b64encode(body).decode("ascii"),
                             body_sha256=hashlib.sha256(body).hexdigest())
                        for i, (url, body) in enumerate(zip(urls, bodies))]
                transcript = dict(kind="VENUE_OFFLINE_TRANSCRIPT_V1", provider=provider,
                                  run_id="transcript-run-001", executor_id="fixture-executor-001",
                                  responses=rows)
                path = root / "transcript.json"
                def execute(data, expected_exit):
                    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    cmd = [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                           "--venue-native-transcript", str(path),
                           "--transcript-output-root", str(root)]
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                    self.assertEqual(proc.returncode, expected_exit, proc.stderr)
                    return json.loads(proc.stdout)
                good = execute(transcript, 0)
                self.assertEqual(good["transcript_decision"], "ISOLATED_CAPTURE_REVIEW_ONLY")
                self.assertEqual(good["transcript_consumed"], 3)
                self.assertEqual(good["transcript_total"], 3)
                self.assertIn(provider + ":61000", good["report"]["records"])
                dest = Path(good["directory"])
                for name, raw in zip(("robots.txt", "list.html", "detail.html"), bodies):
                    self.assertEqual((dest / name).read_bytes(), raw)
                for code in (403, 429):
                    stopped = copy.deepcopy(transcript)
                    stopped["responses"][1]["http_status"] = code
                    result = execute(stopped, 2)
                    self.assertEqual(result["transcript_decision"], "HOLD_UNUSED_TRANSCRIPT_RESPONSES")
                    self.assertEqual(result["transcript_consumed"], 2)
                    self.assertEqual(result["diagnostics"]["hold_reason"],
                                     "VENUE_CAPTURE_HTTP_%s_STOP" % code)
                    self.assertFalse((Path(result["directory"]) / "detail.html").exists())
                    self.assertFalse(result["diagnostics"]["native_get_allowed"])
                    self.assertFalse(result["diagnostics"]["formal_publish_allowed"])
                    stopped["responses"].pop()
                    result = execute(stopped, 2)
                    self.assertEqual(result["transcript_decision"], "HOLD")
                    self.assertEqual(result["transcript_consumed"], 2)
                swapped = copy.deepcopy(transcript)
                swapped["responses"][1], swapped["responses"][2] = (
                    swapped["responses"][2], swapped["responses"][1])
                held = execute(swapped, 2)
                self.assertEqual(held["transcript_consumed"], 1)
                self.assertEqual(held["transcript_decision"], "HOLD_UNUSED_TRANSCRIPT_RESPONSES")
                self.assertFalse((Path(held["directory"]) / "detail.html").exists())
                self.assertFalse((root / "_isolated_multi_source_candidates").exists())
                self.assertFalse((root / "docs").exists())
                self.assertEqual((dest / "list.html").read_bytes(), bodies[1])

    def test_transcript_cli_rejects_tampered_bytes_and_cas(self):
        import base64
        from scripts.p30_offline_source_adapters import replay_venue_transcript
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            body = b"User-agent: *\nDisallow:\n"
            url = "https://twtc.com.tw/robots.txt"
            transcript = dict(kind="VENUE_OFFLINE_TRANSCRIPT_V1",
                              provider="twtc", run_id="offline-test",
                              executor_id="offline-test", responses=[dict(
                                  requested_url=url, final_url=url, http_status=200,
                                  content_type="text/plain",
                                  observed_at="2026-11-29T21:00:00+08:00",
                                  body_base64=base64.b64encode(body).decode("ascii"),
                                  body_sha256="0" * 64)])
            with self.assertRaisesRegex(ValueError, "VENUE_TRANSCRIPT_SHA_HOLD"):
                replay_venue_transcript(transcript, root / "output")
            self.assertFalse((root / "output").exists())
            transcript["responses"][0]["body_sha256"] = hashlib.sha256(body).hexdigest()
            manifest = root / "transcript.json"
            manifest.write_text(json.dumps(transcript), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "scripts.p30_offline_source_adapters",
                 "--venue-native-transcript", str(manifest),
                 "--transcript-output-root", str(root / "output"),
                 "--candidate-root", str(root / "candidate")],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("CAS is forbidden", result.stderr)
            self.assertFalse((root / "output").exists())
            self.assertFalse((root / "candidate").exists())


if __name__ == "__main__":
    unittest.main()
