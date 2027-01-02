"""Integration tests reuse historical #217/#221 reader contracts, no HTTP."""
import base64
import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import p30_venue02bo_tainex_exhibition as tainex
from scripts import p30_l9dc_famiticket_teca as fami
from scripts.p30_multisource_review_lkg import (
    REGISTRY, inspect_raw_pair, archive_raw_pair, verify_raw_pair_archive,
    plan, write_isolated, load_previous_snapshot)
from scripts.p30_tainex_archived_native_bridge import archived_inputs

NOW = datetime(2026, 11, 10, 5, 55, tzinfo=timezone.utc)
TAINEX_STAMP = "2026-11-02T06:57:00+08:00"
FAMI_STAMP = "2026-11-02T06:55:00+08:00"


def tainex_packet():
    obs = dict(list_url=tainex.LIST, list_detail_href=tainex.DETAIL,
               detail_url=tainex.DETAIL, list_title=tainex.TITLE,
               detail_title=tainex.TITLE, period_label="展覽活動期間",
               period_start=tainex.START, period_end=tainex.END,
               venue_label="活動地點", venue_hall=tainex.HALL,
               floors=list(tainex.FLOORS), organizer_label="主辦單位",
               organizer=tainex.ORGANIZER, external_website_label="官方網站",
               external_website=tainex.ORGANIZER_SITE)
    return {"source": "tainex", "observation": obs, "observed_at": TAINEX_STAMP}


def fami_packet():
    obs = dict(list_url=fami.LIST, list_detail_href=fami.DETAIL,
               detail_url=fami.DETAIL, list_title=fami.TITLE,
               detail_title=fami.TITLE, period_start=fami.PERIOD[0],
               period_end=fami.PERIOD[1], exhibition_hours="10:00-18:00",
               venue=fami.VENUE, prices=dict(fami.PRICES),
               purchase_control="我要購票")
    return {"source": "famiticket", "observation": obs, "observed_at": FAMI_STAMP}


class MultiSourceBridge(unittest.TestCase):
    def test_two_real_historical_source_reader_contracts_to_common_core(self):
        r = plan([tainex_packet(), fami_packet()], as_of=NOW)
        self.assertEqual(r["source_reader_qualified"], 2)
        self.assertEqual(r["source_platforms"], ["FAMITICKET", "TAINEX"])
        self.assertEqual(r["source_gates"], ["P30-L9-DC", "P30-VENUE-02BO"])
        self.assertEqual(r["new_review"], 2)
        self.assertEqual(len(r["review_rows"]), 2)
        self.assertEqual(r["independently_accepted_fields"], 0)
        self.assertEqual(r["independent_native_detail_new"], 0)
        self.assertEqual(r["native_get"], r["published_delta"])
        self.assertFalse(r["commit_permitted"])
        for row in r["review_rows"]:
            self.assertEqual(row["date"], "未確認")
            self.assertEqual(row["price"], "未確認")
            self.assertEqual(row["location"], "未確認")
            self.assertEqual(row["_candidate"]["decision"], "REVIEW_WITH_HOLD")
            self.assertFalse(row["_candidate"]["published"])
            self.assertIn("SOURCE_READER_NOT_INDEPENDENT_NATIVE_ATTESTATION",
                          row["_candidate"]["hold_reasons"])

    def test_duplicate_same_id_cannot_override_lkg(self):
        p = tainex_packet()
        r = plan([p, copy.deepcopy(p)], as_of=NOW)
        self.assertEqual(len(r["review_rows"]), 1)
        self.assertEqual(r["source_reader_qualified"], 1)
        self.assertEqual(r["new_review"], 1)
        self.assertEqual(len(r["rejected"]), 1)

    def test_prior_lkg_retained_on_source_failure(self):
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        bad = fami_packet()
        bad["observation"]["detail_title"] = "unrelated"
        r = plan([bad], previous=old, as_of=NOW)
        self.assertEqual(r["decision"], "HOLD_NO_VALID_NEW_SOURCE")
        self.assertEqual(r["retained_lkg"], 1)
        self.assertEqual(r["review_rows"], old)
        self.assertEqual(len(r["rejected"]), 1)

    def test_source_namespace_and_role_fail_closed(self):
        for key, value in [
            ("list_detail_href", tainex.DETAIL.replace("691", "690")),
            ("period_label", "演出開始"),
            ("venue_hall", "南港展覽館2館"),
            ("ticket_session_id", "691"),
            ("admission_price", 100),
        ]:
            p = tainex_packet()
            p["observation"][key] = value
            r = plan([p], as_of=NOW)
            self.assertEqual(r["source_reader_qualified"], 0, key)
            self.assertEqual(len(r["rejected"]), 1, key)

    def test_famiticket_presale_not_general_minimum(self):
        for key, value in [
            ("list_detail_href", fami.DETAIL + "#bad"),
            ("prices", {"presale_single_day": 150}),
            ("general_admission_price", 150),
            ("ticket_session_id", "fake"),
        ]:
            p = fami_packet()
            p["observation"][key] = value
            r = plan([p], as_of=NOW)
            self.assertEqual(r["source_reader_qualified"], 0, key)

    def test_future_time_and_unregistered_source(self):
        p = tainex_packet()
        p["observed_at"] = "2026-11-11T00:00:00Z"
        self.assertEqual(plan([p], as_of=NOW)["source_reader_qualified"], 0)
        p = tainex_packet()
        p["source"] = "unknown"
        self.assertEqual(plan([p], as_of=NOW)["source_reader_qualified"], 0)

    def test_historical_replay_cannot_masquerade_as_new_live_observation(self):
        # Same historical content with a 2026-11-10 clock must never replace LKG.
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        replay = tainex_packet()
        replay["observed_at"] = "2026-11-10T12:00:00+08:00"
        r = plan([replay], previous=old, as_of=NOW)
        self.assertEqual(r["source_reader_qualified"], 0)
        self.assertEqual(r["changed_review"], 0)
        self.assertEqual(r["retained_lkg"], 1)
        self.assertEqual(r["review_rows"], old)
        self.assertIn("HISTORICAL_REPLAY_CLOCK_ESCALATION_HOLD", r["rejected"][0]["reason"])
        fami_replay = fami_packet()
        fami_replay["observed_at"] = "2026-11-03T00:00:00+08:00"
        r2 = plan([fami_replay], as_of=NOW)
        self.assertEqual(r2["source_reader_qualified"], 0)
        self.assertEqual(r2["new_review"], 0)

    def test_reconstructed_replay_clock_is_exactly_bound_not_only_day_bounded(self):
        # Neither a fabricated later clock nor a backdated clock may create
        # a new REVIEW LKG revision from the same unaudited source packet.
        old = plan([tainex_packet(), fami_packet()], as_of=NOW)["review_rows"]
        for make, stamp in ((tainex_packet, "2026-11-02T15:59:00+08:00"),
                            (tainex_packet, "2026-11-01T06:57:00+08:00"),
                            (fami_packet, "2026-11-02T07:55:00+08:00"),
                            (fami_packet, "2026-11-01T06:55:00+08:00")):
            packet = make()
            packet["observed_at"] = stamp
            result = plan([packet], previous=old, as_of=NOW)
            self.assertEqual(result["changed_review"], 0)
            self.assertEqual(result["new_review"], 0)
            self.assertEqual(result["review_rows"], old)
            self.assertIn("HISTORICAL_REPLAY_CLOCK_BINDING_HOLD",
                          result["rejected"][0]["reason"])
        for key, stamp in (("TAINEX", "2026-11-02T07:57:00+08:00"),
                           ("FAMITICKET", "2026-11-01T06:55:00+08:00")):
            altered = copy.deepcopy(old)
            row = next(r for r in altered if r["_candidate"]["platform_id"] == key)
            row["scraped_at"] = stamp
            with self.assertRaisesRegex(ValueError, "PRIOR_LKG_SOURCE_BINDING_HOLD"):
                plan([], previous=altered, as_of=NOW)

    def test_prior_replay_clock_escalation_rejected_on_restart(self):
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        old[0]["scraped_at"] = "2026-11-03T00:00:00+08:00"
        with self.assertRaisesRegex(ValueError, "PRIOR_LKG_SOURCE_BINDING_HOLD"):
            plan([], previous=old, as_of=NOW)

    def test_prior_lkg_tampering_is_hard_failure(self):
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        old[0]["_candidate"]["published"] = True
        with self.assertRaisesRegex(ValueError, "PRIOR_LKG_INTEGRITY_HOLD"):
            plan([fami_packet()], previous=old, as_of=NOW)

    def test_replay_does_not_claim_native_or_field_authority(self):
        r = plan([fami_packet()], as_of=NOW)
        self.assertEqual(r["source_platforms"], ["FAMITICKET"])
        self.assertEqual(r["review_rows"][0]["_candidate"]["field_evidence"], {})
        self.assertFalse(r["cross_host_cas_attested"])
        self.assertFalse(r["formal_data_mutated"])
        self.assertFalse(r["scheduler_enabled"])

    def test_atomic_isolated_output_and_docs_forbidden(self):
        r = plan([tainex_packet(), fami_packet()], as_of=NOW)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / "_isolated_review" / "multi" / "plan.json"
            digest = write_isolated(r, out, root)
            self.assertEqual(len(digest), 64)
            self.assertTrue(out.is_file())
            with self.assertRaisesRegex(ValueError, "ISOLATED_OUTPUT_ONLY_HOLD"):
                write_isolated(r, root / "docs" / "data.json", root)
            self.assertFalse((root / "docs" / "data.json").exists())


    def test_symlinked_isolation_root_cannot_read_or_overwrite_protected_fixture(self):
        # A valid SHA-pinned snapshot does not authorize a different directory.
        # All paths and bytes in this regression are disposable local fixtures.
        original = plan([tainex_packet(), fami_packet()], as_of=NOW)
        replacement = plan([], as_of=NOW)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            protected = root / "protected_fixture"
            protected.mkdir()
            stored = protected / "snapshot.json"
            data = (json.dumps(original, ensure_ascii=False, indent=2,
                               sort_keys=True) + "\n").encode("utf-8")
            stored.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            isolated = root / "_isolated_review"
            isolated.symlink_to(protected, target_is_directory=True)
            for target in (stored, isolated / "snapshot.json"):
                with self.subTest(target=target):
                    with self.assertRaisesRegex(ValueError, "ISOLATED_ROOT_SYMLINK_HOLD"):
                        write_isolated(replacement, target, root)
                    with self.assertRaisesRegex(ValueError, "ISOLATED_ROOT_SYMLINK_HOLD"):
                        load_previous_snapshot(target, digest, root)
                    self.assertEqual(stored.read_bytes(), data)
            with self.assertRaisesRegex(ValueError, "ISOLATED_ROOT_SYMLINK_HOLD"):
                write_isolated(replacement, isolated / "new.json", root)
            self.assertFalse((protected / "new.json").exists())

    def test_dangling_isolation_root_cannot_create_redirected_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            missing = root / "missing_fixture"
            isolated = root / "_isolated_review"
            isolated.symlink_to(missing, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "ISOLATED_ROOT_SYMLINK_HOLD"):
                write_isolated(plan([], as_of=NOW), isolated / "new.json", root)
            with self.assertRaisesRegex(ValueError, "ISOLATED_ROOT_SYMLINK_HOLD"):
                load_previous_snapshot(isolated / "new.json", "0" * 64, root)
            self.assertFalse(missing.exists())

    def test_source_owned_role_receipts_survive_core_normalization(self):
        r = plan([tainex_packet(), fami_packet()], as_of=NOW)
        self.assertEqual(r["source_review_field_count"], 15)
        self.assertEqual(len(r["source_review_receipts"]), 2)
        roles = {f["role"] for item in r["source_review_receipts"]
                 for f in item["source_reader_fields"]}
        self.assertIn("EXHIBITION_PERIOD_START", roles)
        self.assertIn("PRESALE_PRICE", roles)
        self.assertIn("VENUE_HALL", roles)
        for item in r["source_review_receipts"]:
            self.assertEqual(len(item["source_reader_fields_sha256"]), 64)
            self.assertFalse(item["native_http_attested"])
            self.assertFalse(item["formal_field_accepted"])
            self.assertTrue(all(f["decision"] == "REVIEW"
                                for f in item["source_reader_fields"]))
        self.assertEqual(r["independently_accepted_fields"], 0)
        self.assertEqual(r["published_delta"], 0)

    def test_prior_lkg_rejects_foreign_identity_and_role_forgery(self):
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        changes = [
            ("url", "https://example.com/event/691"),
            ("title", "Other event title"),
            ("platform", "Other platform"),
            ("date", "2026-11-13"),
        ]
        for key, value in changes:
            altered = copy.deepcopy(old)
            altered[0][key] = value
            with self.assertRaisesRegex(
                ValueError,
                "PRIOR_LKG_(?:SOURCE_BINDING|INTEGRITY|NONCANONICAL)_HOLD"
            ):
                plan([fami_packet()], previous=altered, as_of=NOW)
        for key, value in [
            ("source_event_id", "690"),
            ("record_id", "TAINEX:event:690"),
            ("source_class", "NATIVE_ATTESTED"),
            ("sources", ["https://example.com", tainex.DETAIL]),
            ("field_evidence", {"price": {"decision": "ACCEPTED"}}),
            ("hold_reasons", ["OTHER_HOLD"]),
        ]:
            altered = copy.deepcopy(old)
            altered[0]["_candidate"][key] = value
            with self.assertRaisesRegex(
                ValueError,
                "PRIOR_LKG_(?:SOURCE_BINDING|INTEGRITY|NONCANONICAL)_HOLD"
            ):
                plan([fami_packet()], previous=altered, as_of=NOW)

    def test_prior_future_lkg_cannot_poison_isolated_snapshot(self):
        old = plan([fami_packet()], as_of=NOW)["review_rows"]
        old[0]["scraped_at"] = "2026-11-11T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "PRIOR_LKG_SOURCE_BINDING_HOLD"):
            plan([tainex_packet()], previous=old, as_of=NOW)


    def test_persisted_real_historical_four_id_lkg_resume(self):
        """Persist real historical receipt review, restart with no source GET."""
        fixture_dir = Path(__file__).parent / "fixtures"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            first = plan([tainex_packet(), fami_packet()], as_of=NOW,
                         archived_native=archived_inputs(fixture_dir))
            self.assertEqual(first["new_review"], 4)
            path = root / "_isolated_review" / "multi" / "first.json"
            sha = write_isolated(first, path, root)
            previous = load_previous_snapshot(path, sha, root)
            second = plan([], previous=previous, as_of=NOW)
            self.assertEqual(second["new_review"], 0)
            self.assertEqual(second["retained_lkg"], 4)
            self.assertEqual(second["review_rows"], first["review_rows"])
            self.assertEqual(second["decision"], "HOLD_NO_VALID_NEW_SOURCE")
            self.assertEqual(second["native_get"], 0)
            self.assertEqual(second["published_delta"], 0)
            self.assertFalse(second["commit_permitted"])
            out = root / "_isolated_review" / "multi" / "second.json"
            self.assertEqual(len(write_isolated(second, out, root)), 64)
            self.assertNotEqual(path.read_bytes(), out.read_bytes())

    def test_duplicate_archived_receipt_counts_once_without_changing_lkg(self):
        fixture_dir = Path(__file__).parent / "fixtures"
        first = archived_inputs(fixture_dir)[0]
        single = plan([fami_packet()], as_of=NOW, archived_native=[first])
        for entries, expected_reason in (
            ([first, dict(first)], "ARCHIVED_NATIVE_DUPLICATE_ID_HOLD"),
            ([dict(first, audit_bytes=first["audit_bytes"] + b" "), first],
             "ARCHIVED_NATIVE_AUDIT_SHA_HOLD"),
        ):
            with self.subTest(expected_reason=expected_reason):
                report = plan([fami_packet()], as_of=NOW, archived_native=entries)
                self.assertEqual(report["archived_native_receipt_qualified"], 1)
                self.assertEqual(report["archived_native_receipts"],
                                 single["archived_native_receipts"])
                self.assertEqual(report["review_rows"], single["review_rows"])
                self.assertEqual([r["reason"] for r in report["rejected"]],
                                 [expected_reason])
                self.assertEqual(report["native_get"], 0)
                self.assertEqual(report["independently_accepted_fields"], 0)
                self.assertEqual(report["published_delta"], 0)

    def test_oversized_snapshot_cannot_replace_recoverable_prior(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "_isolated_review" / "multi" / "plan.json"
            result = plan([tainex_packet()], as_of=NOW)
            digest = write_isolated(result, path, root)
            original = path.read_bytes()
            # Byte limit, not a Unicode-character limit. Keep the established
            # last-known-good file usable when diagnostics exceed the budget.
            oversized = {**result, "diagnostic": "測" * 3_333_334}
            with self.assertRaisesRegex(ValueError, "ISOLATED_SNAPSHOT_SIZE_HOLD"):
                write_isolated(oversized, path, root)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(load_previous_snapshot(path, digest, root),
                             result["review_rows"])
            self.assertEqual(list(path.parent.iterdir()), [path])

            raw = (json.dumps(oversized, ensure_ascii=False) + "\n").encode("utf-8")
            path2 = path.with_name("legacy-oversize.json")
            path2.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_SIZE_HOLD"):
                load_previous_snapshot(path2, hashlib.sha256(raw).hexdigest(), root)

    def test_persisted_snapshot_integrity_and_authority_fail_closed(self):
        fixture_dir = Path(__file__).parent / "fixtures"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            first = plan([tainex_packet(), fami_packet()], as_of=NOW,
                         archived_native=archived_inputs(fixture_dir))
            path = root / "_isolated_review" / "multi" / "first.json"
            sha = write_isolated(first, path, root)
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_SHA_FORMAT_HOLD"):
                load_previous_snapshot(path, "bad", root)
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_ISOLATION_HOLD"):
                load_previous_snapshot(root / "docs" / "data.json", sha, root)
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_SHA_MISMATCH_HOLD"):
                load_previous_snapshot(path, sha, root)
            import hashlib
            import json
            forged = copy.deepcopy(first)
            forged["commit_permitted"] = True
            raw = (json.dumps(forged, sort_keys=True) + "\n").encode("utf-8")
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_AUTHORITY_HOLD"):
                load_previous_snapshot(path, hashlib.sha256(raw).hexdigest(), root)
            forged = copy.deepcopy(first)
            forged["review_rows"].append(copy.deepcopy(forged["review_rows"][0]))
            raw = (json.dumps(forged, sort_keys=True) + "\n").encode("utf-8")
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PRIOR_SNAPSHOT_IDENTITY_HOLD"):
                load_previous_snapshot(path, hashlib.sha256(raw).hexdigest(), root)



def raw_pair_packet(source):
    """Synthetic HTML tests parser behavior; not native HTTP evidence."""
    module = REGISTRY[source]["module"]
    list_html = ('<html><body><a href="' + module.DETAIL + '">' +
                 module.TITLE + '</a></body></html>').encode("utf-8")
    detail_html = ('<html><body><h1>' + module.TITLE +
                   '</h1></body></html>').encode("utf-8")
    return {
        "source": source, "list_url": module.LIST, "detail_url": module.DETAIL,
        "observed_at": "2026-11-09T08:00:00Z",
        "list_html_b64": base64.b64encode(list_html).decode("ascii"),
        "detail_html_b64": base64.b64encode(detail_html).decode("ascii"),
    }


class RawPairIdentityAdapter(unittest.TestCase):
    def test_two_source_raw_bytes_identity_only_no_authority(self):
        import hashlib
        for source in ("tainex", "famiticket"):
            p = raw_pair_packet(source)
            receipt = inspect_raw_pair(p, NOW)
            self.assertEqual(receipt["decision"], "REVIEW_RAW_PAIR_IDENTITY_ONLY")
            self.assertEqual(receipt["source_authority"], "CALLER_SUPPLIED_UNATTESTED_BYTES")
            self.assertEqual(receipt["source_time_authority"], "UNATTESTED")
            self.assertFalse(receipt["native_http_attested"])
            self.assertFalse(receipt["raw_html_retention_verified"])
            self.assertEqual(receipt["accepted_fields"], 0)
            self.assertFalse(receipt["lkg_promoted"])
            self.assertFalse(receipt["commit_permitted"])
            self.assertEqual(receipt["raw_bodies"][0]["sha256"], hashlib.sha256(
                base64.b64decode(p["list_html_b64"])).hexdigest())
        result = plan([], as_of=NOW, raw_pairs=[
            raw_pair_packet("tainex"), raw_pair_packet("famiticket")])
        self.assertEqual(result["raw_pair_identity_parsed_unattested"], 2)
        self.assertEqual(result["new_review"], 0)
        self.assertEqual(result["independently_accepted_fields"], 0)
        self.assertEqual(result["native_get"], 0)
        self.assertEqual(result["review_rows"], [])
        self.assertFalse(result["commit_permitted"])

    def test_declared_list_base_cannot_misbind_a_relative_event_edge(self):
        for source in ("tainex", "famiticket"):
            mod = REGISTRY[source]["module"]
            pair = raw_pair_packet(source)
            origin, path = mod.DETAIL.split("/", 3)[2:]
            for base, href, expected in (
                ("https://unrelated.invalid/", "/" + path, False),
                ("https://" + origin + "/another/", path, False),
                (mod.LIST, "/" + path, True),
                ("https://unrelated.invalid/", mod.DETAIL, True),
                (None, "/" + path, True),
            ):
                with self.subTest(source=source, base=base, href=href):
                    markup = ('<base href="' + base + '">' if base else "")
                    markup += '<a href="' + href + '">' + mod.TITLE + '</a>'
                    pair["list_html_b64"] = base64.b64encode(
                        markup.encode("utf-8")).decode("ascii")
                    report = plan([], as_of=NOW, raw_pairs=[pair])
                    self.assertEqual(report["raw_pair_identity_parsed_unattested"], int(expected))
                    self.assertEqual(report["review_rows"], [])
                    self.assertEqual(report["independently_accepted_fields"], 0)
                    self.assertEqual(report["native_get"], 0)

    def test_tainex_detail_selector_respects_same_list_base_boundary(self):
        from scripts.p30_multisource_review_lkg import _tainex_select_list_detail

        ambiguous = b'<base href="https://unrelated.invalid/"><a href="/event/691">Event</a>'
        with self.assertRaisesRegex(ValueError, "TAINEX_LIST_NO_CANONICAL_EVENT_HOLD"):
            _tainex_select_list_detail(ambiguous, tainex.LIST)
        absolute = ambiguous.replace(b'/event/691"', tainex.DETAIL.encode() + b'"')
        self.assertEqual(_tainex_select_list_detail(absolute, tainex.LIST), tainex.DETAIL)

    def test_cross_source_wrong_link_and_detail_title_fail_closed(self):
        p = raw_pair_packet("tainex")
        other = REGISTRY["famiticket"]["module"].DETAIL
        p["list_html_b64"] = base64.b64encode(
            ('<a href="' + other + '">' + tainex.TITLE + '</a>').encode()
        ).decode("ascii")
        self.assertIn("RAW_LIST_EXACT_ID_TITLE_HOLD",
                      plan([], as_of=NOW, raw_pairs=[p])["rejected"][0]["reason"])
        p = raw_pair_packet("famiticket")
        p["detail_html_b64"] = base64.b64encode(
            b"<h1>Unrelated exhibition</h1>").decode("ascii")
        self.assertIn("RAW_DETAIL_EXACT_TITLE_HOLD",
                      plan([], as_of=NOW, raw_pairs=[p])["rejected"][0]["reason"])

    def test_untrusted_bytes_clock_script_and_duplicate_edges_fail_closed(self):
        p = raw_pair_packet("tainex")
        p["native_http_attested"] = True  # Caller claims cannot grant authority.
        p["published"] = True
        self.assertFalse(inspect_raw_pair(p, NOW)["native_http_attested"])
        self.assertFalse(inspect_raw_pair(p, NOW)["published"])
        for change, expected in (
            ({"observed_at": "2026-11-11T00:00:00Z"}, "RAW_CLOCK_FUTURE_HOLD"),
            ({"list_html_b64": "not-base64!"}, "RAW_BODY_ENCODING_HOLD"),
            ({"list_html_b64": base64.b64encode(b"\xff").decode()}, "RAW_BODY_ENCODING_HOLD"),
            ({"list_url": "https://example.org/event"}, "RAW_URL_EXACT_HOLD"),
        ):
            damaged = dict(p, **change)
            with self.assertRaisesRegex(ValueError, expected):
                inspect_raw_pair(damaged, NOW)
        title = tainex.TITLE
        href = tainex.DETAIL
        for markup in (
            '<script><a href="' + href + '">' + title + '</a></script>',
            ('<a href="' + href + '">' + title + '</a>') * 2,
        ):
            damaged = dict(p, list_html_b64=base64.b64encode(
                markup.encode("utf-8")).decode("ascii"))
            with self.assertRaisesRegex(ValueError, "RAW_LIST_EXACT_ID_TITLE_HOLD"):
                inspect_raw_pair(damaged, NOW)

    def test_hidden_dom_cannot_forge_official_list_detail_identity(self):
        # Synthetic safety regression only; NOT native official evidence.
        for source in ("tainex", "famiticket"):
            packet = raw_pair_packet(source)
            module = REGISTRY[source]["module"]
            href, title = module.DETAIL, module.TITLE
            visible_link = '<a href="' + href + '">' + title + '</a>'
            visible_heading = '<h1>' + title + '</h1>'
            hidden_links = (
                '<a hidden href="' + href + '">' + title + '</a>',
                '<div aria-hidden="true">' + visible_link + '</div>',
                '<div aria-hidden="true"><div></div>' + visible_link + '</div>',
                '<section style="display:none!important">' + visible_link + '</section>',
                '<div class="d-none">' + visible_link + '</div>',
                '<template>' + visible_link + '</template>',
                '<div inert><img src="unused.png">' + visible_link + '</div>',
            )
            hidden_headings = (
                '<h1 hidden>' + title + '</h1>',
                '<div aria-hidden="true">' + visible_heading + '</div>',
                '<section hidden><section></section>' + visible_heading + '</section>',
                '<div style="visibility:hidden">' + visible_heading + '</div>',
                '<template>' + visible_heading + '</template>',
            )
            for hidden in hidden_links:
                bad = dict(packet, list_html_b64=base64.b64encode(
                    hidden.encode("utf-8")).decode("ascii"))
                with self.assertRaisesRegex(ValueError, "RAW_LIST_EXACT_ID_TITLE_HOLD"):
                    inspect_raw_pair(bad, NOW)
                clean = dict(packet, list_html_b64=base64.b64encode(
                    (hidden + visible_link).encode("utf-8")).decode("ascii"))
                self.assertEqual(inspect_raw_pair(clean, NOW)["accepted_fields"], 0)
            for hidden in hidden_headings:
                bad = dict(packet, detail_html_b64=base64.b64encode(
                    hidden.encode("utf-8")).decode("ascii"))
                with self.assertRaisesRegex(ValueError, "RAW_DETAIL_EXACT_TITLE_HOLD"):
                    inspect_raw_pair(bad, NOW)
                clean = dict(packet, detail_html_b64=base64.b64encode(
                    (hidden + visible_heading).encode("utf-8")).decode("ascii"))
                self.assertFalse(inspect_raw_pair(clean, NOW)["native_http_attested"])

    def test_raw_pair_cannot_override_prior_review_lkg(self):
        old = plan([tainex_packet()], as_of=NOW)["review_rows"]
        result = plan([], previous=old, as_of=NOW,
                      raw_pairs=[raw_pair_packet("tainex")])
        self.assertEqual(result["raw_pair_identity_parsed_unattested"], 1)
        self.assertEqual(result["retained_lkg"], 1)
        self.assertEqual(result["new_review"], 0)
        self.assertEqual(result["review_rows"], old)
        self.assertEqual(result["independently_accepted_fields"], 0)


    def test_dynamic_same_source_ids_beyond_frozen_historical_readers(self):
        # Source/Core capability for multiple official namespace IDs.
        # These HTML strings are synthetic, never official native evidence.
        t = raw_pair_packet("tainex")
        t["detail_url"] = "https://www.tainex.com.tw/event/692"
        title_t = "Additional exhibition (synthetic, not verified)"
        t["list_html_b64"] = base64.b64encode(
            ('<a href="/event/692">' + title_t + '</a>').encode()).decode()
        t["detail_html_b64"] = base64.b64encode(
            ('<h1>' + title_t + '</h1>').encode()).decode()
        f = raw_pair_packet("famiticket")
        f["detail_url"] = REGISTRY["famiticket"]["module"].DETAIL + "X"
        title_f = "Additional ticket activity (synthetic, not verified)"
        f["list_html_b64"] = base64.b64encode(
            ('<a href="' + f["detail_url"] + '">' + title_f + '</a>').encode()).decode()
        f["detail_html_b64"] = base64.b64encode(
            ('<h2>' + title_f + '</h2>').encode()).decode()
        r = plan([], as_of=NOW, raw_pairs=[t, f])
        self.assertEqual(r["raw_pair_identity_parsed_unattested"], 2)
        self.assertEqual(r["raw_pair_reviews_unattested"][0]["source_event_id"], "692")
        self.assertEqual(r["raw_pair_reviews_unattested"][1]["source_event_id"],
                         f["detail_url"].split("/")[-1])
        self.assertEqual(r["raw_pair_reviews_unattested"][0]["source_title_unattested"], title_t)
        self.assertEqual(r["raw_pair_reviews_unattested"][1]["source_title_unattested"], title_f)
        self.assertEqual(r["new_review"], 0)
        self.assertEqual(r["independently_accepted_fields"], 0)
        self.assertEqual(r["native_get"], 0)
        self.assertFalse(r["commit_permitted"])

    def test_dynamic_identity_host_namespace_and_duplicate_rejected(self):
        p = raw_pair_packet("tainex")
        for url in ("https://www.famiticket.com.tw/event/691",
                    "https://www.tainex.com.tw:443/event/691",
                    "https://www.tainex.com.tw/event/691?session=1",
                    "https://www.tainex.com.tw/event/691/extra",
                    "https://www.tainex.com.tw/event/abc",
                    "https://www.tainex.com.tw/event/691#frag"):
            with self.assertRaisesRegex(ValueError, "RAW_DETAIL_ID_NAMESPACE_HOLD"):
                inspect_raw_pair(dict(p, detail_url=url), NOW)
        result = plan([], as_of=NOW, raw_pairs=[p, dict(p)])
        self.assertEqual(result["raw_pair_identity_parsed_unattested"], 1)
        self.assertEqual(len(result["rejected"]), 1)
        self.assertIn("RAW_PAIR_DUPLICATE_ID_HOLD", result["rejected"][0]["reason"])
        self.assertEqual(result["new_review"], 0)
        self.assertFalse(result["commit_permitted"])


    def test_conflicting_raw_pairs_are_held_in_any_order_without_changing_lkg(self):
        prior = plan([tainex_packet(), fami_packet()], as_of=NOW)["review_rows"]
        for source, unaffected_source in (("tainex", "famiticket"),
                                          ("famiticket", "tainex")):
            first = raw_pair_packet(source)
            conflict = dict(first)
            # The other copy is still a valid same-ID/title pair, but it
            # disagrees about the exact DETAIL evidence retained for this ID.
            altered_body = base64.b64decode(first["detail_html_b64"]) + b"<p>Other evidence</p>"
            conflict["detail_html_b64"] = base64.b64encode(altered_body).decode("ascii")
            self.assertEqual(inspect_raw_pair(first, NOW)["record_id"],
                             inspect_raw_pair(conflict, NOW)["record_id"])
            unaffected = raw_pair_packet(unaffected_source)
            identical = plan([], previous=prior, as_of=NOW,
                             raw_pairs=[first, unaffected, dict(first)])
            self.assertEqual(identical["raw_pair_reviews_unattested"],
                             [inspect_raw_pair(first, NOW), inspect_raw_pair(unaffected, NOW)])
            self.assertEqual(identical["rejected"],
                             [{"index": "raw:2", "reason": "RAW_PAIR_DUPLICATE_ID_HOLD"}])
            self.assertEqual(identical["review_rows"], prior)
            for group in ((first, dict(first), conflict), (conflict, first, dict(first))):
                with self.subTest(source=source, reversed=group[0] is conflict):
                    result = plan([], previous=prior, as_of=NOW,
                                  raw_pairs=[group[0], unaffected, *group[1:]])
                    self.assertEqual(result["raw_pair_reviews_unattested"],
                                     [inspect_raw_pair(unaffected, NOW)])
                    self.assertEqual(result["raw_pair_identity_parsed_unattested"], 1)
                    self.assertEqual(result["rejected"], [
                        {"index": f"raw:{i}", "reason": "RAW_PAIR_CONFLICTING_ID_HOLD"}
                        for i in (0, 2, 3)
                    ])
                    self.assertEqual(result["review_rows"], prior)
                    self.assertEqual(result["retained_lkg"], 2)
                    for field in ("new_review", "changed_review", "native_get",
                                  "independently_accepted_fields", "published_delta"):
                        self.assertEqual(result[field], 0)
                    self.assertFalse(result["commit_permitted"])


class IsolatedRawByteRetention(unittest.TestCase):
    """Actual disk byte retention, not native HTTP/field attestation."""

    def test_exact_bytes_survive_restart_without_promoting_source_authority(self):
        import hashlib
        for source in ("tainex", "famiticket"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as td:
                packet = raw_pair_packet(source)
                packet["native_http_attested"] = True  # Never trusted.
                packet["published"] = True
                saved = archive_raw_pair(
                    packet, repo_root=td, archive_id="raw-pair-01", as_of=NOW)
                readback = verify_raw_pair_archive(td, "raw-pair-01", NOW)
                self.assertEqual(saved, readback)
                for role in ("list", "detail"):
                    original = base64.b64decode(packet[role + "_html_b64"])
                    actual = (Path(td) / "_isolated_review" / "raw_pairs" /
                              "raw-pair-01" / (role + ".html")).read_bytes()
                    self.assertEqual(actual, original)
                    self.assertEqual(
                        hashlib.sha256(actual).hexdigest(),
                        next(x["sha256"] for x in saved["raw_bodies"]
                             if x["role"] == role.upper()))
                self.assertTrue(saved["raw_html_retention_verified"])
                self.assertFalse(saved["native_http_attested"])
                self.assertFalse(saved["commit_permitted"])
                self.assertFalse(saved["published"])
                self.assertFalse(saved["lkg_promoted"])
                self.assertEqual(saved["independently_accepted_fields"], 0)

    def test_archive_is_write_once_and_fails_closed_on_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            p = raw_pair_packet("tainex")
            archive_raw_pair(p, repo_root=td, archive_id="raw-pair-02", as_of=NOW)
            with self.assertRaisesRegex(ValueError, "RAW_ARCHIVE_REPLAY_OR_COLLISION_HOLD"):
                archive_raw_pair(p, repo_root=td, archive_id="raw-pair-02", as_of=NOW)
            target = Path(td) / "_isolated_review" / "raw_pairs" / "raw-pair-02"
            with (target / "detail.html").open("ab") as stream:
                stream.write(b"tamper")
            with self.assertRaisesRegex(ValueError, "RAW_ARCHIVE_HASH_OR_ID_HOLD"):
                verify_raw_pair_archive(td, "raw-pair-02", NOW)
            (target / "detail.html").write_bytes(
                base64.b64decode(p["detail_html_b64"]))
            manifest_path = target / "manifest.json"
            manifest = __import__("json").loads(manifest_path.read_text())
            manifest["native_http_attested"] = True
            manifest_path.write_text(__import__("json").dumps(manifest))
            with self.assertRaisesRegex(ValueError, "RAW_ARCHIVE_AUTHORITY_HOLD"):
                verify_raw_pair_archive(td, "raw-pair-02", NOW)

    def test_archive_path_and_symlink_cannot_escape_isolation(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as outside:
            p = raw_pair_packet("famiticket")
            for bad_id in ("../docs", "a/b", "", ".hidden", "A", "x" * 65):
                with self.assertRaisesRegex(ValueError, "RAW_ARCHIVE_ID_HOLD"):
                    archive_raw_pair(p, repo_root=td, archive_id=bad_id, as_of=NOW)
            base = Path(td) / "_isolated_review"
            base.symlink_to(outside, target_is_directory=True) if not base.exists() else None
            with self.assertRaisesRegex(ValueError, "RAW_ARCHIVE_SYMLINK_HOLD"):
                archive_raw_pair(p, repo_root=td, archive_id="safe", as_of=NOW)



# Source-claim provider contract tests; these are NOT source coverage or
# official HTTP evidence. Real ruleset refusal and two-host race remain HOLD.
class ProtectedClaimRefProvider(unittest.TestCase):
    SHA = "4d207948526cd6a6e8ecd79ecd1251dcf44b31e8"

    def candidate(self, source, anchor, api):
        # Existing simulated collision tests are not a real Gate release.
        from unittest.mock import patch
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        with patch("scripts.p30_multisource_review_lkg.CLAIM_REAL_ENFORCEMENT_RELEASED", True):
            return reserve_protected_claim(source, anchor, api)

    def test_claim_rest_credential_is_limited_to_protected_source_bucket_refs(self):
        # Real source defect: the previous POST transport accepted arbitrary
        # refs/heads/main or other unprotected branches. This checks that the
        # network boundary rejects unsafe requests BEFORE any HTTP call.
        # It does NOT certify live two-host competition or release native GET.
        from unittest.mock import patch
        from scripts.p30_multisource_review_lkg import GitHubClaimREST
        transport = GitHubClaimREST("controlled-test-token-123456")
        root = "/repos/easonliu714/event_scraper_public/"
        bucket = "refs/heads/source-claims/tainex-b0000001234"
        cases = (
            ("POST", root + "git/refs",
             {"ref": "refs/heads/main", "sha": self.SHA},
             "CLAIM_REST_POST_UNPROTECTED_REF_HOLD"),
            ("POST", root + "git/refs",
             {"ref": "refs/heads/source-claims/validation-b0000001234",
              "sha": self.SHA}, "CLAIM_REST_POST_UNPROTECTED_REF_HOLD"),
            ("POST", root + "git/refs",
             {"ref": bucket, "sha": self.SHA, "force": True},
             "CLAIM_REST_POST_SCOPE_HOLD"),
            ("POST", root + "git/refs",
             {"ref": bucket, "sha": "invalid"},
             "CLAIM_REST_POST_ANCHOR_HOLD"),
            ("GET", root + "contents/docs/data.json", None,
             "CLAIM_REST_GET_SCOPE_HOLD"),
        )
        with patch("urllib.request.build_opener",
                   side_effect=AssertionError("UNAUTHORIZED_HTTP_CALL")):
            for method, path, payload, expected in cases:
                with self.subTest(method=method, path=path, expected=expected):
                    with self.assertRaisesRegex(ValueError, expected):
                        transport(method, path, payload)

    def test_direct_rest_post_cannot_consume_real_source_claim_before_release(self):
        # Real transport-layer defect: a direct valid POST previously bypassed
        # reserve_protected_claim() and could consume a source Claim during HOLD.
        # This is a no-network negative guard, NOT a two-host Claim PASS.
        from unittest.mock import patch
        from scripts.p30_multisource_review_lkg import GitHubClaimREST
        transport = GitHubClaimREST("controlled-test-token-123456")
        root = "/repos/easonliu714/event_scraper_public/git/refs"
        payload = {"ref": "refs/heads/source-claims/tainex-b0000001234",
                   "sha": self.SHA}
        with patch("urllib.request.build_opener",
                   side_effect=AssertionError("SOURCE_CLAIM_HTTP_FORBIDDEN")):
            with self.assertRaisesRegex(
                    ValueError, "CLAIM_REAL_ENFORCEMENT_UNVERIFIED_NO_RESERVATION_HOLD"):
                transport("POST", root, payload)

    def test_unverified_real_gate_never_consumes_claim_or_calls_api(self):
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        class ForbiddenNetwork:
            def __call__(self, method, path, payload):
                raise AssertionError("NO_NETWORK_OR_CLAIM_CONSUMPTION_ALLOWED")
        with self.assertRaisesRegex(
                ValueError, "CLAIM_REAL_ENFORCEMENT_UNVERIFIED_NO_RESERVATION_HOLD"):
            reserve_protected_claim("tainex", self.SHA, ForbiddenNetwork())

    class API:
        def __init__(self, when, sha, rules=True, fail_second=False):
            self.when, self.sha = when, sha
            self.refs = {}
            self.rules = rules
            self.fail_second = fail_second
            self.posts = 0

        def __call__(self, method, path, payload):
            at = self.when
            if path.endswith("/rulesets") and method == "GET":
                return 200, ([{"id": 1}] if self.rules else []), at
            if path.endswith("/rulesets/1") and method == "GET":
                return 200, {
                    "target": "branch", "enforcement": "active",
                    "conditions": {"ref_name": {
                        "include": ["refs/heads/source-claims/*"],
                        "exclude": []}},
                    "bypass_actors": [],
                    "current_user_can_bypass": "never",
                    "rules": [{"type": v} for v in
                              ("update", "deletion", "non_fast_forward")]
                }, at
            if path.endswith("/git/ref/heads/main") and method == "GET":
                return 200, {"object": {"sha": self.sha}}, at
            if path.endswith("/git/refs") and method == "POST":
                self.posts += 1
                ref = payload["ref"]
                if ref in self.refs or (self.fail_second and self.posts == 2):
                    return 422, {"message": "Reference already exists"}, at
                self.refs[ref] = payload["sha"]
                return 201, {"ref": ref, "object": {"sha": payload["sha"]}}, at
            if "/git/ref/heads/source-claims/" in path and method == "GET":
                ref = "refs/" + path.split("/git/ref/", 1)[1]
                if ref not in self.refs:
                    return 404, {}, at
                return 200, {"ref": ref, "object": {"sha": self.refs[ref]}}, at
            raise AssertionError((method, path))

    def test_sliding_six_hour_cross_bucket_exclusion(self):
        from datetime import timedelta
        from scripts.p30_multisource_review_lkg import claim_ref_plan
        start = datetime(2026, 11, 11, 5, 59, tzinfo=timezone.utc)
        first = set(claim_ref_plan("tainex", start))
        # All later starts within six hours, including a UTC bucket boundary,
        # must compete for at least one same ref.
        for minutes in range(0, 360):
            second = set(claim_ref_plan(
                "tainex", start + timedelta(minutes=minutes)))
            self.assertTrue(first & second, minutes)
        self.assertNotEqual(
            claim_ref_plan("tainex", start),
            claim_ref_plan("famiticket", start))

    def test_two_host_collision_cannot_issue_two_claims(self):
        from datetime import timedelta
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        start = datetime(2026, 11, 11, 5, 59, tzinfo=timezone.utc)
        api = self.API(start, self.SHA)
        first = self.candidate("tainex", self.SHA, api)
        self.assertEqual(first["reserved_ref_count"], 2)
        self.assertFalse(first["native_get_allowed"])
        self.assertFalse(first["independent_cross_host_verified"])
        self.assertEqual(len(api.refs), 2)
        api.when = start + timedelta(minutes=2)  # next UTC 6h bucket
        with self.assertRaisesRegex(ValueError, "CLAIM_CREATE_REF_COLLISION"):
            self.candidate("tainex", self.SHA, api)
        self.assertEqual(len(api.refs), 2)

    def test_real_ruleset_scope_exclusion_and_actor_bypass_hold(self):
        # Actual Ruleset 27026973 has one include, no exclusions and
        # current_user_can_bypass=never. Regression protects this authority.
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        when = datetime(2026, 11, 11, tzinfo=timezone.utc)
        for variant, expected in (
            ("excluded_source", "CLAIM_RULESET_SCOPE_GAP_HOLD"),
            ("extra_include", "CLAIM_RULESET_SCOPE_GAP_HOLD"),
            ("actor_bypass", "CLAIM_RULESET_BYPASS_HOLD"),
        ):
            with self.subTest(variant=variant):
                base = self.API(when, self.SHA)
                class AlteredRuleset:
                    def __init__(self):
                        self.posts = 0
                    def __call__(self, method, path, payload):
                        status, data, stamp = base(method, path, payload)
                        if method == "POST":
                            self.posts += 1
                        if path.endswith("/rulesets/1") and method == "GET":
                            if variant == "excluded_source":
                                data["conditions"]["ref_name"]["exclude"] = [
                                    "refs/heads/source-claims/tainex-*"]
                            elif variant == "extra_include":
                                data["conditions"]["ref_name"]["include"].append(
                                    "refs/heads/other/*")
                            else:
                                data["current_user_can_bypass"] = "always"
                        return status, data, stamp
                api = AlteredRuleset()
                with self.assertRaisesRegex(ValueError, expected):
                    self.candidate("tainex", self.SHA, api)
                self.assertEqual(api.posts, 0)

    def test_missing_ruleset_denies_all_create_refs(self):
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        api = self.API(datetime(2026, 11, 11, tzinfo=timezone.utc),
                       self.SHA, rules=False)
        with self.assertRaisesRegex(ValueError, "CLAIM_RULESET_NOT_EXACTLY_ONE"):
            self.candidate("tainex", self.SHA, api)
        self.assertEqual(api.posts, 0)

    def test_partial_reservation_is_never_released_or_promoted(self):
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        api = self.API(datetime(2026, 11, 11, tzinfo=timezone.utc),
                       self.SHA, fail_second=True)
        with self.assertRaisesRegex(ValueError, "CLAIM_CREATE_REF_COLLISION"):
            self.candidate("tainex", self.SHA, api)
        self.assertEqual(api.posts, 2)
        self.assertEqual(len(api.refs), 1)
        self.assertTrue(next(iter(api.refs)).startswith(
            "refs/heads/source-claims/tainex-b"))

    def test_main_head_drift_denies_before_create(self):
        from scripts.p30_multisource_review_lkg import reserve_protected_claim
        api = self.API(datetime(2026, 11, 11, tzinfo=timezone.utc),
                       "a" * 40)
        with self.assertRaisesRegex(ValueError, "CLAIM_ANCHOR_MAIN_DRIFT"):
            self.candidate("tainex", self.SHA, api)
        self.assertEqual(api.posts, 0)



class TaiNEXNativeP0Collector(unittest.TestCase):
    """Source-specific transport safety, NOT official capture or SOURCE_READY."""

    def test_owner_hold_prevents_all_official_requests_and_claim_consumption(self):
        from scripts.p30_multisource_review_lkg import tainex_native_capture_once
        calls = []
        def forbidden_get(url):
            calls.append(url)
            raise AssertionError("OFFICIAL_GET_MUST_NOT_OCCUR")
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(
                    ValueError, "TAINEX_OWNER_NATIVE_GET_NOT_RELEASED_HOLD"):
                tainex_native_capture_once(
                    claim={"source": "tainex", "native_get_allowed": True,
                           "independent_cross_host_verified": True,
                           "source_policy_verified": True,
                           "source_request_budget": 3,
                           "cleanup_allowed": False},
                    repo_root=directory, archive_id="tainex-test",
                    transport=forbidden_get)
        self.assertEqual(calls, [])

    def test_future_owner_release_cannot_inject_http_or_skip_robots_delay(self):
        # Even a future separately approved release must not accept a fake
        # transport or no-op sleep from a caller; no official GET occurs here.
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as source
        with tempfile.TemporaryDirectory() as directory:
            for kwargs in (
                    {"transport": lambda url: (_ for _ in ()).throw(
                        AssertionError("INJECTED_GET_MUST_NOT_RUN"))},
                    {"pause": lambda seconds: None}):
                with self.subTest(injection=tuple(kwargs)):
                    with patch.object(source, "TAINEX_OWNER_LIVE_GET_RELEASED", True):
                        with self.assertRaisesRegex(
                                ValueError, "TAINEX_LIVE_IO_INJECTION_HOLD"):
                            source.tainex_native_capture_once(
                                claim={}, repo_root=directory,
                                archive_id="not-created", **kwargs)
            self.assertFalse((Path(directory) / "_isolated_review").exists())

    def test_robots_and_http_receipt_fail_closed_before_detail(self):
        from scripts.p30_multisource_review_lkg import (
            _tainex_robots_delay, _tainex_verified_response)
        self.assertEqual(_tainex_robots_delay(
            b"User-agent: *\nDisallow:\nCrawl-delay: 12\n"), 12)
        # Security regression: Python RobotFileParser ignores fractional
        # Crawl-delay instead of enforcing it. Never silently use 10s.
        for declared in (b"30.5", b"bogus", b"-1"):
            with self.subTest(declared=declared):
                with self.assertRaisesRegex(
                        ValueError, "TAINEX_ROBOTS_DELAY_FORMAT_HOLD"):
                    _tainex_robots_delay(
                        b"User-agent: *\nDisallow:\nCrawl-delay: " +
                        declared + b"\n")
        # Production policy gap: Request-rate is a real robots directive.
        # A 1/60 policy must not be treated as the default 10-second delay.
        self.assertEqual(_tainex_robots_delay(
            b"User-agent: *\nDisallow:\nRequest-rate: 1/60\n"), 60)
        self.assertEqual(_tainex_robots_delay(
            b"User-agent: *\nDisallow:\nCrawl-delay: 15\n"
            b"Request-rate: 2/90\n"), 45)
        self.assertEqual(_tainex_robots_delay(
            b"User-agent: EventRadarSourceReview\nRequest-rate: 1/75\n"
            b"\nUser-agent: *\nRequest-rate: 1/120\n"), 75)
        for bad_rate in (b"bogus", b"1.5/60", b"0/60", b"1/0",
                         b"999999999/1"):
            with self.subTest(request_rate=bad_rate):
                with self.assertRaisesRegex(
                        ValueError, "TAINEX_ROBOTS_RATE_FORMAT_HOLD"):
                    _tainex_robots_delay(
                        b"User-agent: *\nDisallow:\nRequest-rate: " +
                        bad_rate + b"\n")
        with self.assertRaisesRegex(ValueError, "TAINEX_ROBOTS_RATE_HOLD"):
            _tainex_robots_delay(
                b"User-agent: *\nDisallow:\nRequest-rate: 1/301\n")
        with self.assertRaisesRegex(ValueError, "TAINEX_ROBOTS_DISALLOW_HOLD"):
            _tainex_robots_delay(
                b"User-agent: *\nDisallow: /event\n")
        with self.assertRaisesRegex(ValueError, "TAINEX_ROBOTS_DIRECTIVES_MISSING_HOLD"):
            _tainex_robots_delay(b"unverified")
        from scripts.p30_multisource_review_lkg import TAINEX_ROBOTS
        stamp = datetime.now(timezone.utc).isoformat()
        for status, url, expected in (
            (403, TAINEX_ROBOTS, "HTTP_STATUS"),
            (429, TAINEX_ROBOTS, "HTTP_STATUS"),
            (200, "https://other.invalid/robots.txt", "REDIRECT_OR_URL"),
        ):
            with self.subTest(status=status, url=url):
                with self.assertRaisesRegex(ValueError, expected):
                    _tainex_verified_response(
                        {"status": status, "url": url,
                         "content_type": "text/plain",
                         "body": b"User-agent: *\nDisallow:\n",
                         "observed_at": stamp},
                        TAINEX_ROBOTS, "ROBOTS")


    def test_live_list_selects_new_id_and_rechecks_detail_robots(self):
        # Product regression: LIST can advance beyond historical /event/691.
        # Local HTML is synthetic; this does NOT count as official source bytes.
        from scripts.p30_multisource_review_lkg import (
            _tainex_select_list_detail, _tainex_robots_delay,
            _tainex_bounded_http_get, REGISTRY)
        listing = REGISTRY["tainex"]["module"].LIST
        raw = (b'<a href="/event/692">Current Exhibition</a>'
               b'<a href="/event/693">Other Exhibition</a>')
        detail = _tainex_select_list_detail(raw, listing)
        self.assertEqual(detail, "https://www.tainex.com.tw/event/692")
        with self.assertRaisesRegex(ValueError, "TAINEX_ROBOTS_DISALLOW_HOLD"):
            _tainex_robots_delay(
                b"User-agent: *\nDisallow: /event/692\n", detail)
        self.assertEqual(_tainex_robots_delay(
            b"User-agent: *\nDisallow:\n", detail), 10)
        for bad, reason in (
            (b'<a href="/event/692">One</a><a href="/event/692">Two</a>',
             "TAINEX_LIST_DUPLICATE_ID_HOLD"),
            (b'<a href="https://evil.invalid/event/692">Wrong</a>',
             "TAINEX_LIST_NO_CANONICAL_EVENT_HOLD"),
            (b'<a href="/event/692?token=1">Wrong</a>',
             "TAINEX_LIST_NO_CANONICAL_EVENT_HOLD"),
            (b'<a href="/event/692"></a>', "TAINEX_LIST_TITLE_HOLD"),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError, reason):
                    _tainex_select_list_detail(bad, listing)

    def test_partial_http_429_keeps_exact_list_receipt_without_detail(self):
        # A real 429 must remain inspectable after a failed attempt; this
        # exercises the durable local journal only, never an official GET.
        from scripts.p30_multisource_review_lkg import (
            _tainex_attempt_directory, _tainex_journal_get,
            REGISTRY)
        with tempfile.TemporaryDirectory() as directory:
            attempt = _tainex_attempt_directory(directory, "partial-429")
            url = REGISTRY["tainex"]["module"].LIST
            calls = []
            def denied_get(requested):
                calls.append(requested)
                return {"status": 429, "url": requested,
                        "content_type": "text/html", "body": b"rate limited",
                        "observed_at": datetime.now(timezone.utc).isoformat()}
            with self.assertRaisesRegex(ValueError, "TAINEX_LIST_HTTP_STATUS_HOLD"):
                _tainex_journal_get(attempt, "LIST", url, denied_get)
            self.assertEqual(calls, [url])
            self.assertTrue((attempt / "list.intent.json").exists())
            raw = (attempt / "list.body").read_bytes()
            self.assertEqual(raw, b"rate limited")
            receipt = json.loads((attempt / "list.receipt.json").read_text("utf-8"))
            self.assertEqual(receipt["http_status"], 429)
            self.assertFalse(receipt["native_source_accepted"])
            self.assertEqual(receipt["body_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertFalse((attempt / "detail.intent.json").exists())
            with self.assertRaisesRegex(ValueError, "TAINEX_ATTEMPT_REPLAY_HOLD"):
                _tainex_attempt_directory(directory, "partial-429")

    def test_directory_fsync_precedes_get_and_failure_blocks_get(self):
        # Crash durability regression; no official GET, Claim or SOURCE_READY.
        import os
        from unittest.mock import patch
        from scripts.p30_multisource_review_lkg import (
            _tainex_attempt_directory, _tainex_journal_get,
            _tainex_sync_directory, TAINEX_ROBOTS)
        if (os.name != "posix" or not hasattr(os, "O_DIRECTORY")
                or not hasattr(os, "O_NOFOLLOW")):
            self.skipTest("POSIX directory fsync required; live GET stays HOLD")
        with tempfile.TemporaryDirectory() as directory:
            attempt = _tainex_attempt_directory(directory, "durable-intent")
            order = []
            def synced(path):
                order.append("directory_fsync")
                _tainex_sync_directory(path)
            def crashed(_):
                order.append("transport")
                raise OSError("simulated transport loss")
            with patch("scripts.p30_multisource_review_lkg._tainex_sync_directory",
                       side_effect=synced):
                with self.assertRaisesRegex(OSError, "simulated transport loss"):
                    _tainex_journal_get(attempt, "ROBOTS", TAINEX_ROBOTS, crashed)
            self.assertEqual(order, ["directory_fsync", "transport"])
            self.assertTrue((attempt / "robots.intent.json").exists())
            self.assertFalse((attempt / "robots.receipt.json").exists())
            denied = _tainex_attempt_directory(directory, "sync-denied")
            calls = []
            with patch("scripts.p30_multisource_review_lkg._tainex_sync_directory",
                       side_effect=ValueError("TAINEX_DIRECTORY_FSYNC_HOLD")):
                with self.assertRaisesRegex(ValueError, "TAINEX_DIRECTORY_FSYNC_HOLD"):
                    _tainex_journal_get(
                        denied, "ROBOTS", TAINEX_ROBOTS,
                        lambda url: calls.append(url))
            self.assertEqual(calls, [])
            self.assertTrue((denied / "robots.intent.json").exists())
            self.assertFalse((denied / "robots.body").exists())

    def test_transport_crash_retains_pre_get_intent_without_forged_receipt(self):
        from scripts.p30_multisource_review_lkg import (
            _tainex_attempt_directory, _tainex_journal_get, TAINEX_ROBOTS)
        with tempfile.TemporaryDirectory() as directory:
            attempt = _tainex_attempt_directory(directory, "crash-before-response")
            def crashed(_):
                raise OSError("simulated transport loss")
            with self.assertRaises(OSError):
                _tainex_journal_get(attempt, "ROBOTS", TAINEX_ROBOTS, crashed)
            intent = json.loads((attempt / "robots.intent.json").read_text("utf-8"))
            self.assertEqual(intent["url"], TAINEX_ROBOTS)
            self.assertFalse(intent["native_source_accepted"])
            self.assertFalse((attempt / "robots.body").exists())
            self.assertFalse((attempt / "robots.receipt.json").exists())



    def test_restart_rechecks_retained_list_detail_identity_without_network(self):
        from datetime import timedelta
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as bridge

        cases = (
            ("matching", 200, b"<h1>Fixture exhibition</h1>",
             "REVIEW_RAW_PAIR_IDENTITY_ONLY", None),
            ("wrong-title", 200, b"<h1>Another fixture exhibition</h1>",
             "HOLD_RAW_PAIR_IDENTITY", "RAW_DETAIL_EXACT_TITLE_HOLD"),
            ("rate-limit", 429, b"Rate limited",
             "NOT_EVALUATED", "NO_COMPLETE_HTTP_200_PAIR"),
            ("empty-forbidden", 403, b"",
             "NOT_EVALUATED", "NO_COMPLETE_HTTP_200_PAIR"),
            ("empty-rate-limit", 429, b"",
             "NOT_EVALUATED", "NO_COMPLETE_HTTP_200_PAIR"),
            ("empty-success", 200, b"", None, None),
        )
        as_of = datetime.now(timezone.utc) - timedelta(minutes=1)
        for case, status, detail_body, decision, reason in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                attempt = bridge._tainex_attempt_directory(directory, case)
                list_url = REGISTRY["tainex"]["module"].LIST
                detail_url = list_url + "/692"
                transactions = (
                    ("ROBOTS", bridge.TAINEX_ROBOTS, 200, "text/plain",
                     b"User-agent: *\nDisallow:\n"),
                    ("LIST", list_url, 200, "text/html",
                     b'<a href="/event/692">Fixture exhibition</a>'),
                    ("DETAIL", detail_url, status, "text/html", detail_body),
                )
                transport_calls = []
                for index, (role, url, code, media, body) in enumerate(transactions):
                    stamp = as_of + timedelta(seconds=11 * index)

                    def offline_transport(requested):
                        self.assertEqual(requested, url)
                        transport_calls.append(requested)
                        return {"url": requested, "status": code, "content_type": media,
                                "body": body, "observed_at": stamp.isoformat()}

                    with patch.object(bridge, "datetime", wraps=datetime) as clock:
                        clock.now.return_value = stamp
                        if code == 200 and not body:
                            with self.assertRaisesRegex(ValueError, "TAINEX_DETAIL_BODY_HOLD"):
                                bridge._tainex_journal_get(attempt, role, url, offline_transport)
                        elif code == 200:
                            bridge._tainex_journal_get(attempt, role, url, offline_transport)
                        else:
                            with self.assertRaisesRegex(
                                    ValueError, "TAINEX_DETAIL_HTTP_STATUS_HOLD"):
                                bridge._tainex_journal_get(attempt, role, url, offline_transport)

                with patch.object(bridge, "_tainex_bounded_http_get",
                                  side_effect=AssertionError("Restart must never use HTTP")) as http:
                    if case == "empty-success":
                        with self.assertRaisesRegex(ValueError, "TAINEX_RESTART_BODY_HOLD"):
                            bridge.verify_tainex_attempt_after_restart(directory, case)
                        http.assert_not_called()
                        self.assertEqual(len(transport_calls), 3)
                        continue
                    receipt = bridge.verify_tainex_attempt_after_restart(directory, case)
                    http.assert_not_called()
                self.assertEqual(len(transport_calls), 3)
                if not detail_body:
                    self.assertEqual(receipt["completed"][-1]["body_sha256"],
                                     hashlib.sha256(b"").hexdigest())
                    self.assertEqual(receipt["incomplete_roles"], [])
                self.assertEqual([r["http_status"] for r in receipt["completed"]],
                                 [200, 200, status])
                self.assertEqual(receipt["pair_identity"]["decision"], decision)
                self.assertEqual(receipt["pair_identity"]["reason"], reason)
                self.assertEqual(receipt["pair_identity"].get("source_event_id"),
                                 "692" if case == "matching" else None)
                self.assertEqual(receipt["native_get_replayed"], 0)
                self.assertEqual(receipt["accepted_fields"], 0)
                for flag in ("claim_consumption_verified", "native_http_attested",
                             "source_ready", "published", "commit_permitted"):
                    self.assertFalse(receipt[flag])

    def test_restart_rejects_ambiguous_or_noncanonical_journal_values(self):
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as bridge

        cases = (
            ("boolean-count", "receipt", {"body_bytes": False}, None,
             "TAINEX_RESTART_RECEIPT_HASH_HOLD"),
            ("float-count", "receipt", {"body_bytes": 0.0}, None,
             "TAINEX_RESTART_RECEIPT_HASH_HOLD"),
            ("informational-status", "receipt", {"http_status": 103}, None,
             "TAINEX_RESTART_RECEIPT_HASH_HOLD"),
            ("out-of-range-status", "receipt", {"http_status": 600}, None,
             "TAINEX_RESTART_RECEIPT_HASH_HOLD"),
            ("duplicate-count", "receipt", {}, '"body_bytes": 1,',
             "TAINEX_RESTART_JSON_SCHEMA_HOLD"),
            ("duplicate-role", "intent", {}, '"role": "LIST",',
             "TAINEX_RESTART_JSON_SCHEMA_HOLD"),
            ("non-json-constant", "receipt", {}, '"extra": NaN,',
             "TAINEX_RESTART_JSON_SCHEMA_HOLD"),
        )
        for name, member, updates, prefix, reason in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as directory:
                attempt = bridge._tainex_attempt_directory(directory, name)

                def offline_denial(url):
                    return {"url": url, "status": 429, "content_type": "text/plain",
                            "body": b"", "observed_at": datetime.now(timezone.utc).isoformat()}

                with self.assertRaisesRegex(ValueError, "TAINEX_ROBOTS_HTTP_STATUS_HOLD"):
                    bridge._tainex_journal_get(attempt, "ROBOTS", bridge.TAINEX_ROBOTS,
                                               offline_denial)
                audit = bridge.verify_tainex_attempt_after_restart(directory, name)
                self.assertEqual([r["http_status"] for r in audit["completed"]], [429])
                self.assertEqual(audit["native_get_replayed"], 0)
                journal = attempt / ("robots." + member + ".json")
                obj = json.loads(journal.read_text("utf-8"))
                obj.update(updates)
                raw = json.dumps(obj)
                if prefix is not None:
                    raw = "{" + prefix + raw[1:]
                journal.write_text(raw + "\n", encoding="utf-8")

                with patch.object(bridge, "_tainex_bounded_http_get",
                                  side_effect=AssertionError("Restart must never use HTTP")) as http:
                    with self.assertRaisesRegex(ValueError, reason):
                        bridge.verify_tainex_attempt_after_restart(directory, name)
                    http.assert_not_called()

    def test_real_process_exit_and_fresh_restart_audit_never_replays_get(self):
        """Actual os._exit after fsynced intent; no simulated exception or HTTP."""
        import os
        import subprocess
        import sys
        from scripts.p30_multisource_review_lkg import (
            _tainex_attempt_directory, verify_tainex_attempt_after_restart)
        if (os.name != "posix" or not hasattr(os, "O_DIRECTORY")
                or not hasattr(os, "O_NOFOLLOW")):
            self.skipTest("POSIX fsync host required; native GET remains HOLD")
        with tempfile.TemporaryDirectory() as directory:
            attempt = _tainex_attempt_directory(directory, "real-process-exit")
            # The child exits from the transport call without creating a
            # response. The durable intent must be independently readable.
            code = (
                "import os,sys\n"
                "from pathlib import Path\n"
                "from scripts.p30_multisource_review_lkg import "
                "_tainex_journal_get, TAINEX_ROBOTS\n"
                "_tainex_journal_get(Path(sys.argv[1]), 'ROBOTS', "
                "TAINEX_ROBOTS, lambda url: os._exit(73))\n"
            )
            child = subprocess.run(
                [sys.executable, "-c", code, str(attempt)],
                cwd=Path(__file__).resolve().parents[2],
                capture_output=True, text=True, timeout=15, check=False)
            self.assertEqual(child.returncode, 73, child.stderr)
            audit = verify_tainex_attempt_after_restart(
                directory, "real-process-exit")
            self.assertEqual(audit["completed"], [])
            self.assertEqual(audit["incomplete_roles"], ["ROBOTS"])
            self.assertEqual(audit["pair_identity"]["decision"], "NOT_EVALUATED")
            self.assertEqual(audit["native_get_replayed"], 0)
            self.assertFalse(audit["source_ready"])
            self.assertFalse(audit["native_http_attested"])
            self.assertFalse(audit["commit_permitted"])
            self.assertFalse((attempt / "robots.body").exists())
            with self.assertRaisesRegex(ValueError, "TAINEX_ATTEMPT_REPLAY_HOLD"):
                _tainex_attempt_directory(directory, "real-process-exit")
            # Tampering with the intent after restart cannot create authority.
            intent = attempt / "robots.intent.json"
            data = json.loads(intent.read_text("utf-8"))
            data["url"] = "https://other.invalid/robots.txt"
            intent.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "TAINEX_RESTART_INTENT_HOLD"):
                verify_tainex_attempt_after_restart(
                    directory, "real-process-exit")


    def test_direct_native_http_transport_requires_both_real_release_gates(self):
        """Actual production GET function cannot bypass either release gate."""
        from unittest.mock import patch
        from scripts.p30_multisource_review_lkg import (
            _tainex_bounded_http_get, TAINEX_ROBOTS)
        # No urllib request may be constructed/opened in any denied case.
        with patch("urllib.request.build_opener") as opener, \
             patch("urllib.request.urlopen") as urlopen:
            for claim_released, source_released in (
                    (False, False), (True, False), (False, True)):
                with self.subTest(claim=claim_released, source=source_released):
                    with patch("scripts.p30_multisource_review_lkg.CLAIM_REAL_ENFORCEMENT_RELEASED",
                               claim_released), \
                         patch("scripts.p30_multisource_review_lkg.TAINEX_OWNER_LIVE_GET_RELEASED",
                               source_released):
                        with self.assertRaisesRegex(
                                ValueError, "TAINEX_NATIVE_TRANSPORT_RELEASE_HOLD"):
                            _tainex_bounded_http_get(TAINEX_ROBOTS)
            opener.assert_not_called()
            urlopen.assert_not_called()





class TaiNEXA2IntegratedAdmission(unittest.TestCase):
    def test_sliding_boundary_starts_at_last_possible_or_response_not_reservation(self):
        from scripts.p30_multisource_review_lkg import TaiNEXA2Ledger
        with tempfile.TemporaryDirectory() as d, TaiNEXA2Ledger(d) as j:
            def start(g, at, last):
                j.intent(grant=g, seq=0, now_lower=at, possible_at=at+2,
                         expires_at=at+60, imported_last=last)
            with self.assertRaisesRegex(ValueError, "UNKNOWN_PRIOR_HISTORY"):
                start("a"*64, 24000, None)
            with self.assertRaisesRegex(ValueError, "SIX_HOUR_LAST_ATTEMPT"):
                start("a"*64, 24000, 2401)
            self.assertEqual(j.rows(), [])
            start("a"*64, 24001, 2401)
            j.complete("a"*64, 0, "c"*64, 24010, False)
            with self.assertRaisesRegex(ValueError, "SIX_HOUR_LAST_ATTEMPT"):
                start("b"*64, 45609, 2401)
            start("b"*64, 45610, 2401)
            self.assertEqual([r["possible_at"] for r in j.rows()], [24003, 45612])

    def test_crash_on_the_candidate_entry_and_readback_cannot_replay(self):
        import os
        from scripts.p30_multisource_review_lkg import (
            tainex_native_capture_once, verify_tainex_a2_rehearsal)
        with tempfile.TemporaryDirectory() as d:
            pid = os.fork()
            if pid == 0:
                tainex_native_capture_once(claim=None, repo_root=d, archive_id=None,
                                           a2_rehearsal="crash")
                os._exit(91)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 73)
            row = tainex_native_capture_once(claim=None, repo_root=d, archive_id=None,
                                            a2_rehearsal="recover")
            raw = json.dumps(row, sort_keys=True).encode()
            self.assertFalse(verify_tainex_a2_rehearsal(
                raw, hashlib.sha256(raw).hexdigest())["native_get_allowed"])
            with self.assertRaisesRegex(ValueError, "HANDOFF_DIGEST"):
                verify_tainex_a2_rehearsal(raw, "0"*64)
            with self.assertRaisesRegex(ValueError, "PENDING_CONSUMED_NO_REPLAY"):
                tainex_native_capture_once(claim=None, repo_root=d, archive_id=None,
                                           a2_rehearsal="crash")

    def test_completed_step_does_not_allow_continuation_in_a_new_process_session(self):
        from scripts.p30_multisource_review_lkg import TaiNEXA2Ledger
        with tempfile.TemporaryDirectory() as d:
            with TaiNEXA2Ledger(d) as j:
                j.intent(grant="a"*64, seq=0, now_lower=24000, possible_at=24002,
                         expires_at=24100, imported_last=2400)
                j.complete("a"*64, 0, "b"*64, 24010, True)
            with TaiNEXA2Ledger(d) as reopened:
                with self.assertRaisesRegex(ValueError, "NO_CONTINUATION"):
                    reopened.intent(grant="a"*64, seq=1, now_lower=24020, possible_at=24021,
                                    expires_at=24100, imported_last=2400)
                with self.assertRaisesRegex(ValueError, "CONSUMED_GRANT_NO_REPLAY"):
                    reopened.intent(grant="a"*64, seq=0, now_lower=24020, possible_at=24021,
                                    expires_at=24100, imported_last=2400)

    def test_native_transport_rejects_ambient_proxy_before_constructing_opener(self):
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as src
        with (patch.object(src, "TAINEX_OWNER_LIVE_GET_RELEASED", True),
                patch.object(src, "CLAIM_REAL_ENFORCEMENT_RELEASED", True),
                patch.object(src, "TAINEX_A2_LIVE_PROVIDER", object()),
                patch("urllib.request.build_opener") as opener):
            for proxy in ("https", "http", "all"):
                with self.subTest(proxy=proxy), patch("urllib.request.getproxies",
                        return_value={proxy: "http://proxy.invalid", "no": "tainex.com.tw"}):
                    with self.assertRaisesRegex(ValueError, "TAINEX_UNATTESTED_PROXY_HOLD"):
                        src._tainex_bounded_http_get(src.TAINEX_ROBOTS)
            opener.assert_not_called()

    def test_ambient_proxy_does_not_acquire_live_provider_or_consume_grant(self):
        from unittest.mock import patch, Mock
        from scripts import p30_multisource_review_lkg as src
        provider = Mock()
        with (patch.object(src, "TAINEX_A2_LIVE_PROVIDER", provider),
                patch("urllib.request.getproxies", return_value={"https": "http://proxy.invalid"})):
            with self.assertRaisesRegex(ValueError, "TAINEX_UNATTESTED_PROXY_HOLD"):
                src._tainex_a2_verified_native(None, None, None)
        provider.assert_not_called()

    def test_native_transport_does_not_reenable_ambient_proxy_when_opening(self):
        from unittest.mock import MagicMock, patch
        from urllib.request import ProxyHandler
        from scripts import p30_multisource_review_lkg as src
        with (patch.object(src, "TAINEX_OWNER_LIVE_GET_RELEASED", True),
                patch.object(src, "CLAIM_REAL_ENFORCEMENT_RELEASED", True),
                patch.object(src, "TAINEX_A2_LIVE_PROVIDER", object()),
                patch("urllib.request.getproxies", return_value={"no": "localhost"}),
                patch("urllib.request.build_opener") as opener):
            reply = MagicMock()
            reply.__enter__.return_value = reply
            reply.status = 200
            reply.geturl.return_value = src.TAINEX_ROBOTS
            reply.headers = {"Content-Type": "text/plain"}
            reply.read.return_value = b"User-agent: *\nDisallow: /"
            opener.return_value.open.return_value = reply
            result = src._tainex_bounded_http_get(src.TAINEX_ROBOTS)
            handlers = [h for h in opener.call_args.args if isinstance(h, ProxyHandler)]
            self.assertEqual([h.proxies for h in handlers], [{}])
            self.assertEqual((result["url"], result["status"]), (src.TAINEX_ROBOTS, 200))
            opener.return_value.open.assert_called_once()

    def test_legacy_release_flags_and_caller_dict_are_not_a_provider(self):
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as src
        claim = {"source": "tainex", "native_get_allowed": True,
                 "independent_cross_host_verified": True, "source_policy_verified": True,
                 "source_request_budget": 3, "cleanup_allowed": False}
        with tempfile.TemporaryDirectory() as d, patch.object(src, "TAINEX_OWNER_LIVE_GET_RELEASED", True), (
                patch.object(src, "CLAIM_REAL_ENFORCEMENT_RELEASED", True)):
            with self.assertRaisesRegex(ValueError, "A2_NATIVE_PROVIDER_NOT_CONFIGURED"):
                src.tainex_native_capture_once(claim=claim, repo_root=d, archive_id="never")
            with self.assertRaisesRegex(ValueError, "A2_NATIVE_PROVIDER_NOT_CONFIGURED"):
                src._tainex_bounded_http_get(src.TAINEX_ROBOTS)
            self.assertEqual(list(Path(d).iterdir()), [])


class Tourism7778Candidate(unittest.TestCase):
    # Synthetic record in the documented EventList shape. It is not a capture.
    EVENT_ID = "Event_A15010000H_999999"
    URL = "https://media.taiwan.net.tw/zh-tw/portal/travel/details/event_a15010000h_999999"
    LIST = """<EventList xmlns="https://media.taiwan.net.tw/standard/schema/2.0">
      <UpdateTime>2026-12-12T08:00:00+08:00</UpdateTime>
      <Events><Event><EventID>Event_A15010000H_999999</EventID>
      <EventName>測試市集</EventName><StartDateTime>2026-12-13T10:00:00+08:00</StartDateTime>
      <EndDateTime>2026-12-13T15:45:00+08:00</EndDateTime>
      <EventStatus>EventScheduled</EventStatus><UpdateTime>2026-12-11T08:00:00+08:00</UpdateTime>
      <PostalAddress><City>臺北市</City><Town>中正區</Town><StreetAddress>測試路1號</StreetAddress></PostalAddress>
      </Event></Events></EventList>""".encode()
    DETAIL = """<main><p>ID: Event_A15010000H_999999</p><h1>測試市集</h1>
      <dl><dt>郵政地址</dt><dd>100 臺北市中正區測試路1號</dd>
      <dt>活動起始日期時間</dt><dd>2026-12-13 10:00</dd>
      <dt>活動結束日期時間</dt><dd>2026-12-13 15:45</dd>
      <dt>活動狀態</dt><dd>活動照期舉行</dd></dl></main>""".encode()

    def _manifest(self, *, listing=None, detail=None):
        import hashlib

        listing = self.LIST if listing is None else listing
        detail = self.DETAIL if detail is None else detail
        return {"event_id": self.EVENT_ID, "detail_url": self.URL,
                "as_of": "2026-12-12T15:00:00+08:00",
                "list_file": "EventList.xml", "detail_file": "detail.html",
                "list_sha256": hashlib.sha256(listing).hexdigest(),
                "detail_sha256": hashlib.sha256(detail).hexdigest()}

    def test_tourism_pair_has_attribution_period_and_candidate_fields_not_publication(self):
        from scripts import p30_multisource_review_lkg as src

        manifest = self._manifest()
        flags = {k: manifest[k] for k in ("event_id", "detail_url", "list_sha256", "detail_sha256")}
        plan = src.tourism_7778_review(listing=self.LIST, detail=self.DETAIL,
                   as_of=src.utc(manifest["as_of"]), **flags)
        row, = plan["review_rows"]
        self.assertEqual(row["_candidate"]["record_id"], "TOURISM7778:" + self.EVENT_ID)
        self.assertEqual(row["_candidate"]["period_end_at"], "2026-12-13T07:45:00+00:00")
        self.assertEqual((row["location"], row["date"], row["price"]),
                         ("臺北市中正區測試路1號", "未確認", "未確認"))
        self.assertEqual(plan["catalogue"], "https://data.gov.tw/dataset/7778")
        self.assertIn("交通部觀光署", plan["attribution"])
        self.assertEqual(plan["independently_accepted_fields"], 0)
        self.assertEqual((plan["native_get"], plan["published_delta"]), (0, 0))
        self.assertFalse(plan["source_ready"])

    def test_tourism_file_cli_preserves_last_candidate_when_new_evidence_conflicts(self):
        import contextlib
        import io
        import os
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as src

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            manifest = root / "manifest.json"
            out = root / "_isolated_review" / "tourism" / "review.json"
            (root / "EventList.xml").write_bytes(self.LIST)
            (root / "detail.html").write_bytes(self.DETAIL)
            manifest.write_text(json.dumps(self._manifest()), encoding="utf-8")
            argv = ["bridge", "--tourism-7778", "--input", str(manifest), "--output", str(out)]
            old_cwd = Path.cwd()
            try:
                os.chdir(root)
                with patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(src.main(), 0)
                    good = out.read_bytes()
                    import hashlib
                    with self.assertRaisesRegex(ValueError, "ORIGINAL_SHA"):
                        src.main()
                    argv.extend(["--previous-sha256", hashlib.sha256(good).hexdigest()])
                    self.assertEqual(src.main(), 0)
                    self.assertEqual(out.read_bytes(), good)
                    conflict = self.DETAIL.replace(b"15:45", b"16:45")
                    (root / "detail.html").write_bytes(conflict)
                    manifest.write_text(json.dumps(self._manifest(detail=conflict)), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "DETAIL_PERIOD_MISMATCH"):
                        src.main()
                    self.assertEqual(out.read_bytes(), good)
                    self.assertFalse((root / "docs").exists())
            finally:
                os.chdir(old_cwd)

    def test_tourism_rejects_wrong_or_hidden_detail_and_non_live_list(self):
        from scripts import p30_multisource_review_lkg as src

        cases = [
            (self.LIST, self.DETAIL.replace(b"999999", b"999998"), "DETAIL_IDENTITY"),
            (self.LIST, b"<div hidden>" + self.DETAIL + b"</div>", "DETAIL_IDENTITY"),
            (self.LIST.replace(b"</Events>", self.LIST.split(b"<Events>", 1)[1].split(b"</Events>", 1)[0] + b"</Events>"),
             self.DETAIL, "LIST_IDENTITY"),
            (self.LIST.replace(b"EventScheduled", b"EventCancelled"), self.DETAIL, "STATUS_NOT_CONFIRMED"),
            (b"<!DOCTYPE EventList [<!ENTITY payload 'x'>]>" + self.LIST, self.DETAIL, "XML_DECLARATION"),
        ]
        for listing, detail, error in cases:
            m = self._manifest(listing=listing, detail=detail)
            flags = {k: m[k] for k in ("event_id", "detail_url", "list_sha256", "detail_sha256")}
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                src.tourism_7778_review(listing=listing, detail=detail,
                                       as_of=src.utc(m["as_of"]), **flags)
        m = self._manifest()
        flags = {k: m[k] for k in ("event_id", "detail_url", "list_sha256", "detail_sha256")}
        for later in ("2026-12-13T16:00:00+08:00", "2026-12-14T15:00:00+08:00"):
            with self.assertRaisesRegex(ValueError, "INACTIVE_OR_SNAPSHOT_STALE"):
                src.tourism_7778_review(listing=self.LIST, detail=self.DETAIL,
                                       as_of=src.utc(later), **flags)


class NTPC123038Candidate(unittest.TestCase):
    IDS = "a" * 32

    def _inputs(self, *, author="新北市立圖書館", active_end="12/30/2026"):
        import csv
        import hashlib
        import io
        from scripts import p30_multisource_review_lkg as src

        out = io.StringIO(newline="")
        row = {"id":self.IDS, "title":"合成展覽", "activeDate":"12/01/2026",
               "activeEndDate":active_end, "className":"藝文休閒", "author":author,
               "place":"示範展覽室", "address":"新北市板橋區測試路1號",
               "aboutUrl":src._NTPC_DETAIL+self.IDS, "modifiedDate":"2026-12-01",
               "people1Mail":"unused@example.invalid"}
        writer = csv.DictWriter(out, list(row))
        writer.writeheader()
        writer.writerow(row)
        listing = out.getvalue().encode()
        detail = ("<main><h1>合成展覽</h1><dl><dt>活動地址</dt>"
                  "<dd>新北市板橋區測試路1號</dd></dl></main>").encode()
        return {"listing":listing,"detail":detail,"list_url":src._NTPC_LIST+"?page=0&size=100",
                "detail_url":row["aboutUrl"],"event_id":self.IDS,"list_sha256":hashlib.sha256(listing).hexdigest(),
                "detail_sha256":hashlib.sha256(detail).hexdigest(),"as_of":src.utc("2026-12-12T15:00:00+08:00")}

    def test_ntpc_file_only_cli_builds_attributed_preview_and_readback(self):
        import contextlib
        import io
        import os
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as src

        inp = self._inputs()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            listing, detail = inp.pop("listing"), inp.pop("detail")
            (root / "list.csv").write_bytes(listing)
            (root / "detail.html").write_bytes(detail)
            inp.update(list_file="list.csv",detail_file="detail.html",as_of=inp["as_of"].isoformat())
            source = root / "input.json"
            source.write_text(json.dumps(inp), encoding="utf-8")
            dest = root / "_isolated_review" / "ntpc.json"
            previous_cwd = Path.cwd()
            try:
                os.chdir(root)
                with patch("sys.argv",["bridge","--ntpc-123038","--input",str(source),"--output",str(dest)]), (
                        contextlib.redirect_stdout(io.StringIO())):
                    self.assertEqual(src.main(),0)
            finally:
                os.chdir(previous_cwd)
            payload = dest.read_text(encoding="utf-8")
        result = json.loads(payload)
        self.assertNotIn("unused@example.invalid",payload)
        self.assertIn("研究發展考核委員會",result["attribution"])
        self.assertFalse(result["source_ready"])
        self.assertEqual((result["native_get"],result["published_delta"]),(0,0))
        row, = result["review_rows"]
        self.assertEqual(row["_candidate"]["source_event_id"],self.IDS)
        self.assertEqual(row["_candidate"]["period_end_date"],"2026-12-30")
        self.assertEqual(row["_candidate"]["field_evidence"]["Period"],"LIST_ONLY")
        self.assertEqual((row["date"],row["price"]),("未確認","未確認"))

    def test_ntpc_does_not_admit_test_office_expired_or_unbound_rows(self):
        from scripts import p30_multisource_review_lkg as src

        for args, reason in [({"author":"測試機關"},"REQUIRED_FIELDS"),
                             ({"active_end":"12/10/2026"},"DATE_RANGE")]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError,reason):
                src._ntpc_candidate_review(**self._inputs(**args))
        inp = self._inputs()
        inp["detail_url"] = src._NTPC_DETAIL + "b"*32
        with self.assertRaisesRegex(ValueError,"SOURCE_URL"):
            src._ntpc_candidate_review(**inp)
        inp = self._inputs()
        import hashlib
        inp["detail"] = b"<aside hidden>" + inp["detail"] + b"</aside>"
        inp["detail_sha256"] = hashlib.sha256(inp["detail"]).hexdigest()
        with self.assertRaisesRegex(ValueError,"DETAIL_TITLE"):
            src._ntpc_candidate_review(**inp)


class OpenDataListOnlyCandidate(unittest.TestCase):
    def _run_cli(self, root, source, output, adapter, *flags):
        import os
        import subprocess
        import sys

        from scripts import p30_multisource_review_lkg as src

        checkout = Path(src.__file__).resolve().parent.parent
        return subprocess.run(
            [sys.executable, "-B", "-m", "scripts.p30_multisource_review_lkg", adapter,
             "--input", str(source), "--output", str(output), *flags],
            cwd=root, env={**os.environ, "PYTHONPATH": str(checkout)},
            capture_output=True, text=True, timeout=5)

    def test_tourism_cli_list_only_hold_original_lkg_promotion_no_downgrade(self):
        import hashlib

        case = Tourism7778Candidate()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            listing = root / "EventList.xml"
            listing.write_bytes(case.LIST)
            detail = root / "detail.html"
            detail.write_bytes(case.DETAIL)
            source = root / "manifest.json"
            output = root / "_isolated_review" / "od.json"
            pair = case._manifest()
            only = {k: v for k, v in pair.items() if not k.startswith("detail_")}
            only["detail_hold_reason"] = "ACCESS_DENIED"
            source.write_text(json.dumps(only), encoding="utf-8")
            r = self._run_cli(root, source, output, "--tourism-7778")
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertFalse(output.exists())  # Pair mode never silently downgrades.
            r = self._run_cli(root, source, output, "--tourism-7778", "--open-data-list-only")
            self.assertEqual(r.returncode, 0, r.stderr)
            old = output.read_bytes()
            parsed = json.loads(old)
            row, = parsed["review_rows"]
            self.assertEqual(parsed["detail_decision"], "HOLD")
            self.assertEqual(parsed["detail_hold_reason"], "ACCESS_DENIED")
            self.assertEqual(parsed["evidence_mode"], "LIST_ONLY")
            self.assertIsNone(parsed["detail_sha256"])
            self.assertEqual(parsed["list_sha256"], hashlib.sha256(case.LIST).hexdigest())
            self.assertEqual(row["url"], parsed["catalogue"])
            self.assertEqual(row["_candidate"]["period_precision"], "LIST_TIMESTAMP_PERIOD_ONLY")
            self.assertEqual(row["_candidate"]["field_evidence"]["Period"], "LIST_ONLY")
            self.assertEqual(row["_candidate"]["field_evidence"]["Price"], "UNKNOWN")
            self.assertEqual(row["_candidate"]["field_evidence"]["Showtimes"], "UNKNOWN")
            self.assertEqual((row["date"], row["price"]), ("未確認", "未確認"))
            self.assertFalse(row["_candidate"]["formal_field_pass"])
            self.assertEqual((parsed["native_get"], parsed["published_delta"]), (0, 0))

            prev = hashlib.sha256(old).hexdigest()
            source.write_text(json.dumps(pair), encoding="utf-8")
            detail.write_bytes(case.DETAIL.replace(b"15:45", b"16:45"))
            r = self._run_cli(root, source, output, "--tourism-7778", "--previous-sha256", prev)
            self.assertIn("ORIGINAL_SHA", r.stderr)
            self.assertEqual(output.read_bytes(), old)
            detail.write_bytes(case.DETAIL)
            r = self._run_cli(root, source, output, "--tourism-7778", "--previous-sha256", prev)
            self.assertEqual(r.returncode, 0, r.stderr)
            promoted = output.read_bytes()
            self.assertNotEqual(promoted, old)
            self.assertEqual(json.loads(promoted)["detail_sha256"], pair["detail_sha256"])
            source.write_text(json.dumps(only), encoding="utf-8")
            r = self._run_cli(root, source, output, "--tourism-7778", "--open-data-list-only",
                              "--previous-sha256", hashlib.sha256(promoted).hexdigest())
            self.assertIn("EVIDENCE_DOWNGRADE_HOLD", r.stderr)
            self.assertEqual(output.read_bytes(), promoted)
            self.assertEqual(listing.read_bytes(), case.LIST)

    def test_ntpc_csv_list_only_missing_detail_fields_and_never_overwrites_original(self):
        import csv
        import hashlib
        import io

        inp = NTPC123038Candidate()._inputs()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            isolated = root / "_isolated_review"
            isolated.mkdir()
            listing = isolated / "list.csv"
            fields = {"address", "aboutUrl", "className"}
            old_row, = csv.DictReader(io.StringIO(inp["listing"].decode()))
            data = {k: v for k, v in old_row.items() if k not in fields}
            buf = io.StringIO(newline="")
            csvwriter = csv.DictWriter(buf, list(data))
            csvwriter.writeheader()
            csvwriter.writerow(data)
            raw = buf.getvalue().encode()
            listing.write_bytes(raw)
            only = {"event_id": inp["event_id"], "list_url": inp["list_url"],
                    "list_sha256": hashlib.sha256(raw).hexdigest(),
                    "as_of": inp["as_of"].isoformat(), "list_file": listing.name,
                    "detail_hold_reason": "NOT_AUTHORIZED"}
            source = isolated / "input.json"
            source.write_text(json.dumps(only), encoding="utf-8")
            dest = isolated / "output.json"
            args = ["--ntpc-123038", "--open-data-list-only"]
            r = self._run_cli(root, source, listing, *args)
            self.assertIn("ORIGINAL_OUTPUT_COLLISION_HOLD", r.stderr)
            r = self._run_cli(root, source, source, *args)
            self.assertIn("ORIGINAL_OUTPUT_COLLISION_HOLD", r.stderr)
            r = self._run_cli(root, source, dest, *args)
            self.assertEqual(r.returncode, 0, r.stderr)
            payload = dest.read_text()
            self.assertNotIn("unused@example.invalid", payload)
            result = json.loads(payload)
            self.assertIn("研究發展考核委員會", result["attribution"])
            row, = result["review_rows"]
            self.assertEqual(row["_candidate"]["field_evidence"]["Category"], "UNKNOWN")
            self.assertEqual(row["location"], data["place"])
            self.assertEqual(row["_candidate"]["period_end_date"], "2026-12-30")
            self.assertNotIn("detail_license", result)
            self.assertEqual(listing.read_bytes(), raw)
            for extra, why in (({"detail_url": inp["detail_url"]}, "AMBIGUOUS_DETAIL"),
                               ({"detail_hold_reason": "PASS"}, "DETAIL_HOLD_REASON_INVALID"),
                               ({"list_sha256": "0" * 64}, "ORIGINAL_SHA")):
                source.write_text(json.dumps({**only, **extra}), encoding="utf-8")
                r = self._run_cli(root, source, dest, *args)
                self.assertIn(why, r.stderr)
                self.assertEqual(dest.read_text(), payload)


from scripts.p30_multisource_review_lkg import (
    DAY, TRIAL, FirstCapturePlan, GovOpenDataLedger, PilotActivation, TrustedClockBounds,
    government_open_data_admission, review_government_open_data_robots,
)

import unittest
from unittest.mock import patch



LIST = "https://data.example.gov/api/events?page=0"
ROBOTS = "https://data.example.gov/robots.txt"


def packet(status=200, *, raw=b"User-agent: *\nDisallow:\n", headers=None, **changes):
    reply = {"status": status, "body": raw,
             "headers": {"Content-Type": "text/plain"} if headers is None else headers,
             "url": ROBOTS, "redirected": False, "route_verified": True}
    reply.update(changes)
    return {"endpoint_url": LIST, "approved_url": LIST,
            "endpoint_kind": "OFFICIAL_OPEN_API", "reply": reply,
            "official_route_verified": True, "access_and_reuse_verified": True,
            "prior_denial_clear": True, "clean_missing_verified": True}


class GovOpenDataRobotsTest(unittest.TestCase):
    def check(self, expected, state="HOLD", **case):
        result = review_government_open_data_robots(**case)
        self.assertEqual((result["state"], result["reason"]), (state, expected))
        self.assertIs(result["live_get_allowed"], False)
        return result

    def test_clean_404_only_allows_robots_opinion(self):
        result = self.check("GOV_OD_MACHINE_ROBOTS_CLEAN_404", "ROBOTS_ONLY_PASS",
                            **packet(404, raw=b"404 Not Found\n"))
        self.assertEqual(result["spacing_seconds"], 10)
        self.check("GOV_OD_MACHINE_ROBOTS_CLEAN_404", "ROBOTS_ONLY_PASS",
                   **dict(packet(404, raw=b"", headers={}), endpoint_kind="OFFICIAL_OPEN_DOWNLOAD"))

    def test_404_is_strict_and_preserves_ordinary_html_hold(self):
        baseline = packet(404, raw=b"not found")
        for changed in ({"clean_missing_verified": False}, {"clean_missing_verified": "true"},
                        {"endpoint_kind": "HTML_DETAIL"}, {"endpoint_kind": "UNKNOWN"}):
            with self.subTest(changed=changed):
                self.check("GOV_OD_ROBOTS_404_UNVERIFIED", **(baseline | changed))
        for headers in ({"Content-Type": "text/html"}, {"Content-Type": "text/plain", "Via": "cache"},
                        {"Content-Type": "text/plain", "Age": "30"},
                        {"Content-Type": "text/plain", "Retry-After": "300"},
                        {"Content-Type": "text/plain", "Content-Encoding": "gzip"}):
            with self.subTest(headers=headers):
                self.check("GOV_OD_ROBOTS_404_UNVERIFIED",
                           **packet(404, raw=b"not found", headers=headers))
        self.check("GOV_OD_ROBOTS_404_UNVERIFIED", **packet(404, raw=b"proxy supplied this page"))

    def test_masked_rejections_are_explicit_stops(self):
        for status in (200, 404):
            with self.subTest(status=status):
                self.check("GOV_OD_ROBOTS_MASKED_REJECTION", "STOP", **packet(
                    status, raw=b"<html>Verify you are human</html>"))
                self.check("GOV_OD_ROBOTS_REJECTED", "STOP", **packet(
                    status, raw=b"", headers={"cf-mitigated": "challenge"}))

    def test_401_403_and_terms_are_rejections(self):
        for status in (401, 403, 407, 451, 511):
            with self.subTest(status=status):
                self.check("GOV_OD_ROBOTS_REJECTED", "STOP", **packet(status, raw=b""))
        self.check("GOV_OD_ENDPOINT_KNOWN_DENY", "STOP",
                   **dict(packet(404, raw=b""), known_policy_deny=True))

    def test_429_ends_round_and_preserves_retry_after(self):
        result = self.check("GOV_OD_ROBOTS_RATE_LIMITED", "STOP",
                            **packet(429, raw=b"", headers={"Retry-After": "300"}))
        self.assertEqual(result["retry_after"], "300")
        self.assertIsNone(result["spacing_seconds"])

    def test_unreachable_network_and_unrecognized_http_hold(self):
        for status in (500, 502, 503, 504):
            with self.subTest(status=status):
                self.check("GOV_OD_ROBOTS_UNREACHABLE", **packet(status))
        for failure in ("DNS", "TLS", "TIMEOUT"):
            with self.subTest(failure=failure):
                self.check("GOV_OD_ROBOTS_UNREACHABLE",
                           **packet(None, transport_error=failure))
        for status in (400, 408, 410):
            with self.subTest(status=status):
                self.check("GOV_OD_ROBOTS_RESPONSE_UNEXPECTED", **packet(status))

    def test_robots_must_be_same_exact_authority_and_unredirected(self):
        for bad in ({"url": "https://www.example.gov/robots.txt"},
                    {"url": ROBOTS + "?next=1"}, {"route_verified": False},
                    {"redirected": True}, {"redirected": None}):
            with self.subTest(bad=bad):
                self.check("GOV_OD_ROBOTS_AUTHORITY_OR_ROUTE_UNVERIFIED", **packet(**bad))
        self.check("GOV_OD_ROBOTS_REDIRECT",
                   **packet(301, headers={"Location": "https://else.example/robots.txt"}))
        self.check("GOV_OD_ROBOTS_REDIRECT", **packet(200, headers={"Refresh": "10"}))

    def test_4xx_permission_is_not_inferred_from_unverified_licence_or_history(self):
        for changed in ({"approved_url": LIST + "&signed=1"},
                        {"official_route_verified": False},
                        {"access_and_reuse_verified": None}, {"prior_denial_clear": False}):
            with self.subTest(changed=changed):
                self.check("GOV_OD_ENDPOINT_OR_TERMS_UNVERIFIED",
                           **(packet(404, raw=b"") | changed))

    def test_robots_honors_group_merging_specificity_and_stricter_delay(self):
        raw = (b"User-agent: *\nDisallow: /\n"
               b"User-agent: EventRadarSourceReview\nDisallow: /api/\n"
               b"Sitemap: https://irrelevant.example/sitemap.xml\n"
               b"User-agent: eventradarsourcereview\nAllow: /api/events\n"
               b"Crawl-delay: 28\nRequest-rate: 2/61\n")
        result = self.check("GOV_OD_ROBOTS_RULES_CHECKED", "ROBOTS_ONLY_PASS", **packet(raw=raw))
        self.assertEqual(result["spacing_seconds"], 31)
        self.check("GOV_OD_ROBOTS_RULE_DISALLOW", "STOP",
                   **packet(raw=raw + b"\nDisallow: /api/events?page=0$\n"))

    def test_extension_directives_do_not_split_standard_user_agent_group(self):
        raw = (b"User-agent: EventRadarSourceReview\nCrawl-delay: 20\n"
               b"User-agent: OtherBot\nDisallow: /api\n")
        self.check("GOV_OD_ROBOTS_RULE_DISALLOW", "STOP", **packet(raw=raw))

    def test_robots_rate_uses_closed_rolling_window_spacing(self):
        raw = b"User-agent: *\nDisallow:\nRequest-rate: 2/60\n"
        result = self.check("GOV_OD_ROBOTS_RULES_CHECKED", "ROBOTS_ONLY_PASS", **packet(raw=raw))
        self.assertEqual(result["spacing_seconds"], 31)

    def test_robots_wildcards_end_anchor_query_and_percent_normalization(self):
        base = b"User-agent: *\n"
        for rule in (b"/api/*v*ts?page=0$", b"/api/%65vents?", b"/api/events"):
            with self.subTest(rule=rule):
                self.check("GOV_OD_ROBOTS_RULE_DISALLOW", "STOP",
                           **packet(raw=base + b"Disallow: " + rule))
        self.check("GOV_OD_ROBOTS_RULES_CHECKED", "ROBOTS_ONLY_PASS",
                   **packet(raw=base + b"Disallow: /api/events$"))

    def test_robots_malformed_fails_closed_without_obscuring_disallow(self):
        for raw, reason in ((b"", "GOV_OD_ROBOTS_BODY_SIZE_HOLD"),
                            (b"hello", "GOV_OD_ROBOTS_AMBIGUOUS_DIRECTIVE_HOLD"),
                            (b"\xff", "GOV_OD_ROBOTS_ENCODING_HOLD"),
                            (b"Sitemap: https://x.example/map", "GOV_OD_ROBOTS_GROUP_MISSING_HOLD"),
                            (b"User-agent: *\nCrawl-delay: 30.5", "GOV_OD_ROBOTS_DELAY_FORMAT_HOLD"),
                            (b"User-agent: *\nDisallow: /api/a%ZZ", "GOV_OD_ROBOTS_PERCENT_ENCODING_HOLD")):
            with self.subTest(raw=raw):
                self.check(reason, **packet(raw=raw))

    def test_pre_activation_never_egresses_even_when_presented_with_clean_receipt(self):
        with patch("socket.socket", side_effect=AssertionError("network prohibited")), patch(
                "socket.getaddrinfo", side_effect=AssertionError("DNS prohibited")):
            for case in (packet(), packet(404, raw=b""), packet(403)):
                with self.subTest(case=case["reply"]["status"]):
                    result = government_open_data_admission(**case)
                    self.assertEqual(result["decision"], "HOLD_GOV_OD_PILOT_NOT_ACTIVATED")
                    self.assertFalse(result["pilot_active"])
                    self.assertFalse(result["live_get_allowed"])
                    self.assertEqual((result["native_get"], result["source_claims"],
                                      result["published_delta"]), (0, 0, 0))


import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


BASE = 1_800_000_000
ACT = PilotActivation(BASE, BASE + TRIAL, "a"*64, "b"*64, "c"*64)
RECEIPT = "d"*64


def C(delta, upper_offset=0):
    return TrustedClockBounds(BASE + delta, BASE + delta + upper_offset)


def P(i, *, host=None, detail=False, gap=10):
    return FirstCapturePlan(f"gov:{i}", "e"*64, f"https://{host or f'h{i}.gov.tw'}/api/events?page=0",
                            "https://detail.gov.tw/api/events/" if detail else None, gap)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private"
        self.root.mkdir(mode=0o700)
        self.net_guard = patch.object(socket, "socket", side_effect=AssertionError("network forbidden"))
        self.net_guard.start()
        self.addCleanup(self.net_guard.stop)

    def open_new(self):
        return GovOpenDataLedger(self.root, ACT, bootstrap_offline=True)

    @staticmethod
    def finish(ledger, plan, seq, when, proceed=True, selected_list_id=None):
        ledger.leave_receipt(dataset=plan.dataset, seq=seq, clock=C(when), receipt_sha256=RECEIPT,
                             proceed=proceed, selected_list_id=selected_list_id)

    def event(self, ledger, plan, when, stop=True):
        result = ledger.claim_pending(plan=plan, seq=0, clock=C(when))
        self.finish(ledger, plan, 0, when, not stop)
        self.assertFalse(result["production_authority"])
        return result

    def test_absent_record_missing_db_wrong_activation_and_outside_window(self):
        with self.assertRaisesRegex(ValueError, "OD_NOT_ACTIVE"):
            GovOpenDataLedger(self.root, None)
        with self.assertRaisesRegex(ValueError, "OD_MISSING_LEDGER"):
            GovOpenDataLedger(self.root, ACT, expected_id="a"*64)
        with self.open_new() as ledger:
            for clock in (C(-1), C(TRIAL), C(TRIAL-3,3), C(0,6), TrustedClockBounds(True,1)):
                with self.assertRaisesRegex(ValueError, "OD_CLOCK_HOLD"):
                    ledger.claim_pending(plan=P(1), seq=0, clock=clock)
            self.assertEqual(ledger.readback(), [])
            ledger_id = ledger.ledger_id
        with self.assertRaisesRegex(ValueError, "OD_LEDGER_IDENTITY"):
            GovOpenDataLedger(self.root, PilotActivation(BASE+1,BASE+1+TRIAL,"a"*64,"b"*64,"c"*64),
                              expected_id=ledger_id)
        with self.assertRaisesRegex(ValueError, "OD_ACTIVATION_HOLD"):
            GovOpenDataLedger(self.root, PilotActivation(BASE,BASE+TRIAL+1,"a"*64,"b"*64,"c"*64),
                              expected_id=ledger_id)

    def test_exact_four_stage_sequence_and_historical_no_replay(self):
        plan = P(1, detail=True)
        with self.open_new() as ledger:
            expected = ["https://h1.gov.tw/robots.txt","https://h1.gov.tw/api/events?page=0",
                        "https://detail.gov.tw/robots.txt","https://detail.gov.tw/api/events/Abc-23"]
            for seq, url in enumerate(expected):
                t = seq*12
                args = {"detail_id":"Abc-23"} if seq==3 else {}
                row = ledger.claim_pending(plan=plan, seq=seq, clock=C(t), **args)
                self.assertEqual(row["url"], url)
                self.assertEqual(ledger.readback()[-1]["state"], "PENDING")
                self.finish(ledger,plan,seq,t,selected_list_id="Abc-23" if seq == 1 else None)
            for seq in (0,4):
                with self.assertRaisesRegex(ValueError, "OD_(CONSUMED|SEQUENCE)"):
                    ledger.claim_pending(plan=plan, seq=seq, clock=C(DAY*3))
            with self.assertRaisesRegex(ValueError, "OD_CONSUMED_DATASET"):
                ledger.claim_pending(plan=P(1,host="newhost.gov.tw"), seq=0, clock=C(3*DAY))
            self.assertEqual(len(ledger.readback()),4)

    def test_detail_authority_refusal_preserves_list_and_stops_detail(self):
        plan = P(1, detail=True)
        with self.open_new() as ledger:
            ledger_id = ledger.ledger_id
            r = ledger.claim_pending(plan=plan, seq=0, clock=C(0))
            self.assertEqual(r["role"], "ROBOTS")
            self.finish(ledger, plan, 0, 0)
            r = ledger.claim_pending(plan=plan, seq=1, clock=C(10))
            self.assertEqual(r["role"], "LIST")
            self.finish(ledger, plan, 1, 10, selected_list_id="same-123")
            r = ledger.claim_pending(plan=plan, seq=2, clock=C(20))
            self.assertEqual(r["url"], "https://detail.gov.tw/robots.txt")
            ledger.leave_receipt(dataset=plan.dataset, seq=2, clock=C(20),
                                 receipt_sha256="f"*64, proceed=False)
            with self.assertRaisesRegex(ValueError, "OD_NO_CONTINUATION"):
                ledger.claim_pending(plan=plan, seq=3, clock=C(30), detail_id="same-123")
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            rows = ledger.readback()
            self.assertEqual([(r["role"],r["state"]) for r in rows],
                             [("ROBOTS","PROCEED_RECORDED"),("LIST","PROCEED_RECORDED"),
                              ("ROBOTS","STOP_RECORDED")])
            self.assertEqual(rows[1]["receipt_sha256"], RECEIPT)
            with self.assertRaisesRegex(ValueError, "OD_CONSUMED_DATASET"):
                ledger.claim_pending(plan=plan, seq=0, clock=C(30))

    def test_same_authority_detail_has_only_one_robots_stage(self):
        plan = FirstCapturePlan("gov:1", "e"*64, "https://h1.gov.tw/api/events?page=0",
                                "https://h1.gov.tw/api/events/")
        self.assertEqual(plan.stages(), [("ROBOTS","https://h1.gov.tw/robots.txt"),
                                         ("LIST",plan.list_url),("DETAIL",plan.detail_prefix)])
        with self.open_new() as ledger:
            for seq, role in enumerate(("ROBOTS","LIST","DETAIL")):
                r = ledger.claim_pending(plan=plan, seq=seq, clock=C(seq*10),
                                         detail_id="same-123" if role=="DETAIL" else None)
                self.assertEqual(r["role"],role)
                self.finish(ledger, plan, seq, seq*10, selected_list_id="same-123" if role=="LIST" else None)
            self.assertEqual([r["role"] for r in ledger.readback()].count("ROBOTS"),1)

    def test_unknown_pending_cannot_be_replayed_or_completed_after_restart(self):
        with self.open_new() as ledger:
            ledger_id = ledger.ledger_id
            ledger.claim_pending(plan=P(1), seq=0, clock=C(0))
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            self.assertEqual(ledger.readback()[0]["state"],"PENDING")
            for plan,seq in ((P(1),0),(P(1),1),(P(2),0)):
                with self.assertRaisesRegex(ValueError, "OD_(CONSUMED|UNCERTAIN)"):
                    ledger.claim_pending(plan=plan, seq=seq, clock=C(DAY*8))
            with self.assertRaisesRegex(ValueError, "OD_RECEIPT_FENCE"):
                self.finish(ledger,P(1),0,20)

    def test_stop_fences_same_session_stage_and_restart_does_not_resume(self):
        with self.open_new() as ledger:
            ledger_id=ledger.ledger_id
            self.event(ledger,P(1),0)
            with self.assertRaisesRegex(ValueError, "OD_NO_CONTINUATION"):
                ledger.claim_pending(plan=P(1), seq=1, clock=C(10))
            self.event(ledger,P(2),10,stop=False)
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            with self.assertRaisesRegex(ValueError, "OD_NO_CONTINUATION"):
                ledger.claim_pending(plan=P(2), seq=1, clock=C(20))
            self.event(ledger,P(3),20)

    def test_private_store_no_second_writer_or_copy_to_other_inode(self):
        with self.open_new() as ledger:
            ledger_id=ledger.ledger_id
            with self.assertRaisesRegex(ValueError, "OD_SECOND_WRITER"):
                GovOpenDataLedger(self.root, ACT, expected_id=ledger_id)
        cloned = self.root.parent/"copied"
        shutil.copytree(self.root,cloned)
        with self.assertRaisesRegex(ValueError, "OD_LEDGER_IDENTITY"):
            GovOpenDataLedger(cloned, ACT, expected_id=ledger_id)
        os.chmod(self.root,0o755)
        with self.assertRaisesRegex(ValueError, "OD_PRIVATE_ROOT"):
            GovOpenDataLedger(self.root, ACT, expected_id=ledger_id)

    def test_actual_process_death_leaves_pending_and_blocks_restart(self):
        with self.open_new() as ledger:
            ledger_id = ledger.ledger_id
        child = """
import os,sys
from scripts.p30_multisource_review_lkg import *
a=PilotActivation(1800000000,1800000000+TRIAL,"a"*64,"b"*64,"c"*64)
p=FirstCapturePlan("gov:1","e"*64,"https://h1.gov.tw/api/events?page=0")
ledger=GovOpenDataLedger(sys.argv[1],a,expected_id=sys.argv[2])
ledger.claim_pending(plan=p,seq=0,clock=TrustedClockBounds(1800000000,1800000000))
os._exit(73)
"""
        result = subprocess.run([sys.executable, "-B", "-c", child, str(self.root), ledger_id],
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 73, result.stderr)
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            self.assertEqual(ledger.readback()[0]["state"], "PENDING")
            with self.assertRaisesRegex(ValueError, "OD_UNCERTAIN"):
                self.event(ledger, P(2), DAY)

    def test_429_cooldown_and_site_gap_survive_intervening_hosts(self):
        with self.open_new() as ledger:
            ledger_id = ledger.ledger_id
            p = P(1, host="same.gov.tw", gap=100)
            ledger.claim_pending(plan=p, seq=0, clock=C(0))
            ledger.leave_receipt(dataset=p.dataset, seq=0, clock=C(0), receipt_sha256=RECEIPT,
                                 proceed=False, retry_after_upper=BASE+400)
            self.event(ledger,P(2),100)
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            with self.assertRaisesRegex(ValueError, "OD_RETRY_AFTER_HOLD"):
                self.event(ledger,P(3,host="same.gov.tw"),399)
            self.event(ledger,P(3,host="same.gov.tw"),400)
        with GovOpenDataLedger(self.root, ACT, expected_id=ledger_id) as ledger:
            self.event(ledger,P(4,host="another.gov.tw",gap=100),500)
            self.event(ledger,P(5),600)
            # The global 10s floor is still active after a different authority.
            with self.assertRaisesRegex(ValueError, "OD_DELAY"):
                self.event(ledger,P(6,host="another.gov.tw"),608)

    def test_root_and_file_aliases_rejected(self):
        target = self.root/"unsafe"
        target.touch()
        (self.root/"od-ledger.db").symlink_to(target)
        with self.assertRaisesRegex(ValueError, "OD_LEDGER_PATH"):
            self.open_new()

    def test_clock_gap_uses_prior_completion_and_maximum_stricter_window(self):
        with self.open_new() as ledger:
            first=P(1,gap=25)
            ledger.claim_pending(plan=first,seq=0,clock=C(0,2))
            with self.assertRaisesRegex(ValueError,"OD_RECEIPT_FENCE"):
                self.finish(ledger,first,0,1)
            ledger.leave_receipt(dataset=first.dataset,seq=0,clock=C(4,2),receipt_sha256=RECEIPT,proceed=False)
            with self.assertRaisesRegex(ValueError,"OD_DELAY"):
                self.event(ledger,P(2),30)
            self.event(ledger,P(2),31)

    def test_per_origin_rolling_24_at_exact_boundary(self):
        with self.open_new() as ledger:
            for i in range(4):
                self.event(ledger,P(i,host="same.gov.tw"),i*10)
            with self.assertRaisesRegex(ValueError,"OD_ROLLING_QUOTA"):
                self.event(ledger,P(4,host="same.gov.tw"),DAY-1)
            self.event(ledger,P(4,host="same.gov.tw"),DAY)

    def test_global_24_and_week_roll_from_possible_upper_not_calendar_day(self):
        with self.open_new() as ledger:
            for d in range(3):
                for n in range(8):
                    self.event(ledger,P(8*d+n),d*DAY+n*10)
                with self.assertRaisesRegex(ValueError,"OD_ROLLING_QUOTA"):
                    self.event(ledger,P(100+d),(d+1)*DAY-1)
            with self.assertRaisesRegex(ValueError,"OD_ROLLING_QUOTA"):
                self.event(ledger,P(133),7*DAY-1)
            self.event(ledger,P(133),7*DAY)

    def test_rolling_quota_never_ages_from_pre_send_intent_when_completion_is_later(self):
        with self.open_new() as ledger:
            p=P(1,host="same.gov.tw")
            ledger.claim_pending(plan=p,seq=0,clock=C(0))
            self.finish(ledger,p,0,90,proceed=False)
            for i in range(2,5):
                self.event(ledger,P(i,host="same.gov.tw"),90+(i-1)*10)
            with self.assertRaisesRegex(ValueError,"OD_ROLLING_QUOTA"):
                self.event(ledger,P(5,host="same.gov.tw"),DAY+89)
            self.event(ledger,P(5,host="same.gov.tw"),DAY+90)

    def test_selection_required_before_second_host_and_detail_must_match_exact_id(self):
        with self.open_new() as ledger:
            a=P(1,detail=True)
            ledger.claim_pending(plan=a,seq=0,clock=C(0))
            with self.assertRaisesRegex(ValueError,"OD_LIST_DETAIL_SELECTION"):
                self.finish(ledger,a,0,0,selected_list_id="Untrusted")
            self.finish(ledger,a,0,0)
            ledger.claim_pending(plan=a,seq=1,clock=C(10))
            self.finish(ledger,a,1,10)
            with self.assertRaisesRegex(ValueError,"OD_LIST_DETAIL_SELECTION"):
                ledger.claim_pending(plan=a,seq=2,clock=C(20))
            self.assertEqual(ledger.readback()[-1]["role"],"LIST")
            b=P(2,detail=True)
            for seq in range(3):
                t=20+seq*10
                ledger.claim_pending(plan=b,seq=seq,clock=C(t))
                self.finish(ledger,b,seq,t,selected_list_id="Valid-99" if seq==1 else None)
            for wrong in ("valid-99","Valid-98"):
                with self.assertRaisesRegex(ValueError,"OD_SAME_ID_REQUIRED"):
                    ledger.claim_pending(plan=b,seq=3,clock=C(50),detail_id=wrong)
            self.assertEqual(ledger.claim_pending(plan=b,seq=3,clock=C(50),
                                                 detail_id="Valid-99")["role"],"DETAIL")

    def test_alias_gates_and_manifest_sequence_mutation(self):
        with self.open_new() as ledger:
            for p in (P("123038"), P("7778"), P("tainex"), P(9,host="data.ntpc.gov.tw"),
                      P(9,host="media.taiwan.net.tw"), P(9,host="userinfo@foo.gov.tw"),
                      P(9,host="foo.gov.tw:444"), P(9,host="www.tainex.com.tw")):
                with self.assertRaisesRegex(ValueError,"OD_(MANIFEST|ORIGIN)"):
                    self.event(ledger,p,0)
            self.assertFalse(ledger.readback())
            self.event(ledger,P(1),0,stop=False)
            with self.assertRaisesRegex(ValueError,"OD_NO_CONTINUATION"):
                ledger.claim_pending(plan=P(1,host="newhost.gov.tw"), seq=1, clock=C(10))
            ledger.claim_pending(plan=P(1), seq=1, clock=C(10))


class GovOpenDataLedgerPolicyBindingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "private-government"
        self.root.mkdir(mode=0o700)
        self.plan = P(100, host="independent.gov.tw")

    def reply(self, *, body=b"User-agent: *\nCrawl-delay: 40\nDisallow:\n", status=200,
              headers=None):
        return dict(body=body, status=status, url=self.plan.stages()[0][1], redirected=False,
                    route_verified=True, headers=headers or {"Content-Type": "text/plain"})

    def bind(self, ledger, reply, plan=None):
        from scripts.p30_multisource_review_lkg import bind_government_open_data_list_robots_rehearsal
        return bind_government_open_data_list_robots_rehearsal(
            ledger=ledger, plan=plan or self.plan, clock=C(1), reply=reply,
            endpoint_kind="OFFICIAL_OPEN_API", archive_sha256=RECEIPT,
            evidence={"official_route_verified": True, "access_and_reuse_verified": True,
                      "prior_denial_clear": True, "clean_missing_verified": True})

    def test_robots_acceptance_keeps_discovered_rate_past_durable_receipt(self):
        with GovOpenDataLedger(self.root, ACT, bootstrap_offline=True) as ledger:
            ledger.claim_pending(plan=self.plan, seq=0, clock=C(0))
            result = self.bind(ledger, self.reply())
            self.assertEqual(result["state"], "ROBOTS_ONLY_PASS")
            self.assertFalse(result["live_get_allowed"])
            self.assertFalse(result["pilot_active"])
            self.assertEqual(ledger.readback()[0]["receipt_sha256"], RECEIPT)
            with self.assertRaisesRegex(ValueError, "OD_DELAY"):
                ledger.claim_pending(plan=self.plan, seq=1, clock=C(40))
            self.assertEqual(ledger.claim_pending(plan=self.plan, seq=1, clock=C(41))["role"], "LIST")
            ledger.leave_receipt(dataset=self.plan.dataset, seq=1, clock=C(42),
                                 receipt_sha256=RECEIPT, proceed=False)
            local = P(101, host="independent.gov.tw")
            with self.assertRaisesRegex(ValueError, "OD_DELAY|OD_HOST_DELAY"):
                ledger.claim_pending(plan=local, seq=0, clock=C(60))
            self.assertEqual(ledger.claim_pending(plan=local, seq=0, clock=C(82))["role"], "ROBOTS")

    def test_wrong_plan_cannot_complete_and_soft_refusal_disallows_list(self):
        with GovOpenDataLedger(self.root, ACT, bootstrap_offline=True) as ledger:
            ledger.claim_pending(plan=self.plan, seq=0, clock=C(0))
            with self.assertRaisesRegex(ValueError, "OD_ROBOTS_INTENT_BINDING"):
                self.bind(ledger, self.reply(), plan=P(777))
            self.assertEqual(ledger.readback()[0]["state"], "PENDING")
            reply = self.reply(body=b"<html><title>Request Rejected</title></html>",
                               headers={"Content-Type": "text/html"})
            self.assertEqual(self.bind(ledger, reply)["state"], "STOP")
            self.assertEqual(ledger.readback()[0]["state"], "STOP_RECORDED")
            with self.assertRaisesRegex(ValueError, "OD_NO_CONTINUATION"):
                ledger.claim_pending(plan=self.plan, seq=1, clock=C(120))
            with self.assertRaisesRegex(ValueError, "OD_RETRY_AFTER"):
                ledger.claim_pending(plan=P(99, host="independent.gov.tw"), seq=0, clock=C(120))

    def test_429_missing_recovery_deadline_persists_host_quarantine(self):
        with GovOpenDataLedger(self.root, ACT, bootstrap_offline=True) as ledger:
            ledger.claim_pending(plan=self.plan, seq=0, clock=C(0))
            self.assertEqual(self.bind(ledger, self.reply(status=429))["state"], "STOP")
            lid = ledger.ledger_id
        with GovOpenDataLedger(self.root, ACT, expected_id=lid) as ledger:
            self.assertEqual(ledger.readback()[0]["retry_after_upper"], 2**63-1)
            with self.assertRaisesRegex(ValueError, "OD_RETRY_AFTER"):
                ledger.claim_pending(plan=P(99, host="independent.gov.tw"), seq=0, clock=C(120))


class CultureExpress151940FileOnlyTest(unittest.TestCase):
    catalogue = "https://data.gov.tw/dataset/151940"
    as_of = "2026-12-12T09:00:00+00:00"

    @staticmethod
    def row(event_id, **overrides):
        return dict({"ID": event_id, "Caption": "合成展覽", "Venue": "文化場館",
                     "Category": "展覽", "StartDate": "2026/12/12", "EndDate": "2026-12-18",
                     "ContactPerson": "PRIVATE_NAME", "ContactTel": "02-1234-5678",
                     "ImageFile": "https://unsuitable.invalid/pic", "TicketPrice": 50,
                     "SessionStartDate": "2026-12-12T10:00:00"}, **overrides)

    def run_cli(self, cwd, *flags):
        import subprocess, sys, os
        repo = Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable, "-B", "-m", "scripts.p30_multisource_review_lkg",
                        "--taipei-151940", "--input", "m.json", "--output", "_isolated_review/ce.json", *flags],
                        cwd=cwd, env={**os.environ, "PYTHONPATH": str(repo) + os.pathsep
                                     + os.environ.get("PYTHONPATH","")},
                        text=True, capture_output=True, check=False)

    def manifest(self, root, raw, stamp=None, **changes):
        path = root / "original.json"
        path.write_bytes(raw)
        m = dict(list_file=path.name, list_sha256=hashlib.sha256(raw).hexdigest(),
                 catalogue=self.catalogue, observed_at=stamp or self.as_of, as_of=self.as_of)
        m.update(changes)
        (root / "m.json").write_text(json.dumps(m), encoding="utf-8")

    def test_file_cli_coverage_privacy_and_conflicting_ids(self):
        rows=[self.row(11),self.row(11),self.row(12),self.row(12,Venue="其他場館"),
              self.row(14,EndDate="2026-12-11",StartDate="2026-12-01"),
              self.row(15,Category=""),self.row(16,Caption="聯絡 0912-345-678"),
              self.row(17,StartDate="2026-12/12")]
        raw=json.dumps(rows,ensure_ascii=False).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.manifest(root,raw)
            cmd=self.run_cli(root)
            self.assertEqual(cmd.returncode,0,cmd.stderr)
            receipt=json.loads(cmd.stdout)
            doc=(root/"_isolated_review/ce.json").read_text()
            d=json.loads(doc)
            self.assertEqual(receipt["coverage"],{"input_rows":8,"invalid_rows":2,"expired_rows":1,
                "duplicate_identical_rows":1,"ambiguous_ids":1,"candidate_rows":2,
                "category_present":1,"price_verified":0,"showtimes_verified":0})
            self.assertEqual(receipt["detail_decision"],"HOLD")
            self.assertEqual(receipt["native_get"],0)
            self.assertEqual([r["_candidate"]["source_event_id"] for r in d["review_rows"]],["11","15"])
            self.assertEqual([r["_candidate"]["field_evidence"]["Category"] for r in d["review_rows"]],
                             ["LIST_ONLY","UNKNOWN"])
            self.assertTrue(all(r["_candidate"]["field_evidence"]["Price"]=="UNKNOWN"
                                and r["_candidate"]["field_evidence"]["Showtimes"]=="UNKNOWN"
                                for r in d["review_rows"]))
            for s in ("PRIVATE_NAME","0912","1234-5678","unsuitable.invalid","TicketPrice", "SessionStartDate"):
                self.assertNotIn(s,doc)
            self.assertEqual((root/"original.json").read_bytes(),raw)
            self.assertEqual(d["input_authority"],"PRESERVED_FILES_UNATTESTED_ACQUISITION")

    def test_blank_required_culture_labels_do_not_qualify_or_replace_lkg(self):
        mixed_title = "Sa\u0301 文化👩‍🎨"
        mixed_venue = "合成館 e\u0301"
        rows = [self.row("BLANK-TITLE", Caption="\u200b\u200d"),
                self.row("BLANK-VENUE", Venue="\u2800\u3164"),
                self.row("COMBINING-ONLY", Caption="\u0301"),
                self.row("AMBIG"), self.row("AMBIG", Venue="\u200b"),
                self.row("VALID", Caption=mixed_title, Venue=mixed_venue)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = json.dumps(rows, ensure_ascii=False).encode()
            self.manifest(root, raw)
            cmd = self.run_cli(root)
            self.assertEqual(cmd.returncode, 0, cmd.stderr)
            target = root/"_isolated_review/ce.json"
            saved = target.read_bytes()
            d = json.loads(saved)
            (row,) = d["review_rows"]
            self.assertEqual(row["_candidate"]["source_event_id"], "VALID")
            self.assertEqual((row["title"], row["location"]), (mixed_title, mixed_venue))
            self.assertEqual((d["coverage"]["invalid_rows"], d["coverage"]["ambiguous_ids"]), (4, 1))
            self.assertEqual((d["native_get"], d["published_delta"]), (0, 0))
            self.assertEqual((root/"original.json").read_bytes(), raw)
            invalid_only = json.dumps(rows[:3], ensure_ascii=False).encode()
            self.manifest(root, invalid_only)
            retry = self.run_cli(root, "--previous-sha256", hashlib.sha256(saved).hexdigest())
            self.assertNotEqual(retry.returncode, 0)
            self.assertIn("CE_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD", retry.stderr)
            self.assertEqual(target.read_bytes(), saved)

    def test_contact_shaped_list_id_is_not_emitted_as_candidate_identity(self):
        # All-zero synthetic patterns, not actual contact numbers. Required
        # event IDs follow the same screening as other public candidate text.
        contact_shape_ids=["00-0000-0000","0000000000"]
        ordinary_ids=[17,"0017","EVT:fixture.7-8_9"]
        raw=json.dumps([self.row(key) for key in contact_shape_ids+ordinary_ids],
                       ensure_ascii=False).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.manifest(root,raw)
            cmd=self.run_cli(root)
            self.assertEqual(cmd.returncode,0,cmd.stderr)
            out=root/"_isolated_review/ce.json"
            saved=out.read_bytes()
            result=json.loads(saved)
            identities=[r["_candidate"] for r in result["review_rows"]]
            expected=["0017","17","EVT:fixture.7-8_9"]
            self.assertEqual([c["source_event_id"] for c in identities],expected)
            self.assertEqual([c["record_id"] for c in identities],
                             ["TAIPEI151940:"+k for k in expected])
            self.assertEqual(result["coverage"]["invalid_rows"],2)
            self.assertEqual(result["coverage"]["candidate_rows"],3)
            for key in contact_shape_ids:
                self.assertNotIn(key.encode(),saved)
            self.assertEqual((root/"original.json").read_bytes(),raw)
            self.assertEqual(result["detail_decision"],"HOLD")
            self.assertEqual(result["published_delta"],0)
            self.assertEqual(result["native_get"],0)
            self.assertFalse(result["commit_permitted"])

            only_contact_shapes=json.dumps([self.row(key) for key in contact_shape_ids],
                                           ensure_ascii=False).encode()
            self.manifest(root,only_contact_shapes)
            rejected=self.run_cli(root,"--previous-sha256",hashlib.sha256(saved).hexdigest())
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn("CE_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD",rejected.stderr)
            self.assertEqual(out.read_bytes(),saved)
            self.assertEqual((root/"original.json").read_bytes(),only_contact_shapes)

    def test_optional_category_disagreement_does_not_hide_an_activity(self):
        from itertools import permutations
        from scripts import p30_multisource_review_lkg as src

        # The required identity, venue and period are identical. No category
        # from only one observation may be treated as the source's consensus.
        options=[self.row("a"),self.row("a",Category=""),self.row("a",Category="親子"),
                 self.row("a",Category="0912-345-678")]
        candidates=[]
        for order in permutations(options):
            rows=[*order,self.row("confirmed"),self.row("confirmed",Category="  展覽  "),
                  self.row("bad"),self.row("bad",Venue=None),
                  self.row("old-conflict"),self.row("old-conflict",StartDate="2026-12-01",
                                                    EndDate="2026-12-11")]
            raw=json.dumps(rows,ensure_ascii=False).encode()
            result=src.cultureexpress_151940_list_review(raw=raw,list_sha256=hashlib.sha256(raw).hexdigest(),
                catalogue=self.catalogue,observed_at=src.utc(self.as_of),as_of=src.utc(self.as_of))
            self.assertEqual([r["_candidate"]["source_event_id"] for r in result["review_rows"]],
                             ["a","confirmed"])
            a,confirmed=(r["_candidate"] for r in result["review_rows"])
            self.assertIsNone(a["source_category"])
            self.assertEqual(a["field_evidence"]["Category"],"UNKNOWN")
            self.assertEqual(confirmed["source_category"],"展覽")
            self.assertEqual(confirmed["field_evidence"]["Category"],"LIST_ONLY")
            self.assertEqual(result["coverage"]["category_present"],1)
            self.assertEqual(result["coverage"]["ambiguous_ids"],2)
            self.assertEqual(result["coverage"]["duplicate_identical_rows"],2)
            self.assertEqual(result["detail_decision"],"HOLD")
            self.assertEqual(result["native_get"],0)
            candidates.append(result["review_rows"])
        self.assertTrue(all(c==candidates[0] for c in candidates))

        # Also exercise the exact CLI registration, including a batch where
        # this activity would otherwise disappear (the only active ID).
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            raw=json.dumps(options,ensure_ascii=False).encode()
            self.manifest(root,raw)
            cmd=self.run_cli(root)
            self.assertEqual(cmd.returncode,0,cmd.stderr)
            saved=json.loads((root/"_isolated_review/ce.json").read_bytes())
            row,=saved["review_rows"]
            self.assertEqual(row["_candidate"]["source_event_id"],"a")
            self.assertEqual(row["_candidate"]["field_evidence"]["Category"],"UNKNOWN")
            self.assertEqual((root/"original.json").read_bytes(),raw)

    def test_local_list_update_cannot_resurrect_an_expired_activity(self):
        exact_end = "2026-12-12T18:00:00+08:00"
        clocks = {
            "121340": ("2026-12-12T09:30:00Z", "2026-12-12T09:45:00Z",
                       exact_end, "2026-12-12T09:59:59Z", "2026-12-12T10:15:00Z"),
            "151940": ("2026-12-12T15:00:00Z", "2026-12-12T15:30:00Z",
                       "2026-12-13T00:00:00+08:00", "2026-12-12T15:59:59Z",
                       "2026-12-12T16:15:00Z"),
        }
        for catalogue, (observed, later_observed, prior_asof, rollback_asof, forward_asof) in clocks.items():
            with self.subTest(catalogue=catalogue), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                if catalogue == "121340":
                    fixture = TaipeiCity121340FileOnlyTest()
                    rows = [fixture.row("ended", 活動結束時間=exact_end), fixture.row("keep")]
                    # Drive the same actual entry point in both subtests.
                    run = lambda *flags: fixture.run_file(
                        root, rows, args["observed_at"], *flags, as_of=args["as_of"])
                    target = root / "_isolated_review/taipei-portal.json"
                else:
                    rows = [self.row("ended", StartDate="2026-12-12", EndDate="2026-12-12"),
                            self.row("keep", EndDate="2026-12-14")]
                    target = root / "_isolated_review/ce.json"

                    def run(*flags):
                        self.manifest(root, json.dumps(rows).encode(), **args)
                        return self.run_cli(root, *flags)
                args = dict(observed_at=observed, as_of=prior_asof)
                good = run()
                self.assertEqual(good.returncode, 0, good.stderr)
                old = target.read_bytes()
                digest = hashlib.sha256(old).hexdigest()
                self.assertEqual([r["_candidate"]["source_event_id"]
                                  for r in json.loads(old)["review_rows"]], ["keep"])
                args.update(observed_at=later_observed, as_of=rollback_asof)
                failed = run("--previous-sha256", digest)
                self.assertNotEqual(failed.returncode, 0)
                self.assertIn("CE_EVALUATION_TIME_ROLLBACK_RETAIN_LKG_HOLD", failed.stderr)
                self.assertEqual(target.read_bytes(), old)

                args.update(as_of=prior_asof)
                later = run("--previous-sha256", digest)
                self.assertEqual(later.returncode, 0, later.stderr)
                updated = target.read_bytes()
                advanced_digest = hashlib.sha256(updated).hexdigest()
                self.assertEqual(run("--previous-sha256", advanced_digest).returncode, 0)
                self.assertEqual(target.read_bytes(), updated)

                args.update(observed_at=prior_asof, as_of=forward_asof)
                latest = run("--previous-sha256", advanced_digest)
                self.assertEqual(latest.returncode, 0, latest.stderr)
                newest = target.read_bytes()
                self.assertNotEqual(newest, updated)
                self.assertEqual([r["_candidate"]["source_event_id"]
                                  for r in json.loads(newest)["review_rows"]], ["keep"])

                broken = json.loads(newest)
                broken["as_of"] = observed
                target.write_text(json.dumps(broken), encoding="utf-8")
                prior_bad = target.read_bytes()
                blocked = run("--previous-sha256", hashlib.sha256(prior_bad).hexdigest())
                self.assertNotEqual(blocked.returncode, 0)
                self.assertIn("CE_PRIOR_SNAPSHOT_BINDING_HOLD", blocked.stderr)
                self.assertEqual(target.read_bytes(), prior_bad)

    def test_explicit_unusable_active_culture_id_retains_standalone_lkg(self):
        for case, hold in (("malformed", True), ("conflicting", True),
                           ("absent", False), ("repaired", False), ("ended", False),
                           ("corrected-expiry", False)):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                target=root/"_isolated_review/ce.json"
                self.manifest(root, json.dumps([
                    self.row("a", EndDate="2026-12-28"),
                    self.row("b", EndDate="2026-12-20" if case=="corrected-expiry" else "2026-12-16"),
                ]).encode(), observed_at="2026-12-15T08:00:00Z",
                    as_of="2026-12-15T09:00:00Z")
                first=self.run_cli(root)
                self.assertEqual(first.returncode,0,first.stderr)
                saved=target.read_bytes()
                pin=hashlib.sha256(saved).hexdigest()
                later=[self.row("a", EndDate="2026-12-28", Caption="新版展覽")]
                if case in ("malformed", "ended"):
                    later.append(self.row("b", Venue="\u200b"))
                elif case=="conflicting":
                    later.extend([self.row("b"),self.row("b", Venue="其他場館")])
                elif case=="repaired":
                    later.append(self.row("b", EndDate="2026-12-20", Venue="更新場館"))
                elif case=="corrected-expiry":
                    later.append(self.row("b", EndDate="2026-12-15"))
                day="17" if case=="ended" else "16"
                raw=json.dumps(later,ensure_ascii=False).encode()
                self.manifest(root, raw, observed_at=f"2026-12-{day}T08:00:00Z",
                              as_of=f"2026-12-{day}T09:00:00Z")
                result=self.run_cli(root,"--previous-sha256",pin)
                self.assertEqual((root/"original.json").read_bytes(),raw)
                if hold:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn("CE_UNUSABLE_ACTIVE_ID_RETAIN_LKG_HOLD",result.stderr)
                    self.assertEqual(target.read_bytes(),saved)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                    doc=json.loads(target.read_bytes())
                    ids=[r["_candidate"]["source_event_id"] for r in doc["review_rows"]]
                    self.assertEqual(ids, ["a","b"] if case=="repaired" else ["a"])
                    self.assertEqual((doc["native_get"],doc["published_delta"]),(0,0))

    def test_pinned_lkg_survives_malformed_stale_or_empty_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            raw=json.dumps([self.row("a")]).encode()
            self.manifest(root,raw,"2026-12-12T08:00:00+00:00")
            good=self.run_cli(root)
            self.assertEqual(good.returncode,0,good.stderr)
            target=root/"_isolated_review/ce.json"
            baseline=target.read_bytes()
            digest=json.loads(good.stdout)["isolated_sha256"]
            self.assertEqual(self.run_cli(root,"--previous-sha256",digest).returncode,0)
            for payload,stamp,error in [
                (b'[{"ID":"a","ID":"b"}]', self.as_of,"CE_DUPLICATE_JSON_KEY"),
                (b'{"results":[]}',self.as_of,"CE_UNVERIFIED_JSON_ENVELOPE"),
                (json.dumps([self.row("a",Caption="更早的版本")]).encode(),
                 "2026-12-12T07:00:00+00:00","CE_NON_ADVANCING"),
                (json.dumps([self.row("a",EndDate="2026-12-11")]).encode(),
                 self.as_of,"CE_NO_ACTIVE_CANDIDATES"),
            ]:
                self.manifest(root,payload,stamp)
                failed=self.run_cli(root,"--previous-sha256",digest)
                self.assertNotEqual(failed.returncode,0)
                self.assertIn(error,failed.stderr)
                self.assertEqual(target.read_bytes(),baseline)
            self.manifest(root,raw,detail_url="https://irrelevant.invalid/")
            self.assertIn("CE_FILE_OR_DETAIL_HOLD",self.run_cli(root,"--previous-sha256",digest).stderr)


class TaipeiCity121340FileOnlyTest(unittest.TestCase):
    source="https://data.gov.tw/dataset/121340"
    stamp="2026-12-12T10:00:00+00:00"

    def row(self,key,**extra):
        x={"DataSN":key,"title":"展覽測試","地點":"示範展覽室","活動開始時間":"2026-12-12T12:00:00+08:00",
           "活動結束時間":"2026-12-13T17:00:00+08:00","費用":"免費","購票資訊":"https://ticket.invalid/",
           "聯絡人":"不應輸出的聯絡測試","連絡e-mail":"someone@example.invalid",
           "相關圖片":[{"url":"https://asset.invalid/private.jpg"}]}
        x.update(extra)
        return x

    def run_file(self,root,payload,observed=None,*flags,as_of=None):
        raw=json.dumps(payload,ensure_ascii=False).encode()
        (root/"preserved.json").write_bytes(raw)
        (root/"input.json").write_text(json.dumps({"list_file":"preserved.json",
             "list_sha256":hashlib.sha256(raw).hexdigest(),"catalogue":self.source,
             "observed_at":observed or self.stamp,"as_of":as_of or self.stamp}))
        repo=Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                "--taipei-121340","--open-data-list-only","--input","input.json",
                "--output","_isolated_review/taipei-portal.json",*flags],cwd=root,
                env={**os.environ,"PYTHONPATH":str(repo)+os.pathsep+os.environ.get("PYTHONPATH","")},
                capture_output=True,text=True,timeout=8)

    def test_cli_projects_only_documented_fields_and_integrates_board_with_precision(self):
        from scripts import p30_multisource_review_lkg as src
        rows=[self.row("alpha"),self.row("beta",活動開始時間="2026-12-12",活動結束時間="2026-12-13"),
              self.row("x",活動開始時間="2026-12-12 12:00:00"),
              self.row("clash"),self.row("clash",地點="不同場地"),
              self.row("expired",活動開始時間="2026-12-01",活動結束時間="2026-12-11"),
              self.row("bad-id",title="聯絡人 02-12345678")]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            result=self.run_file(root,rows)
            self.assertEqual(result.returncode,0,result.stderr)
            raw=(root/"_isolated_review/taipei-portal.json").read_bytes()
            snap=json.loads(raw)
            self.assertEqual((snap["coverage"]["candidate_rows"],snap["coverage"]["ambiguous_ids"],
                              snap["coverage"]["invalid_rows"],snap["coverage"]["expired_rows"]),(2,1,2,1))
            self.assertEqual(snap["coverage"]["required_fields_complete"],5)
            self.assertEqual({r["_candidate"]["source_event_id"] for r in snap["review_rows"]},{"alpha","beta"})
            for x in ("someone@example.invalid","asset.invalid","ticket.invalid","不應輸出的聯絡測試","免費"):
                self.assertNotIn(x,raw.decode())
            for r in snap["review_rows"]:
                self.assertEqual(r["_candidate"]["field_evidence"]["Price"],"UNKNOWN")
                self.assertEqual(r["_candidate"]["field_evidence"]["Showtimes"],"UNKNOWN")
            prior_hash=hashlib.sha256(raw).hexdigest()
            board=src._build_open_data_review_board([(raw,prior_hash)],src.utc(self.stamp))
            self.assertEqual({c["period_precision"] for c in board["cards"]},
                             {"LIST_TIMESTAMP_PERIOD_ONLY","LIST_CALENDAR_DAYS_ONLY"})
            board_raw=json.dumps(board,ensure_ascii=False).encode()
            html=src.render_open_data_review_preview(board_raw,hashlib.sha256(board_raw).hexdigest()).decode()
            self.assertIn("臺北市政府資訊局",html)
            self.assertIn("活動區間，非場次",html)
            self.assertIn("未知／未知",html)
            self.assertIn("待驗（HOLD）",html)

    def test_cli_keeps_city_list_id_with_canonically_equivalent_title_and_venue(self):
        # The input stays byte-exact; title and venue representations alone
        # must not make a stable, active event disappear.
        composed = self.row("same", title="Café 城市展", 地點="Café 展演館")
        decomposed = self.row("same", title="Cafe\u0301 城市展", 地點="Cafe\u0301 展演館")
        target = Path("_isolated_review/taipei-portal.json")
        for pair in ((composed, decomposed), (decomposed, composed)):
            for extra in ([], [
                self.row("ordinary"),
                self.row("case"), self.row("Case"),
                self.row("conflict", title="Ａ展"), self.row("conflict", title="A展"),
                self.row("different"), self.row("different", 地點="另一場館"),
                self.row("unsafe"), self.row("unsafe", 地點="<unsafe>"),
                self.row("period"), self.row("period", 活動結束時間="2026-12-13T16:00:00+08:00"),
            ]):
                with self.subTest(order=pair[0]["title"], mixed=bool(extra)):
                    with tempfile.TemporaryDirectory() as d:
                        root = Path(d)
                        rows = [*pair, *extra]
                        raw = json.dumps(rows, ensure_ascii=False).encode()
                        cmd = self.run_file(root, rows)
                        self.assertEqual(cmd.returncode, 0, cmd.stderr)
                        snap = json.loads((root/target).read_bytes())
                        ids = {r["_candidate"]["source_event_id"]: r for r in snap["review_rows"]}
                        self.assertEqual(set(ids), {"same", "ordinary", "case", "Case"} if extra else {"same"})
                        self.assertEqual(ids["same"]["title"], "Café 城市展")
                        self.assertEqual(ids["same"]["location"], "Café 展演館")
                        self.assertEqual(snap["coverage"]["duplicate_identical_rows"], 1)
                        self.assertEqual(snap["coverage"]["ambiguous_ids"], 4 if extra else 0)
                        self.assertEqual(snap["list_sha256"], hashlib.sha256(raw).hexdigest())
                        self.assertEqual((root/"preserved.json").read_bytes(), raw)
                        self.assertEqual(snap["detail_decision"], "HOLD")
                        self.assertEqual(snap["native_get"], 0)
                        self.assertEqual(ids["same"]["_candidate"]["field_evidence"]["Price"], "UNKNOWN")
                        self.assertEqual(ids["same"]["_candidate"]["field_evidence"]["Showtimes"], "UNKNOWN")

    def test_cli_rejects_invalid_numeric_offsets_without_replacing_pinned_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            date_only = self.row("calendar", 活動開始時間="2026-12-12", 活動結束時間="2026-12-14")
            plus = self.row("plus", 活動開始時間="2026-12-12T19:00:00+08:59",
                            活動結束時間="2026-12-13T19:00:00+08:59")
            minus = self.row("minus", 活動開始時間="2026-12-12T12:00:00-05:30",
                             活動結束時間="2026-12-13T12:00:00Z")
            malformed = [
                self.row("bad-start", 活動開始時間="2026-12-12T19:00:00+08:60"),
                self.row("bad-end", 活動結束時間="2026-12-13T19:00:00-00:61"),
                self.row("bad-hour", 活動結束時間="2026-12-13T19:00:00+24:00"),
                self.row("unknown-offset", 活動結束時間="2026-12-13T19:00:00-00:00"),
            ]
            good = self.run_file(root, [date_only, plus, minus, *malformed])
            self.assertEqual(good.returncode, 0, good.stderr)
            target = root / "_isolated_review/taipei-portal.json"
            baseline = target.read_bytes()
            snap = json.loads(baseline)
            rows = {r["_candidate"]["source_event_id"]:r["_candidate"] for r in snap["review_rows"]}
            self.assertEqual(set(rows), {"calendar", "plus", "minus"})
            self.assertEqual(snap["coverage"]["invalid_rows"], len(malformed))
            self.assertEqual(rows["plus"]["period_start_at"], "2026-12-12T10:01:00+00:00")
            self.assertEqual(rows["minus"]["period_start_at"], "2026-12-12T17:30:00+00:00")
            self.assertEqual(rows["calendar"]["period_end_date"], "2026-12-14")
            self.assertTrue(all(row["field_evidence"]["Showtimes"] == "UNKNOWN" for row in rows.values()))
            digest = hashlib.sha256(baseline).hexdigest()
            fail = self.run_file(root, malformed, "2026-12-12T11:00:00Z", "--previous-sha256",
                                 digest, as_of="2026-12-12T11:00:00Z")
            self.assertNotEqual(fail.returncode, 0)
            self.assertIn("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD", fail.stderr)
            self.assertEqual(target.read_bytes(), baseline)

    def test_exact_end_expires_consistently_but_calendar_end_day_remains(self):
        from scripts import p30_multisource_review_lkg as src
        end = "2026-12-12T18:00:00+08:00"
        payload = [self.row("timed", 活動結束時間=end),
                   self.row("date", 活動開始時間="2026-12-12", 活動結束時間="2026-12-12")]
        native = json.dumps(payload, ensure_ascii=False).encode()
        before = src.utc("2026-12-12T09:59:59Z")
        at_end = src.utc(self.stamp)

        def review(as_of):
            return src.taipei_city_121340_list_review(
                raw=native, list_sha256=hashlib.sha256(native).hexdigest(), catalogue=self.source,
                observed_at=before, as_of=as_of)

        def board(candidate, moment):
            raw = json.dumps(candidate).encode()
            return src._build_open_data_review_board([(raw, hashlib.sha256(raw).hexdigest())], moment)

        initial, current = review(before), review(at_end)
        self.assertEqual(current["coverage"]["expired_rows"], 1)
        self.assertEqual(current["coverage"]["candidate_rows"], 1)
        old_board, new_board = board(initial, before), board(initial, at_end)
        self.assertEqual(new_board["coverage"]["expired_rows"], 1)
        self.assertEqual(new_board["cards"], board(current, at_end)["cards"])
        self.assertEqual([m["source_event_id"] for c in new_board["cards"] for m in c["members"]], ["date"])
        old_raw, new_raw = (json.dumps(v).encode() for v in (old_board, new_board))
        diff = src.diff_open_data_review_boards(
            prior_raw=old_raw, prior_sha256=hashlib.sha256(old_raw).hexdigest(),
            candidate_raw=new_raw, candidate_sha256=hashlib.sha256(new_raw).hexdigest())
        self.assertEqual(diff["counts"]["expired"], 1)
        self.assertEqual(diff["counts"]["not_observed"], 0)
        self.assertEqual(diff["lkg_action"], "RETAIN_PINNED_PRIOR")

    def test_unverified_envelope_or_overcap_or_empty_data_hold_last_known_good(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            result=self.run_file(root,[self.row("first")])
            self.assertEqual(result.returncode,0,result.stderr)
            out=root/"_isolated_review/taipei-portal.json"
            original=out.read_bytes()
            prior=hashlib.sha256(original).hexdigest()
            for payload,mark in (({"data":[self.row("x")]},"UNVERIFIED_JSON_ENVELOPE"),
                                 ([self.row(f"r-{i}") for i in range(51)],"UNVERIFIED_JSON_ENVELOPE"),
                                 ([self.row("x",活動開始時間="2026/12/12")],"NO_ACTIVE_CANDIDATES")):
                r=self.run_file(root,payload,self.stamp,"--previous-sha256",prior)
                self.assertNotEqual(r.returncode,0)
                self.assertIn(mark,r.stderr)
                self.assertEqual(out.read_bytes(),original)


class OpenDataReviewBoardCLI(unittest.TestCase):
    stamp="2026-12-12T10:00:00+00:00"

    def packets(self, *, second=False, venue="示範展覽室"):
        from scripts import p30_multisource_review_lkg as src
        x=NTPC123038Candidate()._inputs()
        ntpc=src._ntpc_candidate_review(**{k:v for k,v in x.items() if not k.startswith("detail")},
                                        detail_hold="NOT_ATTEMPTED")
        ce=CultureExpress151940FileOnlyTest()
        row=ce.row("board-1",Venue=venue,StartDate="2026-12-01",EndDate="2026-12-30")
        more=[row,dict(row,ID="board-2")] if second else [row]
        raw=json.dumps(more,ensure_ascii=False).encode()
        taipei=src.cultureexpress_151940_list_review(raw=raw,list_sha256=hashlib.sha256(raw).hexdigest(),
                 catalogue=ce.catalogue,observed_at=src.utc(self.stamp),as_of=src.utc(self.stamp))
        return ntpc,taipei

    def stage(self, root, docs, now=None):
        iso=root/"_isolated_review"
        iso.mkdir(exist_ok=True)
        entries=[]
        for j,doc in enumerate(docs):
            path=iso/f"source-{j}.json"
            blob=json.dumps(doc,ensure_ascii=False).encode()
            path.write_bytes(blob)
            entries.append({"file":path.name,"sha256":hashlib.sha256(blob).hexdigest()})
        (root/"board-input.json").write_text(json.dumps({"as_of":now or self.stamp,"snapshots":entries}))
        return iso/"board.json",entries

    def run_board(self, root, *flags):
        repo=Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                "--open-data-review-board","--input","board-input.json","--output","_isolated_review/board.json",*flags],
                cwd=root,env={**os.environ,"PYTHONPATH":str(repo)+os.pathsep+os.environ.get("PYTHONPATH","")},
                capture_output=True,text=True,timeout=6)

    def test_board_cannot_backdate_newer_source_snapshot_or_its_filtered_rows(self):
        city=TaipeiCity121340FileOnlyTest()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            earlier=self.stamp
            actual_observation="2026-12-12T10:01:00Z"
            actual_evaluation="2026-12-12T10:03:00Z"
            new_board_time="2026-12-12T10:02:00Z"
            original=city.row("same", 地點="原有場館")
            changed=city.row("same", 地點="更新場館")
            ingest=city.run_file(root,[original],earlier,as_of=earlier)
            self.assertEqual(ingest.returncode,0,ingest.stderr)
            source=root/"_isolated_review/taipei-portal.json"
            source_prior=source.read_bytes()
            old,_=self.stage(root,[json.loads(source_prior)],earlier)
            result=self.run_board(root)
            self.assertEqual(result.returncode,0,result.stderr)
            prior=old.read_bytes()
            pinned=hashlib.sha256(prior).hexdigest()
            self.assertEqual(json.loads(prior)["cards"][0]["location"],"原有場館")

            changed_rows=[changed,city.row("expired-by-source",
                          活動結束時間="2026-12-12T18:02:30+08:00")]
            result=city.run_file(root,changed_rows,actual_observation,"--previous-sha256",
                                 hashlib.sha256(source_prior).hexdigest(),as_of=actual_evaluation)
            self.assertEqual(result.returncode,0,result.stderr)
            new_snapshot=json.loads(source.read_bytes())
            self.assertEqual(new_snapshot["coverage"]["expired_rows"],1)
            for stamp in ("2026-12-12T10:00:30Z",new_board_time):
                with self.subTest(stamp=stamp):
                    self.stage(root,[new_snapshot],stamp)
                    result=self.run_board(root,"--previous-sha256",pinned)
                    self.assertNotEqual(result.returncode,0,result.stderr)
                    self.assertIn("OD_BOARD_FUTURE_SNAPSHOT_RETAIN_LKG_HOLD",result.stderr)
                    self.assertEqual(old.read_bytes(),prior)

            for damaged,stamp,error in [
                (dict(new_snapshot, observed_at="2026-12-12T10:04:00Z"),actual_evaluation,
                 "OD_BOARD_SNAPSHOT_CLOCK_ORDER_HOLD"),
                (dict(new_snapshot, observed_at=None),actual_evaluation,"OD_REVIEW_CLOCK_HOLD"),
                (dict(new_snapshot, as_of="2026-12-12T19:03:00+08:60"),actual_evaluation,
                 "OD_REVIEW_CLOCK_HOLD"),
                (new_snapshot,"2026-12-12T19:03:00+08:60","OD_REVIEW_CLOCK_HOLD"),
                (new_snapshot,"2026-12-12T10:03:00-00:00","OD_REVIEW_CLOCK_HOLD")]:
                self.stage(root,[damaged],stamp)
                result=self.run_board(root,"--previous-sha256",pinned)
                self.assertNotEqual(result.returncode,0,result.stderr)
                self.assertIn(error,result.stderr)
                self.assertEqual(old.read_bytes(),prior)

            self.stage(root,[new_snapshot],"2026-12-12T18:03:00+08:00")
            result=self.run_board(root,"--previous-sha256",pinned)
            self.assertEqual(result.returncode,0,result.stderr)
            advanced=old.read_bytes()
            self.assertEqual(json.loads(advanced)["cards"][0]["location"],"更新場館")
            self.stage(root,[new_snapshot],"2026-12-12T10:04:00Z")
            result=self.run_board(root,"--previous-sha256",hashlib.sha256(advanced).hexdigest())
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(old.read_bytes())["cards"][0]["location"],"更新場館")

    def test_review_only_groups_two_sources_without_identity_merge(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            dest,entries=self.stage(root,self.packets())
            r=self.run_board(root)
            self.assertEqual(r.returncode,0,r.stderr)
            report=json.loads(r.stdout)
            board=json.loads(dest.read_text())
            self.assertEqual(report["coverage"],{"sources":2,"input_rows":2,"expired_rows":0,"display_cards":1,
                                                  "possible_duplicate_groups":1,"retained_source_rows":2})
            self.assertEqual(board["identity_merges"],0)
            card,=board["cards"]
            self.assertEqual(card["group_decision"],"POSSIBLE_DUPLICATE_REVIEW")
            self.assertEqual([m["source_id"] for m in card["members"]],["NTPC123038","TAIPEI151940"])
            self.assertTrue(all(m["attribution"] and m["license"] for m in card["members"]))
            self.assertEqual((card["price"],card["showtimes"],card["detail"]),("UNKNOWN","UNKNOWN","HOLD"))
            self.assertEqual([i["snapshot_sha256"] for i in board["inputs"]],[e["sha256"] for e in entries])

    def test_same_publisher_collision_or_distinct_place_stays_separate(self):
        with tempfile.TemporaryDirectory() as d:
            for n,opts,expected,count in (("a",{"second":True},"AMBIGUOUS_RETAIN_SEPARATE",3),
                                         ("b",{"venue":"不同場館"},"SINGLE",2)):
                root=Path(d)/n
                root.mkdir()
                dest,_=self.stage(root,self.packets(**opts))
                r=self.run_board(root)
                self.assertEqual(r.returncode,0,r.stderr)
                board=json.loads(dest.read_text())
                self.assertEqual(len(board["cards"]),count)
                self.assertEqual({c["group_decision"] for c in board["cards"]},{expected})
                self.assertEqual(board["coverage"]["retained_source_rows"],count)

    def test_timed_list_end_is_not_rounded_to_taiwan_midnight_in_board_or_diff(self):
        from scripts import p30_multisource_review_lkg as src

        fixture = Tourism7778Candidate()
        # Synthetic preserved XML; no source access. Add a date-only peer of
        # the same end day to distinguish precise expiry from date expiry.
        before = "2026-12-13T07:44:59Z"
        at_end = "2026-12-13T15:45:00+08:00"
        after = "2026-12-13T07:45:01+00:00"
        listing = src.tourism_7778_review(
            listing=fixture.LIST, event_id=fixture.EVENT_ID, as_of=src.utc(before),
            list_sha256=hashlib.sha256(fixture.LIST).hexdigest(), detail_hold="NOT_ATTEMPTED")
        ce = CultureExpress151940FileOnlyTest()
        raw = json.dumps([ce.row("whole-day", EndDate="2026-12-13")], ensure_ascii=False).encode()
        date_only = src.cultureexpress_151940_list_review(
            raw=raw, list_sha256=hashlib.sha256(raw).hexdigest(), catalogue=ce.catalogue,
            observed_at=src.utc(before), as_of=src.utc(before))
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path, entries = self.stage(root, [listing, date_only], before)
            source_bytes = [(path.parent / x["file"]).read_bytes() for x in entries]
            result = self.run_board(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            old_digest = json.loads(result.stdout)["isolated_sha256"]
            prior = json.loads(path.read_bytes())
            self.assertEqual(prior["coverage"]["retained_source_rows"], 2)
            self.assertEqual(prior["coverage"]["expired_rows"], 0)
            for stamp in (at_end, after):
                self.stage(root, [listing, date_only], stamp)
                result = self.run_board(root, "--previous-sha256", old_digest)
                self.assertEqual(result.returncode, 0, result.stderr)
                old_digest = json.loads(result.stdout)["isolated_sha256"]
                final = json.loads(path.read_bytes())
                self.assertEqual(final["coverage"]["expired_rows"], 1)
                card, = final["cards"]
                self.assertEqual([m["source_event_id"] for m in card["members"]], ["whole-day"])
                self.assertEqual((card["price"], card["showtimes"], card["detail"]),
                                 ("UNKNOWN", "UNKNOWN", "HOLD"))
                self.assertEqual((final["native_get"], final["published_delta"],
                                  final["independently_accepted_fields"]), (0, 0, 0))
            diff = OpenDataBoardDiffCLI()
            diff.stage(root, prior, final)
            result = diff.run_cli(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            delta = json.loads((path.parent / "diff.json").read_bytes())
            self.assertEqual((delta["counts"]["expired"], delta["counts"]["not_observed"]), (1, 0))
            change, = delta["changes"]
            self.assertEqual(change["record_id"], "TOURISM7778:" + fixture.EVENT_ID)
            self.assertEqual(change["state"], "EXPIRED_BY_PRIOR_PERIOD")
            self.assertEqual(delta["lkg_action"], "RETAIN_PINNED_PRIOR")
            self.assertEqual([(path.parent / x["file"]).read_bytes() for x in entries], source_bytes)
            final_bytes = path.read_bytes()
            self.stage(root, [listing, date_only], "2026-12-13T16:00:00Z")
            result = self.run_board(root, "--previous-sha256", old_digest)
            self.assertEqual(result.returncode,0,result.stderr)
            digest=json.loads(result.stdout)["isolated_sha256"]
            empty=json.loads(path.read_bytes())
            self.assertEqual(empty["cards"],[])
            self.assertEqual(empty["coverage"],{"sources":2,"input_rows":2,"expired_rows":2,
                "display_cards":0,"possible_duplicate_groups":0,"retained_source_rows":0})
            self.assertEqual((empty["native_get"],empty["published_delta"],
                              empty["independently_accepted_fields"]),(0,0,0))
            self.assertEqual(self.run_board(root,"--previous-sha256",digest).returncode,0)
            self.assertEqual([(path.parent / x["file"]).read_bytes() for x in entries], source_bytes)
            diff.stage(root,prior,empty)
            result=diff.run_cli(root,"empty-diff.json")
            self.assertEqual(result.returncode,0,result.stderr)
            delta=json.loads((path.parent/"empty-diff.json").read_bytes())
            self.assertEqual((delta["counts"]["expired"],delta["counts"]["not_observed"]),(2,0))
            self.assertEqual(delta["lkg_action"],"RETAIN_PINNED_PRIOR")
            self.assertEqual(json.loads(final_bytes)["coverage"]["display_cards"],1)
            preview=OpenDataReviewPreviewCLI()
            preview.write_manifest(root,empty)
            result=preview.run_cli(root)
            self.assertEqual(result.returncode,0,result.stderr)
            output=(path.parent/"preview.html").read_bytes()
            self.assertIn("此快照中可核對的候選活動期間皆已結束",output.decode())
            self.assertNotIn("<article>",output.decode())
            for mutate in (lambda b:b["coverage"].update(expired_rows=1),
                           lambda b:b["coverage"].update(display_cards=False),
                           lambda b:b["coverage"].update(input_rows=0),
                           lambda b:b["inputs"][0].update(source_id="unknown"),
                           lambda b:b["inputs"][0].update(snapshot_sha256="bad")):
                bad=copy.deepcopy(empty)
                mutate(bad)
                preview.write_manifest(root,bad)
                self.assertIn("OD_PREVIEW_EMPTY_EVIDENCE_HOLD",preview.run_cli(root).stderr)
                self.assertEqual((path.parent/"preview.html").read_bytes(),output)

    def test_zero_candidate_does_not_remove_unexpired_prior_or_missing_source(self):
        from scripts import p30_multisource_review_lkg as src
        ce=CultureExpress151940FileOnlyTest()
        observed="2026-12-12T10:00:00+00:00"
        tomorrow="2026-12-13T16:00:00+00:00"
        raw=json.dumps([ce.row("other",StartDate="2026-12-10",EndDate="2026-12-13")]).encode()
        expiring=src.cultureexpress_151940_list_review(raw=raw,list_sha256=hashlib.sha256(raw).hexdigest(),
            catalogue=ce.catalogue,observed_at=src.utc(observed),as_of=src.utc(observed))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            target,_=self.stage(root,self.packets()[1:])
            r=self.run_board(root)
            self.assertEqual(r.returncode,0,r.stderr)
            original=target.read_bytes()
            digest=json.loads(r.stdout)["isolated_sha256"]
            self.stage(root,[expiring],tomorrow)
            r=self.run_board(root,"--previous-sha256",digest)
            self.assertIn("OD_BOARD_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD",r.stderr)
            self.assertEqual(target.read_bytes(),original)
            # A different output can produce a valid zero-card board, but
            # pairing it with an unexpired prior must apply the same fence.
            comparison=OpenDataBoardDiffCLI()
            new=comparison.board([expiring],tomorrow)
            pinned_prior=json.loads(original)
            comparison.stage(root,pinned_prior,new)
            iso=target.parent
            result=comparison.run_cli(root)
            self.assertIn("OD_DIFF_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD",result.stderr)
            self.assertFalse((iso/"diff.json").exists())
            preview=OpenDataReviewPreviewCLI()
            manifest=root/"preview-input.json"
            manifest.write_text(json.dumps({"file":"prior.json",
                "sha256":hashlib.sha256((iso/"prior.json").read_bytes()).hexdigest()}))
            result=preview.run_cli(root)
            self.assertEqual(result.returncode,0,result.stderr)
            previous_html=(iso/"preview.html").read_bytes()
            manifest.write_text(json.dumps({
                "file":"candidate.json","sha256":hashlib.sha256((iso/"candidate.json").read_bytes()).hexdigest(),
                "prior":{"file":"prior.json","sha256":hashlib.sha256((iso/"prior.json").read_bytes()).hexdigest()}}))
            result=preview.run_cli(root)
            self.assertIn("OD_DIFF_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD",result.stderr)
            self.assertEqual((iso/"preview.html").read_bytes(),previous_html)
            # Empty original row arrays still aren't coverage of expired activity.
            missing=copy.deepcopy(expiring)
            missing["review_rows"]=[]
            self.stage(root,[missing],tomorrow)
            self.assertIn("OD_BOARD_ROW_CAP_HOLD",self.run_board(root,"--previous-sha256",digest).stderr)
            self.assertEqual(target.read_bytes(),original)

    def test_tampered_snapshot_and_missing_source_leave_board_lkg_alone(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            packets=self.packets()
            dest,entries=self.stage(root,packets)
            r=self.run_board(root)
            self.assertEqual(r.returncode,0,r.stderr)
            first=dest.read_bytes()
            sha=json.loads(r.stdout)["isolated_sha256"]
            self.assertEqual(self.run_board(root,"--previous-sha256",sha).returncode,0)
            (root/"_isolated_review"/entries[0]["file"]).write_text("{}")
            self.assertNotEqual(self.run_board(root,"--previous-sha256",sha).returncode,0)
            self.assertEqual(dest.read_bytes(),first)
            self.stage(root,packets[1:],"2026-12-12T10:01:00+00:00")
            self.assertIn("MISSING_SOURCE_RETAIN_LKG",self.run_board(root,"--previous-sha256",sha).stderr)
            self.assertEqual(dest.read_bytes(),first)
            tampered=copy.deepcopy(packets[1])
            tampered["review_rows"][0]["_candidate"]["published"]=True
            self.stage(root,[packets[0],tampered],"2026-12-12T10:02:00+00:00")
            self.assertIn("ROW_BINDING_HOLD",self.run_board(root,"--previous-sha256",sha).stderr)
            self.assertEqual(dest.read_bytes(),first)


class OpenDataBoardDiffCLI(unittest.TestCase):
    def board(self, packets, stamp):
        from scripts import p30_multisource_review_lkg as src
        blobs=[json.dumps(p,ensure_ascii=False).encode() for p in packets]
        return src._build_open_data_review_board([(b,hashlib.sha256(b).hexdigest()) for b in blobs],
                                                 src.utc(stamp))

    def stage(self, root, prior, candidate):
        iso=root/"_isolated_review"
        iso.mkdir(exist_ok=True)
        manifest={}
        for label,value in (("prior",prior),("candidate",candidate)):
            body=json.dumps(value,ensure_ascii=False).encode()
            name=label+".json"
            (iso/name).write_bytes(body)
            manifest[label]={"file":name,"sha256":hashlib.sha256(body).hexdigest()}
        m=root/"diff-input.json"
        m.write_text(json.dumps(manifest))
        return m

    def run_cli(self, root, output="diff.json"):
        repo=Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                "--open-data-board-diff","--input","diff-input.json","--output","_isolated_review/"+output],
                cwd=root,env={**os.environ,"PYTHONPATH":str(repo)+os.pathsep+os.environ.get("PYTHONPATH","")},
                capture_output=True,text=True,timeout=8)

    def test_real_diff_detects_venue_and_duplicate_reclassification_without_touching_lkg(self):
        case=OpenDataReviewBoardCLI()
        prior=self.board(case.packets(),case.stamp)
        candidate=self.board(case.packets(second=True,venue="替代場館"),"2026-12-12T10:02:00+00:00")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            path=self.stage(root,prior,candidate)
            iso=root/"_isolated_review"
            original=(iso/"prior.json").read_bytes()
            contender=(iso/"candidate.json").read_bytes()
            r=self.run_cli(root)
            self.assertEqual(r.returncode,0,r.stderr)
            report=json.loads((iso/"diff.json").read_bytes())
            self.assertEqual((report["counts"]["added"],report["counts"]["fields_changed"],
                              report["counts"]["group_only_changed"]),(1,1,1))
            self.assertEqual(report["lkg_action"],"RETAIN_PINNED_PRIOR")
            self.assertEqual(report["sources_with_changed_list_sha256"],["TAIPEI151940"])
            change,=[v for v in report["changes"] if v["state"]=="FIELD_CHANGE_REVIEW_ONLY"]
            self.assertEqual(change["changed_fields"],["location"])
            self.assertTrue(change["list_receipt_changed"])
            self.assertEqual((report["identity_merges"],report["published_delta"]),(0,0))
            self.assertEqual((iso/"prior.json").read_bytes(),original)
            self.assertEqual((iso/"candidate.json").read_bytes(),contender)
            baseline=(iso/"diff.json").read_bytes()
            self.assertIn("INPUT_OUTPUT_COLLISION",self.run_cli(root,"prior.json").stderr)
            self.assertEqual((iso/"prior.json").read_bytes(),original)
            bad=json.loads(path.read_text())
            bad["candidate"]["sha256"]="0"*64
            path.write_text(json.dumps(bad))
            self.assertNotEqual(self.run_cli(root).returncode,0)
            self.assertEqual((iso/"diff.json").read_bytes(),baseline)
            missing=self.board(case.packets()[1:],"2026-12-12T10:03:00+00:00")
            self.stage(root,prior,missing)
            self.assertIn("MISSING_SOURCE_RETAIN_LKG_HOLD",self.run_cli(root).stderr)
            self.assertEqual((iso/"diff.json").read_bytes(),baseline)

    def test_cluster_preserves_each_publisher_labels_and_diffs_by_source_id(self):
        from scripts import p30_multisource_review_lkg as src

        case=OpenDataReviewBoardCLI()
        def packets(nt_title,ce_title,ce_venue):
            nt=NTPC123038Candidate()._inputs()
            raw=nt["listing"].replace("合成展覽".encode(),nt_title.encode()).replace(
                "示範展覽室".encode(),b"DEMO HALL")
            nt_doc=src._ntpc_candidate_review(**{
                **{k:v for k,v in nt.items() if not k.startswith("detail")},
                "listing":raw,"list_sha256":hashlib.sha256(raw).hexdigest()},
                detail_hold="NOT_ATTEMPTED")
            ce=CultureExpress151940FileOnlyTest()
            raw=json.dumps([ce.row("board-1",Caption=ce_title,Venue=ce_venue,
                StartDate="2026-12-01",EndDate="2026-12-30")],ensure_ascii=False).encode()
            ce_doc=src.cultureexpress_151940_list_review(raw=raw,list_sha256=hashlib.sha256(raw).hexdigest(),
                     catalogue=ce.catalogue,observed_at=src.utc(case.stamp),as_of=src.utc(case.stamp))
            return nt_doc,ce_doc

        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            initial=packets("DEMO SHOW","Demo Show","Demo Hall")
            old_file,_=case.stage(root,initial)
            process=case.run_board(root)
            self.assertEqual(process.returncode,0,process.stderr)
            prior=json.loads(old_file.read_bytes())
            card,=prior["cards"]
            self.assertEqual(card["group_decision"],"POSSIBLE_DUPLICATE_REVIEW")
            self.assertEqual([m["observed_labels"] for m in card["members"]],[
                {"title":"DEMO SHOW","location":"DEMO HALL"},
                {"title":"Demo Show","location":"Demo Hall"}])
            next_stamp="2026-12-12T10:04:00+00:00"
            for label,edited,expected_source,field in (
                    ("representative",packets("demo show","Demo Show","Demo Hall"),"NTPC123038","title"),
                    ("other",packets("DEMO SHOW","Demo Show","demo hall"),"TAIPEI151940","location")):
                candidate=self.board(edited,next_stamp)
                self.assertEqual(candidate["cards"][0]["group_id"],card["group_id"])
                self.stage(root,prior,candidate)
                pinned=(root/"_isolated_review/prior.json").read_bytes()
                process=self.run_cli(root,label+".json")
                self.assertEqual(process.returncode,0,process.stderr)
                report=json.loads((root/"_isolated_review"/(label+".json")).read_bytes())
                change,=report["changes"]
                self.assertEqual((change["source_id"],change["changed_fields"]),(expected_source,[field]))
                self.assertFalse(change["display_group_changed"])
                self.assertTrue(change["list_receipt_changed"])
                self.assertEqual(report["normalized_legacy_label_comparisons"],0)
                self.assertEqual((root/"_isolated_review/prior.json").read_bytes(),pinned)

            prior_legacy=copy.deepcopy(prior)
            for member in prior_legacy["cards"][0]["members"]:
                del member["observed_labels"]
            old_file.write_text(json.dumps(prior_legacy,ensure_ascii=False))
            legacy_bytes=old_file.read_bytes()
            legacy_digest=hashlib.sha256(legacy_bytes).hexdigest()
            process=case.run_board(root,"--previous-sha256",legacy_digest)
            self.assertEqual(process.returncode,0,process.stderr)
            self.assertEqual(old_file.read_bytes(),legacy_bytes)
            self.stage(root,prior_legacy,candidate)
            process=self.run_cli(root,"legacy.json")
            self.assertEqual(process.returncode,0,process.stderr)
            report=json.loads((root/"_isolated_review/legacy.json").read_bytes())
            self.assertEqual(report["changes"],[])
            self.assertEqual(report["normalized_legacy_label_comparisons"],2)
            new_raw=(root/"_isolated_review/candidate.json").read_bytes()
            rendered=src.render_open_data_review_preview(new_raw,hashlib.sha256(new_raw).hexdigest(),
                        prior_raw=legacy_bytes,prior_sha256=legacy_digest).decode()
            self.assertIn("來源場地：demo hall",rendered)
            self.assertIn("僅比較標準化後的值",rendered)

            for corrupted in ("other legitimate-looking hall","<script>alert(1)</script>"):
                bad=copy.deepcopy(candidate)
                bad["cards"][0]["members"][1]["observed_labels"]["location"]=corrupted
                self.stage(root,prior,bad)
                process=self.run_cli(root,"bad.json")
                self.assertIn("OD_PREVIEW_SOURCE_LABEL_BINDING_HOLD",process.stderr)
                self.assertFalse((root/"_isolated_review/bad.json").exists())

    def test_disappeared_same_publisher_id_is_not_marked_expired_or_deleted(self):
        case=OpenDataReviewBoardCLI()
        old=self.board(case.packets(second=True),case.stamp)
        new=self.board(case.packets(),"2026-12-12T10:02:00+00:00")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.stage(root,old,new)
            r=self.run_cli(root)
            self.assertEqual(r.returncode,0,r.stderr)
            report=json.loads((root/"_isolated_review/diff.json").read_bytes())
            self.assertEqual((report["counts"]["expired"],report["counts"]["not_observed"]),(0,1))
            self.assertTrue(any(x["record_id"]=="TAIPEI151940:board-2" and
                                x["state"]=="NOT_OBSERVED_RETAIN_LKG_REVIEW" for x in report["changes"]))


class OpenDataReviewPreviewCLI(unittest.TestCase):
    def stage(self, root):
        from scripts import p30_multisource_review_lkg as src
        case=OpenDataReviewBoardCLI()
        blobs=[json.dumps(d,ensure_ascii=False).encode() for d in case.packets()]
        result=src._build_open_data_review_board([(b,hashlib.sha256(b).hexdigest()) for b in blobs],
                                                  src.utc(case.stamp))
        self.write_manifest(root,result)
        return result

    def write_manifest(self, root, result):
        p=root/"_isolated_review"
        p.mkdir(exist_ok=True)
        raw=json.dumps(result,ensure_ascii=False).encode()
        (p/"board.json").write_bytes(raw)
        (root/"preview-input.json").write_text(json.dumps({"file":"board.json",
                                                              "sha256":hashlib.sha256(raw).hexdigest()}))

    def run_cli(self, root, output="_isolated_review/preview.html"):
        repo=Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                "--open-data-review-preview","--input","preview-input.json","--output",output],
                cwd=root,env={**os.environ,"PYTHONPATH":str(repo)+os.pathsep+os.environ.get("PYTHONPATH","")},
                capture_output=True,text=True,timeout=6)

    def test_actual_cli_renders_unknowns_two_attributions_and_no_network_markup(self):
        from html.parser import HTMLParser
        class Tags(HTMLParser):
            def __init__(self):
                super().__init__()
                self.types=[]
                self.external=[]
            def handle_starttag(self, tag, attrs):
                self.types.append(tag)
                self.external.extend((tag,k,v) for k,v in attrs if k in ("src","href","action","srcset"))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.stage(root)
            r=self.run_cli(root)
            self.assertEqual(r.returncode,0,r.stderr)
            target=root/"_isolated_review/preview.html"
            raw=target.read_bytes()
            doc=raw.decode()
            self.assertEqual(json.loads(r.stdout)["html_sha256"],hashlib.sha256(raw).hexdigest())
            for word in ("未發布・原件取得未驗證","可能重複・待審閱","未知／未知",
                         "待驗（HOLD）","來源與顯名（2）","臺北市政府文化局","新北市政府研究發展考核委員會"):
                self.assertIn(word,doc)
            self.assertIn("default-src 'none'",doc)
            tags=Tags()
            tags.feed(doc)
            self.assertNotIn("script",tags.types)
            self.assertEqual(tags.types.count("details"),1)
            self.assertEqual(tags.external,[])
            self.assertEqual(self.run_cli(root).returncode,0)
            self.assertEqual(raw,target.read_bytes())

    def test_cli_preserves_subminute_activity_periods_in_preview(self):
        city=TaipeiCity121340FileOnlyTest()
        tourism=Tourism7778Candidate()
        board=OpenDataReviewBoardCLI()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            timed=city.row("seconds", 活動開始時間="2026-12-12T11:00:05Z",
                           活動結束時間="2026-12-12T19:00:55+08:00")
            calendar=city.row("calendar", 活動開始時間="2026-12-12", 活動結束時間="2026-12-13")
            minute=city.row("minutes", 活動開始時間="2026-12-12T20:00+08:00",
                            活動結束時間="2026-12-12T21:00:00+08:00")
            imported=city.run_file(root,[timed,calendar,minute])
            self.assertEqual(imported.returncode,0,imported.stderr)

            listing=tourism.LIST.replace(b"T10:00:00+08:00",b"T10:00:00.000001+08:00")
            (root/"EventList.xml").write_bytes(listing)
            manifest={k:v for k,v in tourism._manifest(listing=listing).items() if not k.startswith("detail_")}
            manifest["detail_hold_reason"]="NOT_ATTEMPTED"
            source=root/"tourism-input.json"
            source.write_text(json.dumps(manifest),encoding="utf-8")
            iso=root/"_isolated_review"
            imported=OpenDataListOnlyCandidate()._run_cli(root,source,iso/"od.json","--tourism-7778",
                                                           "--open-data-list-only")
            self.assertEqual(imported.returncode,0,imported.stderr)
            snapshots=[{"file":name,"sha256":hashlib.sha256((iso/name).read_bytes()).hexdigest()}
                       for name in ("taipei-portal.json","od.json")]
            (root/"board-input.json").write_text(json.dumps({"as_of":board.stamp,"snapshots":snapshots}))
            built=board.run_board(root)
            self.assertEqual(built.returncode,0,built.stderr)
            raw=(iso/"board.json").read_bytes()
            self.assertEqual(len(json.loads(raw)["cards"]),4)
            (root/"preview-input.json").write_text(json.dumps({"file":"board.json",
                                                               "sha256":hashlib.sha256(raw).hexdigest()}))
            rendered=self.run_cli(root)
            self.assertEqual(rendered.returncode,0,rendered.stderr)
            html=(iso/"preview.html").read_text(encoding="utf-8")
            for expected in (
                "2026-12-12 19:00:05 至 2026-12-12 19:00:55（活動區間，非場次）",
                "2026-12-13 10:00:00.000001 至 2026-12-13 15:45（活動區間，非場次）",
                "2026-12-12 20:00 至 2026-12-12 21:00（活動區間，非場次）",
                "2026-12-12 至 2026-12-13（日期範圍）",
            ):
                self.assertIn(expected,html)
            self.assertNotIn("2026-12-12 19:00 至 2026-12-12 19:00",html)
            self.assertEqual(html.count("未知／未知"),4)
            self.assertEqual(html.count("待驗（HOLD）"),4)

    def test_mobile_preview_compares_two_pins_and_preserves_previous_html_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            case=OpenDataReviewBoardCLI()
            diff=OpenDataBoardDiffCLI()
            before=diff.board(case.packets(second=True),case.stamp)
            after=diff.board(case.packets(venue="替代場館"),"2026-12-12T10:02:00+00:00")
            manifest=diff.stage(root,before,after)
            refs=json.loads(manifest.read_text())
            packet={**refs["candidate"],"prior":refs["prior"]}
            (root/"preview-input.json").write_text(json.dumps(packet))
            ok=self.run_cli(root)
            self.assertEqual(ok.returncode,0,ok.stderr)
            iso=root/"_isolated_review"
            target=iso/"preview.html"
            first=target.read_bytes()
            doc=first.decode()
            self.assertIn('name="viewport"',doc)
            self.assertIn("與前版比較",doc)
            self.assertIn("欄位變動 1",doc)
            self.assertIn("本次未見 1",doc)
            self.assertIn("本次未見不等於活動刪除",doc)
            self.assertIn("場地",doc)
            self.assertIn("TAIPEI151940:board-2",doc)
            self.assertIn("待驗（HOLD）",doc)
            self.assertNotIn("<script",doc)
            baseline_board=(iso/"prior.json").read_bytes()
            for ref in ({"file":"prior.json","sha256":"0"*64},
                        {"file":"../prior.json","sha256":refs["prior"]["sha256"]}):
                (root/"preview-input.json").write_text(json.dumps({**packet,"prior":ref}))
                self.assertNotEqual(self.run_cli(root).returncode,0)
                self.assertEqual(target.read_bytes(),first)
                self.assertEqual((iso/"prior.json").read_bytes(),baseline_board)
            (root/"preview-input.json").write_text(json.dumps({**refs["prior"],"prior":refs["candidate"]}))
            stale=self.run_cli(root)
            self.assertIn("OD_DIFF_STALE_OR_MISSING_SOURCE_RETAIN_LKG_HOLD",stale.stderr)
            self.assertEqual(target.read_bytes(),first)

    def test_bad_digest_promotion_or_untrusted_markup_do_not_replace_existing_preview(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            board=self.stage(root)
            dest=root/"_isolated_review/preview.html"
            self.assertEqual(self.run_cli(root).returncode,0)
            original=dest.read_bytes()
            board_path=root/"_isolated_review/board.json"
            board_path.write_text("{}")
            self.assertNotEqual(self.run_cli(root).returncode,0)
            self.assertEqual(dest.read_bytes(),original)
            for fn,err in (
                (lambda b:b.update(identity_merges=1),"OD_PREVIEW_BOARD_AUTHORITY_HOLD"),
                (lambda b:b["cards"][0].update(title='<img src="https://invalid/">'),"OD_PREVIEW_CARD_SCHEMA_HOLD"),
                (lambda b:b["cards"][0]["members"][0].update(catalogue="https://invalid/"),"OD_PREVIEW_SOURCE_BINDING_HOLD"),
            ):
                edited=copy.deepcopy(board)
                fn(edited)
                self.write_manifest(root,edited)
                self.assertIn(err,self.run_cli(root).stderr)
                self.assertEqual(dest.read_bytes(),original)
            self.write_manifest(root,board)
            self.assertIn("ISOLATED_OUTPUT_ONLY_HOLD",self.run_cli(root,"formal.html").stderr)



class MobilePinnedListCandidateCatalogTest(unittest.TestCase):
    target="_isolated_review/.eventradar-v3-candidate/catalog.db"

    def invoke(self, root, *args):
        repo=Path(__file__).resolve().parents[2]
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",*args],
                              cwd=root, env={**os.environ,"PYTHONPATH":str(repo)},capture_output=True,
                              text=True,timeout=8)

    def source(self, root, stamp, venue):
        city=TaipeiCity121340FileOnlyTest()
        original=root/"_isolated_review/taipei-portal.json"
        previous=("--previous-sha256",hashlib.sha256(original.read_bytes()).hexdigest()) if original.exists() else ()
        row=city.row("catalog-1",地點=venue)
        r=city.run_file(root,[row],stamp,*previous,as_of=stamp)
        self.assertEqual(r.returncode,0,r.stderr)
        digest=hashlib.sha256(original.read_bytes()).hexdigest()
        manifest={"as_of":stamp,"snapshots":[{"file":original.name,"sha256":digest}]}
        (root/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
        return manifest

    def store(self, root, pin=None):
        flags=("--previous-sha256",pin) if pin else ()
        return self.invoke(root,"--open-data-review-board","--mobile-catalog","--input","manifest.json",
                           "--output",self.target,*flags)

    def readback(self, root, pin):
        return self.invoke(root,"--open-data-mobile-catalog-readback","--input",self.target,"--previous-sha256",pin)

    def test_catalog_requires_canonical_board_coverage_counters(self):
        from scripts import p30_multisource_review_lkg as src
        builder=OpenDataReviewBoardCLI()
        packets=builder.packets()
        cases=(OpenDataBoardDiffCLI().board(packets,builder.stamp),
               OpenDataBoardDiffCLI().board(packets,"2027-01-01T00:00:00+00:00"))

        def validate(board):
            raw=src._mobile_export_json(board)
            return src._mobile_candidate_validated_board(raw,hashlib.sha256(raw).hexdigest())

        self.assertTrue(cases[0]["cards"])
        self.assertFalse(cases[1]["cards"])
        for board in cases:
            self.assertEqual(validate(board),board)

        board=cases[0]
        good=board["coverage"]
        invalid=[None,[],{**good,"count":0},{k:v for k,v in good.items() if k!="sources"},
                 {**good,"input_rows":True},{**good,"expired_rows":0.0},
                 {**good,"input_rows":src._CE_MAX_ROWS+1},{**good,"expired_rows":-1}]
        invalid.extend({**good,key:good[key]+1} for key in good)
        for i,counters in enumerate(invalid):
            with self.subTest(case=i), self.assertRaisesRegex(
                    ValueError,r"^MOBILE_CANDIDATE_COVERAGE_HOLD$"):
                validate({**board,"coverage":counters})

    def test_catalog_readback_applies_same_retain_lkg_check_as_append(self):
        from scripts import p30_multisource_review_lkg as src
        original=src.diff_open_data_review_boards
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"_isolated_review").mkdir(mode=0o700)
            self.source(root,"2026-12-12T10:00:00Z","場地一")
            before=json.loads(self.store(root).stdout)["revision_sha256"]
            self.source(root,"2026-12-12T10:01:00Z","場地二")
            latest=self.store(root,before)
            self.assertEqual(latest.returncode,0,latest.stderr)
            pinned=json.loads(latest.stdout)["revision_sha256"]
            expected=self.readback(root,pinned)
            self.assertEqual(expected.returncode,0,expected.stderr)

            def omitted_activity(**kwargs):
                # Inject an ordinary source omission at the diff validator
                # boundary, leaving this real canonical SQLite fixture intact.
                diff=original(**kwargs)
                return {**diff,"counts":{**diff["counts"],"not_observed":1}}

            with patch.object(src.Path,"cwd",return_value=root), patch.object(
                    src,"diff_open_data_review_boards",side_effect=omitted_activity):
                with self.assertRaisesRegex(ValueError,
                        r"^MOBILE_CANDIDATE_UNOBSERVED_ACTIVE_RETAIN_LKG_HOLD$"):
                    src.read_mobile_candidate_catalog(root/self.target,pinned,proof_revision=before)

            actual=self.readback(root,pinned)
            self.assertEqual((actual.returncode,actual.stdout,actual.stderr),
                             (expected.returncode,expected.stdout,expected.stderr))

    def test_actual_import_uses_pinned_board_and_new_process_reads_versioned_sqlite(self):
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"_isolated_review").mkdir(mode=0o700)
            self.source(root,"2026-12-12T10:00:00Z","場地一")
            initial=self.store(root)
            self.assertEqual(initial.returncode,0,initial.stderr)
            old=json.loads(initial.stdout)
            self.assertFalse(old["production_authority"])
            self.assertEqual((old["native_get"],old["source_claims"],old["published_delta"]),(0,0,0))
            pin=old["revision_sha256"]
            old_input=(root/"_isolated_review/taipei-portal.json").read_bytes()
            matched=self.readback(root,pin)
            self.assertEqual(matched.returncode,0,matched.stderr)
            read_report=json.loads(matched.stdout)
            self.assertEqual(read_report["candidate_sha256"],old["candidate_sha256"])
            self.assertEqual(read_report["coverage"],old["coverage"])
            self.assertEqual(read_report["coverage"],
                             {"sources":1,"input_rows":1,"expired_rows":0,"display_cards":1,
                              "possible_duplicate_groups":0,"retained_source_rows":1})
            self.assertEqual(json.loads(self.store(root,pin).stdout)["revision_sha256"],pin)

            manifest=self.source(root,"2026-12-12T10:01:00Z","場地二")
            updated=self.store(root,pin)
            self.assertEqual(updated.returncode,0,updated.stderr)
            new=json.loads(updated.stdout)
            self.assertEqual(new["previous_revision_sha256"],pin)
            fresh=new["revision_sha256"]
            self.assertNotEqual(pin,fresh)
            self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",self.store(root,pin).stderr)
            self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",self.readback(root,pin).stderr)
            path=root/"_isolated_review/taipei-portal.json"
            conflicting=json.loads(path.read_bytes())
            conflicting["review_rows"][0]["title"]="同時刻不一致資料"
            payload=json.dumps(conflicting,ensure_ascii=False).encode()
            path.write_bytes(payload)
            manifest["as_of"]="2026-12-12T10:02:00Z"
            manifest["snapshots"][0]["sha256"]=hashlib.sha256(payload).hexdigest()
            (root/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
            self.assertIn("MOBILE_CANDIDATE_SOURCE_DOWNSHIFT_HOLD",self.store(root,fresh).stderr)
            (root/"_isolated_review/taipei-portal.json").write_bytes(old_input)
            manifest["as_of"]="2026-12-12T10:02:00Z"
            manifest["snapshots"][0]["sha256"]=hashlib.sha256(old_input).hexdigest()
            (root/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
            self.assertIn("MOBILE_CANDIDATE_SOURCE_DOWNSHIFT_HOLD",self.store(root,fresh).stderr)
            manifest["snapshots"][0]["sha256"]="f"*64
            (root/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
            self.assertNotEqual(self.store(root,fresh).returncode,0)
            self.assertEqual(self.readback(root,fresh).returncode,0)
            with closing(sqlite3.connect((root/self.target).as_uri()+"?mode=ro",uri=True)) as db:
                prior=db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(pin,)).fetchone()[0]
                current=db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(fresh,)).fetchone()[0]
                diff=db.execute("SELECT change_record FROM snapshot_diff").fetchone()[0]
                self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(2,))
            self.assertEqual(json.loads(prior)["cards"][0]["location"],"場地一")
            present=json.loads(current)["cards"][0]
            self.assertEqual((present["location"],present["showtimes"],present["price"],present["detail"]),
                             ("場地二","UNKNOWN","UNKNOWN","HOLD"))
            self.assertEqual(json.loads(diff)["counts"]["fields_changed"],1)
            self.assertNotIn("someone@example.invalid",current.decode())
            with closing(sqlite3.connect(root/self.target)) as db,db:
                db.execute("UPDATE snapshot_diff SET change_record=?",(b"{}",))
            self.assertIn("MOBILE_CANDIDATE_DRIFT_HOLD",self.readback(root,fresh).stderr)

    def test_foreign_sqlite_and_aliases_hold_without_opening_as_sqlite(self):
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"_isolated_review").mkdir(mode=0o700)
            self.source(root,"2026-12-12T10:00:00Z","場地一")
            target=root/self.target
            target.parent.mkdir(mode=0o700)
            other=root/"other.db"
            with closing(sqlite3.connect(other)) as db,db:
                db.execute("CREATE TABLE foreign_authority(no_mutation)")
            other.chmod(0o600)
            original=other.read_bytes()
            fake_pin="a"*64
            for alias in ("symlink","hardlink"):
                if alias=="symlink":
                    target.symlink_to(other)
                else:
                    os.link(other,target)
                self.assertNotEqual(self.store(root,fake_pin).returncode,0)
                self.assertNotEqual(self.readback(root,fake_pin).returncode,0)
                target.unlink()
            target.write_bytes(original)
            target.chmod(0o600)
            self.assertIn("MOBILE_CANDIDATE_HEADER_HOLD",self.store(root,fake_pin).stderr)
            self.assertIn("MOBILE_CANDIDATE_HEADER_HOLD",self.readback(root,fake_pin).stderr)
            self.assertEqual(sorted(x.name for x in target.parent.iterdir()),["catalog.db"])
            self.assertEqual(target.read_bytes(),original)
            self.assertEqual(other.read_bytes(),original)
            self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",self.store(root).stderr)

    def test_first_catalog_install_keeps_final_path_empty_on_staging_failure(self):
        import sqlite3
        from unittest.mock import patch
        from scripts import p30_multisource_review_lkg as src
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            (root/"_isolated_review").mkdir(mode=0o700)
            manifest=self.source(root,"2026-12-12T10:00:00Z","場地一")
            target=root/self.target
            with patch.object(Path,"cwd",return_value=root), patch.object(
                    src.sqlite3,"connect",side_effect=sqlite3.OperationalError("synthetic-open-failure")):
                with self.assertRaises(sqlite3.OperationalError):
                    src.write_mobile_candidate_catalog(manifest,target,None)
            self.assertFalse(target.exists())
            self.assertEqual(list(target.parent.iterdir()),[])
            self.assertEqual(self.store(root).returncode,0)


    def test_two_cli_processes_with_one_prior_pin_cannot_both_append(self):
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"_isolated_review").mkdir(mode=0o700)
            self.source(root,"2026-12-12T10:00:00Z","共同前版")
            stored=self.store(root)
            self.assertEqual(stored.returncode,0,stored.stderr)
            prior=json.loads(stored.stdout)["revision_sha256"]
            iso=root/"_isolated_review"
            for suffix,stamp,venue in (("a","2026-12-12T10:01:00Z","甲更新"),
                                       ("b","2026-12-12T10:02:00Z","乙更新")):
                manifest=self.source(root,stamp,venue)
                name="source-"+suffix+".json"
                (iso/name).write_bytes((iso/"taipei-portal.json").read_bytes())
                manifest["snapshots"][0]["file"]=name
                (root/("manifest-"+suffix+".json")).write_text(json.dumps(manifest),encoding="utf-8")
            repo=Path(__file__).resolve().parents[2]
            cmd=[sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                 "--open-data-review-board","--mobile-catalog","--output",self.target,
                 "--previous-sha256",prior,"--input"]
            environment={**os.environ,"PYTHONPATH":str(repo)}
            workers=[subprocess.Popen([*cmd,"manifest-"+suffix+".json"],cwd=root,env=environment,
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for suffix in ("a","b")]
            try:
                replies=[(worker,*worker.communicate(timeout=8)) for worker in workers]
            finally:
                for worker in workers:
                    if worker.poll() is None:
                        worker.kill()
                        worker.communicate()
            self.assertEqual(sorted(w.returncode for w,_,_ in replies),[0,2],replies)
            winner=json.loads(next(out for w,out,_ in replies if w.returncode==0))
            loser=next(err.strip() for w,_,err in replies if w.returncode!=0)
            self.assertIn(loser,("MOBILE_CANDIDATE_PRIOR_PIN_HOLD","MOBILE_CANDIDATE_INPUT_OR_OUTPUT_HOLD"))
            self.assertEqual(winner["previous_revision_sha256"],prior)
            pin=winner["revision_sha256"]
            checked=self.readback(root,pin)
            self.assertEqual(checked.returncode,0,checked.stderr)
            with closing(sqlite3.connect((root/self.target).as_uri()+"?mode=ro",uri=True)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(2,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshot_diff").fetchone(),(1,))
                first=db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(prior,)).fetchone()[0]
                current=db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(pin,)).fetchone()[0]
            self.assertEqual(json.loads(first)["cards"][0]["location"],"共同前版")
            self.assertIn(json.loads(current)["cards"][0]["location"],("甲更新","乙更新"))



class OpenDataActivationReadbackTest(unittest.TestCase):
    second=BASE+80

    def create_attestations(self, root):
        from scripts import p30_multisource_review_lkg as src
        def openssl(*args):
            return subprocess.run(["/usr/bin/openssl",*args],cwd=root,input=None,capture_output=True,
                                  timeout=6,check=True,env={"PATH":"/usr/bin:/bin","LANG":"C",
                                                            "OPENSSL_CONF":"/dev/null"}).stdout
        signer_keys={}
        for name in ("activate","readback","clock"):
            private=root/(name+".key")
            openssl("genpkey","-algorithm","ed25519","-out",str(private))
            signer_keys[name]=openssl("pkey","-in",str(private),"-pubout","-outform","DER")
        def sign(role,body,key):
            msg=src._gov_od_attestation_bytes(role,body)
            file=root/"to-sign"
            file.write_bytes(msg)
            sig=openssl("pkeyutl","-sign","-rawin","-inkey",str(root/(key+".key")),"-in",str(file))
            return base64.b64encode(sig).decode(),hashlib.sha256(msg+sig).hexdigest()
        pins={k:hashlib.sha256(("synthetic:"+k).encode()).hexdigest() for k in src._GOV_OD_PIN_FIELDS}
        pins["activator_key_sha256"]=hashlib.sha256(signer_keys["activate"]).hexdigest()
        pins["verifier_key_sha256"]=hashlib.sha256(signer_keys["readback"]).hexdigest()
        pins["clock_authority_sha256"]=hashlib.sha256(signer_keys["clock"]).hexdigest()
        (root/"clock-public.der").write_bytes(signer_keys["clock"])
        activation={k:pins[k] for k in src._GOV_OD_PIN_FIELDS}
        activation.update(kind=src._GOV_OD_ACTIVATION_KIND,recorded_at_utc=BASE)
        signature,h=sign("ACTIVATE",activation,"activate")
        rb={k:pins[k] for k in ("activation_id","ledger_revision_sha256",
                               "ledger_identity_sha256","clock_authority_sha256")}
        rb.update(kind=src._GOV_OD_READBACK_KIND,activation_attestation_sha256=h,readback_at_utc=self.second)
        rbsig,_=sign("READBACK",rb,"readback")
        payload={"activation":activation,"readback":rb,"activation_signature":signature,
                 "readback_signature":rbsig,"activator_public_der":base64.b64encode(signer_keys["activate"]).decode(),
                 "verifier_public_der":base64.b64encode(signer_keys["readback"]).decode(),
                 "trust_pins":pins,"clock":{"lower":self.second,"upper":self.second+2}}
        return payload,sign

    def run_rehearsal(self,root,packet):
        repo=Path(__file__).resolve().parents[2]
        (root/"signed-rehearsal.json").write_text(json.dumps(packet))
        return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                "--open-data-activation-rehearsal","--input","signed-rehearsal.json",
                "--output","_isolated_review/attestation.json"],
                cwd=root,env={**os.environ,"PYTHONPATH":str(repo)+os.pathsep+os.environ.get("PYTHONPATH","")},
                capture_output=True,text=True,timeout=8)

    def test_signed_readback_contract_derives_only_simulation_window(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            packet,_=self.create_attestations(root)
            r=self.run_rehearsal(root,packet)
            self.assertEqual(r.returncode,0,r.stderr)
            result=json.loads((root/"_isolated_review/attestation.json").read_text())
            self.assertEqual((result["effective_at_utc"],result["expires_at_utc"]),(None,None))
            self.assertFalse(result["pilot_active"])
            self.assertFalse(result["production_authority"])
            self.assertEqual(result["simulated_effective_at_utc"],self.second)
            self.assertEqual(result["simulated_expires_at_utc"],self.second+90*24*3600)
            self.assertEqual((result["native_get"],result["source_claims"],result["published_delta"]),(0,0,0))

    def test_signed_clock_requires_fresh_bound_challenge_and_cannot_start_pilot(self):
        from scripts import p30_multisource_review_lkg as src
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            packet,sign=self.create_attestations(root)
            key=(root/"clock-public.der").read_bytes()
            pin=packet["trust_pins"]
            nonce="3"*64
            message={"kind":src._GOV_OD_CLOCK_KIND,"purpose":"PILOT_READBACK",
                     "nonce_sha256":nonce,"activation_id":pin["activation_id"],
                     "ledger_revision_sha256":pin["ledger_revision_sha256"],
                     "lower_utc":self.second,"upper_utc":self.second+1}
            sig,proof=sign("CLOCK",message,"clock")
            packet["clock"]={"envelope":message,"signature":sig,
                             "clock_public_der":base64.b64encode(key).decode(),
                             "nonce_sha256":nonce,"sent_mono_ns":0,"received_mono_ns":600000000,
                             "current_mono_ns":1800000000}
            bounds,actual=src.verify_government_open_data_clock_envelope(
                **dict(packet["clock"],clock_public_der=key),authority_sha256=pin["clock_authority_sha256"],
                activation_id=pin["activation_id"],ledger_revision_sha256=pin["ledger_revision_sha256"],
                purpose="PILOT_READBACK")
            self.assertEqual(actual,proof)
            self.assertEqual((bounds.lower,bounds.upper),(self.second+1,self.second+3))
            ok=self.run_rehearsal(root,packet)
            self.assertEqual(ok.returncode,0,ok.stderr)
            target=root/"_isolated_review/attestation.json"
            prior=target.read_bytes()
            result=json.loads(prior)
            self.assertEqual(result["clock_mode"],"SIGNED_CHALLENGE_REHEARSAL")
            self.assertEqual(result["clock_attestation_sha256"],proof)
            self.assertIsNone(result["effective_at_utc"])
            self.assertFalse(result["production_authority"])
            for override,error in (
                ({"nonce_sha256":"4"*64},"OD_UTC_CLOCK_CHALLENGE_HOLD"),
                ({"current_mono_ns":6000000000},"OD_UTC_CLOCK_SPAN_HOLD"),
                ({"current_mono_ns":599999999},"OD_UTC_CLOCK_SPAN_HOLD"),
                ({"clock_public_der":packet["verifier_public_der"]},"OD_UTC_CLOCK_AUTHORITY_HOLD"),
                ({"signature":sign("READBACK",message,"clock")[0]},"OD_ATTESTATION_SIGNATURE_HOLD"),
                ({"envelope":dict(message,ledger_revision_sha256="f"*64)},"OD_UTC_CLOCK_CHALLENGE_HOLD"),
            ):
                r=self.run_rehearsal(root,dict(packet,clock=dict(packet["clock"],**override)))
                self.assertNotEqual(r.returncode,0)
                self.assertIn(error,r.stderr)
                self.assertEqual(target.read_bytes(),prior)

    def test_signed_wrong_epoch_swapped_authority_and_expiration_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            packet,sign=self.create_attestations(root)
            ok=self.run_rehearsal(root,packet)
            self.assertEqual(ok.returncode,0,ok.stderr)
            target=root/"_isolated_review/attestation.json"
            prior=target.read_bytes()
            signed_bad_readback=copy.deepcopy(packet)
            signed_bad_readback["readback"]["ledger_revision_sha256"]="f"*64
            signed_bad_readback["readback_signature"],_=sign("READBACK",signed_bad_readback["readback"],"readback")
            swapped=dict(packet,verifier_public_der=packet["activator_public_der"])
            forged=dict(packet,readback_signature=packet["activation_signature"])
            expired=dict(packet,clock={"lower":self.second+TRIAL-1,"upper":self.second+TRIAL})
            notyet=dict(packet,clock={"lower":self.second-1,"upper":self.second})
            for payload,key in ((signed_bad_readback,"OD_INDEPENDENT_READBACK_BINDING_HOLD"),
                                (swapped,"OD_ACTIVATION_TRUST_PINS_HOLD"),(forged,"OD_ATTESTATION_SIGNATURE_HOLD"),
                                (expired,"OD_CLOCK_HOLD"),(notyet,"OD_CLOCK_HOLD")):
                r=self.run_rehearsal(root,payload)
                self.assertNotEqual(r.returncode,0)
                self.assertIn(key,r.stderr)
                self.assertEqual(target.read_bytes(),prior)


class GovOpenDataRegistryTest(unittest.TestCase):
    @staticmethod
    def entry(**changes):
        entry={"catalogue_id":"161234","catalogue_url":"https://data.gov.tw/dataset/161234",
               "publisher_key":"city-test","attribution":"測試機關","license_url":"https://data.gov.tw/license",
               "catalogue_evidence_sha256":"1"*64,"retention_terms_sha256":"2"*64,
               "schema_evidence_sha256":"3"*64,
               "list_url":"https://fixture.gov.tw/api/v1/events?page=0&limit=100","format":"JSON",
               "list_kind":"API_FIRST_PAGE","max_rows":100,"max_bytes":50000,"minimum_interval":15,
               "aliases":["catalogue:city-culture"]}
        entry.update(changes)
        return entry

    @staticmethod
    def packet(*entries):
        raw=json.dumps({"kind":"EVENTRADAR_GOV_OD_LIST_REGISTRY_V1","entries":entries},
                       ensure_ascii=False).encode()
        return raw, hashlib.sha256(raw).hexdigest()

    def verify(self,*entries):
        from scripts.p30_multisource_review_lkg import validate_government_open_data_registry
        return validate_government_open_data_registry(*self.packet(*entries))

    def test_alias_and_changed_endpoint_keep_catalogue_consumption_key(self):
        first, aliases=self.verify(self.entry())
        canonical=aliases["catalogue:city-culture"]
        p=first[canonical]
        self.assertEqual(canonical,"data.gov.tw:161234")
        self.assertEqual(p.stages()[1],("LIST","https://fixture.gov.tw/api/v1/events?page=0&limit=100"))
        self.assertIsNone(p.detail_prefix)
        later,_=self.verify(self.entry(publisher_key="renamed-agency",
                                      list_url="https://new.fixture.gov.tw/events?page=1&limit=50"))
        q=later[canonical]
        self.assertNotEqual(p.manifest_sha256,q.manifest_sha256)
        with tempfile.TemporaryDirectory() as path:
            with GovOpenDataLedger(path,ACT,bootstrap_offline=True) as ledger:
                ledger.claim_pending(plan=p,seq=0,clock=C(0))
                ledger.leave_receipt(dataset=p.dataset,seq=0,clock=C(0),receipt_sha256=RECEIPT,proceed=False)
                with self.assertRaisesRegex(ValueError,"OD_CONSUMED_DATASET"):
                    ledger.claim_pending(plan=q,seq=0,clock=C(DAY))

    def test_blocked_alias_overlap_or_split_budget_rejected(self):
        a=self.entry()
        b=self.entry(catalogue_id="161987",catalogue_url="https://data.gov.tw/dataset/161987",
                     aliases=["catalogue:second"],list_url="https://fixture.gov.tw/api/v1/events?limit=25")
        for history in ("other:7778","other:000123038","museum:tai-nex"):
            with self.assertRaisesRegex(ValueError,"OD_REGISTRY_ALIAS"):
                self.verify(self.entry(aliases=[history]))
        with self.assertRaisesRegex(ValueError,"OD_REGISTRY_SHARED_PAYLOAD"):
            self.verify(a,b)
        b["list_url"]="https://fixture.gov.tw/api/v2/events?limit=25"
        b["aliases"]=a["aliases"]
        with self.assertRaisesRegex(ValueError,"OD_REGISTRY_ALIAS"):
            self.verify(a,b)
        with self.assertRaisesRegex(ValueError,"OD_ORIGIN"):
            self.verify(self.entry(list_url="https://data.ntpc.gov.tw/events?limit=50"))

    def test_refuses_ambiguous_first_page_or_unlicensed_metadata(self):
        for query in ("page=2&limit=80","limit=101","limit=50&LIMIT=40","offset=1&limit=50",
                      "token=123&limit=50","page=0&limit=50&offset=0","limit=50&top=50"):
            with self.subTest(query=query):
                with self.assertRaisesRegex(ValueError,"OD_REGISTRY_(QUERY|FIRST_PAGE)"):
                    self.verify(self.entry(list_url="https://fixture.gov.tw/events?"+query))
        for changes in ({"license_url":"https://fixture.gov.tw/about"},
                        {"attribution":"foo@example.invalid"}, {"retention_terms_sha256":"unknown"}):
            with self.assertRaisesRegex(ValueError,"OD_REGISTRY_LICENSE"):
                self.verify(self.entry(**changes))
        with self.assertRaisesRegex(ValueError,"OD_REGISTRY_START_URL"):
            self.verify(self.entry(list_url="https://fixture.gov.tw/%2e%2e/events?limit=50"))
        self.verify(self.entry(list_url="https://fixture.gov.tw/files/events.json",
                               list_kind="SINGLE_DOWNLOAD",max_rows=None))

    def test_cli_pinned_registry_cannot_activate_or_replace_receipt_on_bad_pin(self):
        with tempfile.TemporaryDirectory() as path:
            root=Path(path)
            raw,pin=self.packet(self.entry())
            (root/"registry.json").write_bytes(raw)
            output=root/"_isolated_review/admission.json"
            command=[sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                     "--open-data-manifest-rehearsal","--input","registry.json","--output",str(output),
                     "--registry-sha256"]
            env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(Path(__file__).resolve().parents[2]),
                                                           os.environ.get("PYTHONPATH","")]))
            ok=subprocess.run(command+[pin],cwd=root,env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(ok.returncode,0,ok.stderr)
            prior=output.read_bytes()
            result=json.loads(prior)
            self.assertEqual(result["decision"],"REGISTRY_REHEARSAL_NOT_ACTIVE")
            self.assertEqual(result["native_get"],0)
            self.assertNotIn("fixture.gov.tw",prior.decode())
            bad=subprocess.run(command+["e"*64],cwd=root,env=env,capture_output=True,text=True,timeout=10)
            self.assertNotEqual(bad.returncode,0)
            self.assertIn("OD_REGISTRY_PIN_HOLD",bad.stderr)
            self.assertEqual(output.read_bytes(),prior)


class Moc6478OfflineCompatibilityContract(unittest.TestCase):
    """Six positive and sixteen negative offline-only contract scenarios."""
    catalogue = "https://data.gov.tw/dataset/6478"
    list_url = ("https://cloud.culture.tw/frontsite/trans/SearchShowAction.do?"
                "method=doFindTypeJ&category=all")
    robots_url = "https://cloud.culture.tw/robots.txt"

    def setUp(self):
        for target in ("socket.socket", "socket.getaddrinfo"):
            guard = patch(target, side_effect=AssertionError("network prohibited"))
            guard.start()
            self.addCleanup(guard.stop)

    def entry(self, **changes):
        entry = dict(catalogue_id="6478", catalogue_url=self.catalogue,
                     publisher_key="moc",
                     attribution="資料來源：文化部，藝文活動-所有類別（政府資料開放授權條款第1版）",
                     license_url="https://data.gov.tw/license",
                     catalogue_evidence_sha256="1"*64,
                     retention_terms_sha256="2"*64, schema_evidence_sha256="3"*64,
                     alias_evidence_sha256="4"*64, source_policy_sha256="5"*64,
                     robots_url=self.robots_url, list_url=self.list_url,
                     format="JSON", list_kind="FIXED_SOURCE_LIST",
                     max_rows=100000, max_bytes=4194304,
                     minimum_interval=60, aliases=[])
        entry.update(changes)
        return entry

    @staticmethod
    def pin(raw):
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def raw(doc):
        return json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8")

    def packet(self, entry=None, **review_changes):
        entry = self.entry() if entry is None else entry
        raw = self.raw(dict(kind="EVENTRADAR_MOC6478_OFFLINE_COMPATIBILITY_V1", entry=entry))
        review = dict(kind="EVENTRADAR_MOC6478_OFFLINE_REVIEW_V1",
                      canonical_source="data.gov.tw:6478", policy_sha256=self.pin(raw))
        for key in ("catalogue_evidence_sha256", "retention_terms_sha256",
                    "schema_evidence_sha256", "alias_evidence_sha256", "source_policy_sha256"):
            review[key] = entry.get(key)
        review.update(review_changes)
        review_raw = self.raw(review)
        return raw, self.pin(raw), review_raw, self.pin(review_raw)

    def verify(self, entry=None, *, packet=None, **opts):
        from scripts.p30_multisource_review_lkg import validate_moc6478_offline_compatibility
        raw, pin, review, review_pin = self.packet(entry) if packet is None else packet
        return validate_moc6478_offline_compatibility(
            raw, pin, review_raw=review, expected_review_sha256=review_pin, **opts)

    def hold(self, result):
        self.assertEqual(result.decision, "REVIEW_ONLY_HARD_HOLD_NO_PUBLICATION")
        self.assertEqual(result.operational_state, "HOLD_PENDING_INDEPENDENT_R02_AND_SECURITY_ADMISSION")
        self.assertEqual(result.evidence_scope, "OFFLINE_FIXTURE_ONLY")
        for field in ("live_get_allowed", "commit_permitted", "registry_install_allowed",
                      "claim_allowed", "initialization_allowed", "daily_active",
                      "source_ready", "verified_authority"):
            self.assertIs(getattr(result, field), False, field)
        self.assertFalse(hasattr(result, "stages"))
        self.assertFalse(hasattr(result, "identity_hash"))

    def robots(self, body=b"User-agent: *\nAllow: /\n", **changes):
        reply = dict(url=self.robots_url, route_verified=True, redirected=False,
                     status=200, headers={"Content-Type": "text/plain"}, body=body)
        reply.update(changes)
        return reply

    def list_input(self):
        raw = self.raw([dict(UID="fixture-1", title="測試藝文活動", startDate="2026/12/31",
                            endDate="2027/01/02", showInfo=[dict(locationName="測試場館")])])
        when = datetime(2026, 12, 31, 1, 0, tzinfo=timezone.utc)
        return dict(list_raw=raw, list_sha256=self.pin(raw), observed_at=when, as_of=when)

    def test_P01_v1_controls_remain_and_new_kind_is_not_v1(self):
        old = GovOpenDataRegistryTest()
        entries = (old.entry(), old.entry(list_url="https://fixture.gov.tw/events.json",
                   list_kind="SINGLE_DOWNLOAD", max_rows=None))
        expected_hashes = ("024cdf891a20af0f788768d6f91358e1a633ea59ee971813c6d7eb58871757bd",
                           "de3124776d8b7817a32ae4c9ffeddbeca89d2618d87d79c236e02ff80bbe9298")
        for entry, expected in zip(entries, expected_hashes):
            first, _ = old.verify(entry)
            second, _ = old.verify(entry)
            key = "data.gov.tw:161234"
            self.assertEqual(first[key].identity_hash(), expected)
            self.assertEqual(second[key].identity_hash(), expected)
        self.hold(self.verify())
        raw, pin, _, _ = self.packet()
        from scripts.p30_multisource_review_lkg import validate_government_open_data_registry
        with self.assertRaisesRegex(ValueError, "OD_REGISTRY_SCHEMA_HOLD"):
            validate_government_open_data_registry(raw, pin)

    def test_P02_exact_source_manifest_review_is_not_admission(self):
        result = self.verify()
        self.assertEqual(result.canonical_source, "data.gov.tw:6478")
        self.assertEqual(result.bounds, (4194304, 100000, 60, 8, 24, 4))
        tighter = self.verify(self.entry(max_bytes=2000, max_rows=2, minimum_interval=90),
                              robots_reply=self.robots())
        self.assertEqual(tighter.bounds, (2000, 2, 90, 8, 24, 4))
        self.assertEqual(tighter.robots_spacing_seconds, 90)
        self.hold(result)
        self.hold(tighter)

    def test_P03_stable_identity_and_hash_readback(self):
        packet = self.packet()
        before = self.verify(packet=packet)
        after = self.verify(packet=packet)
        self.assertEqual(before, after)
        self.assertEqual(before.policy_sha256, packet[1])
        self.assertEqual(before.review_sha256, packet[3])
        self.assertEqual(before.aliases, ("6478", "data.gov.tw:6478", "moc:6478"))
        self.hold(before)

    def test_P04_robots_stricter_spacing_remains_opinion(self):
        result = self.verify(robots_reply=self.robots(b"User-agent: *\nAllow: /\nCrawl-delay: 90\n"))
        self.assertEqual(result.robots_state, "OFFLINE_FIXTURE_ROBOTS_ONLY_PASS")
        self.assertEqual(result.robots_spacing_seconds, 90)
        self.hold(result)

    def test_P05_list_hash_and_existing_file_only_mapper(self):
        raw = self.list_input()
        result = self.verify(robots_reply=self.robots(), **raw)
        self.assertEqual(result.list_sha256, raw["list_sha256"])
        self.assertEqual(result.list_candidate_count, 1)
        self.assertEqual(result.list_evidence_mode, "LIST_ONLY")
        self.hold(result)

    def test_P06_immutable_reference_is_not_a_receipt(self):
        from dataclasses import FrozenInstanceError
        result = self.verify(robots_reply=self.robots(), **self.list_input())
        with self.assertRaises(FrozenInstanceError):
            result.policy_sha256 = "a"*64
        self.assertEqual(self.verify().list_evidence_mode, "NOT_RUN")
        self.hold(result)
        self.assertFalse(hasattr(result, "receipt_hash"))

    def test_N01_wrong_pin_review_self_assertion_and_binding(self):
        raw, pin, review, review_pin = self.packet()
        for changed in ((raw, "6"*64, review, review_pin),
                        (raw, pin, review, None),
                        (raw, pin, review, "6"*64),
                        self.packet(verified=True), self.packet(policy_sha256="a"*64)):
            with self.subTest(changed=changed[1::2]):
                with self.assertRaises(ValueError):
                    self.verify(packet=changed)
        with self.assertRaises(ValueError):
            self.verify(self.entry(verified=True))

    def test_N02_other_source_or_alias(self):
        for entry in (self.entry(catalogue_id="9999"),
                      self.entry(publisher_key="another"),
                      self.entry(aliases=["moc:9999"])):
            with self.assertRaises(ValueError):
                self.verify(entry)

    def test_N03_non_exact_origin_and_path(self):
        for url in (self.list_url.replace("https:", "http:"),
                    self.list_url.replace("cloud.culture.tw", "cloud.culture.tw.example.invalid"),
                    self.list_url.replace("cloud.culture.tw", "CLOUD.culture.tw"),
                    self.list_url.replace("cloud.culture.tw", "cloud.culture.tw:443"),
                    self.list_url.replace("cloud.culture.tw", "user@cloud.culture.tw"),
                    self.list_url.replace("/frontsite/", "/%66rontsite/"), self.list_url+"#x"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.verify(self.entry(list_url=url))

    def test_N04_fixed_query_never_normalized(self):
        stem = self.list_url.split("?")[0]
        for q in ("category=all&method=doFindTypeJ", "method=doFindTypeJ",
                  "method=doFindTypeJ&category=all&limit=10", "method=doFindTypeJ&category=%61ll",
                  "method=doFindTypeJ&category=all&category=all"):
            with self.assertRaises(ValueError):
                self.verify(self.entry(list_url=stem+"?"+q))

    def test_N05_no_detail_or_other_role(self):
        for change in (dict(detail_url=self.list_url), dict(role="DETAIL"),
                       dict(list_url=self.list_url.replace("category=all", "category=2")),
                       dict(catalogue_id="10045"), dict(robots_url=self.list_url)):
            with self.assertRaises(ValueError):
                self.verify(self.entry(**change))

    def test_N06_blocked_old_guards_and_alias_still_hold(self):
        old = GovOpenDataRegistryTest()
        for alias in ("7778", "other:000123038", "museum:tai-nex"):
            with self.assertRaises(ValueError):
                self.verify(self.entry(aliases=[alias]))
            with self.assertRaisesRegex(ValueError, "OD_REGISTRY_ALIAS"):
                old.verify(old.entry(aliases=[alias]))
        with self.assertRaisesRegex(ValueError, "OD_ORIGIN"):
            old.verify(old.entry(list_url="https://data.ntpc.gov.tw/events?limit=10"))
        self.hold(self.verify())

    def test_N07_no_duplicate_entries_or_source_split(self):
        raw, _, review, review_pin = self.packet()
        for doc in (dict(kind="EVENTRADAR_MOC6478_OFFLINE_COMPATIBILITY_V1",
                         entries=[self.entry(), self.entry(catalogue_id="6479")]),
                    dict(kind="EVENTRADAR_MOC6478_OFFLINE_COMPATIBILITY_V1",
                         entry=self.entry(), entries=[self.entry()])):
            combined = self.raw(doc)
            with self.assertRaises(ValueError):
                self.verify(packet=(combined, self.pin(combined), review, review_pin))
        self.hold(self.verify())

    def test_N08_missing_schema_or_unlicensed_evidence(self):
        for entry in (self.entry(license_url="https://example.invalid/license"),
                      self.entry(attribution=""), self.entry(schema_evidence_sha256="unknown"),
                      self.entry(retention_terms_sha256=None)):
            with self.assertRaises(ValueError):
                self.verify(entry)
        missing = self.entry()
        del missing["alias_evidence_sha256"]
        with self.assertRaises(ValueError):
            self.verify(missing)

    def test_N09_byte_row_and_json_bounds(self):
        for entry in (self.entry(max_bytes=4194305), self.entry(max_rows=100001),
                      self.entry(max_bytes=True), self.entry(max_bytes=0),
                      self.entry(format="CSV")):
            with self.assertRaises(ValueError):
                self.verify(entry)
        raw = self.list_input()
        for data in (b"not-json", b"x"*4194305, self.raw([{}]*3)):
            changed = dict(raw, list_raw=data, list_sha256=self.pin(data))
            with self.assertRaises(ValueError):
                self.verify(self.entry(max_rows=2), robots_reply=self.robots(), **changed)
        with self.assertRaises(ValueError):
            self.verify(robots_reply=self.robots(), **dict(raw, list_sha256="f"*64))

    def test_N10_robots_unknown_denial_and_redirect_hold(self):
        limited = self.verify(robots_reply=self.robots(status=429, headers={"Retry-After": "300"}))
        self.assertEqual(limited.robots_retry_after, "300")
        self.assertEqual(limited.robots_reason, "GOV_OD_ROBOTS_RATE_LIMITED")
        self.hold(limited)
        for reply in (self.robots(status=404), self.robots(status=401),
                      self.robots(status=403), self.robots(status=429),
                      self.robots(status=503), self.robots(status=302),
                      self.robots(redirected=True), self.robots(transport_error="timeout"),
                      self.robots(b"User-agent: *\nDisallow: /\n"),
                      self.robots(b"<html>captcha</html>", headers={"Content-Type":"text/html"})):
            with self.subTest(reply=reply):
                result = self.verify(robots_reply=reply)
                self.assertIn(result.robots_state, ("OFFLINE_FIXTURE_HOLD", "OFFLINE_FIXTURE_STOP"))
                self.hold(result)
                with self.assertRaises(ValueError):
                    self.verify(robots_reply=reply, **self.list_input())

    def test_N11_plan_constructor_and_v1_cannot_admit(self):
        from scripts.p30_multisource_review_lkg import FirstCapturePlan
        p = FirstCapturePlan("data.gov.tw:6478", "a"*64, self.list_url, minimum_interval=60)
        with self.assertRaisesRegex(ValueError, "OD_ORIGIN_HOLD"):
            p.stages()
        old = GovOpenDataRegistryTest()
        with self.assertRaisesRegex(ValueError, "OD_ORIGIN_HOLD"):
            old.verify(old.entry(list_url=self.list_url))
        self.hold(self.verify())

    def test_N12_no_runtime_or_history_override_inputs(self):
        for change in (dict(pending=False), dict(consumed=False), dict(clock=True),
                       dict(quota=0), dict(minimum_interval=59), dict(retry_after=0)):
            with self.assertRaises(ValueError):
                self.verify(self.entry(**change))
        self.hold(self.verify())
        with self.assertRaises(TypeError):
            self.verify(operational_ledger_clear=True)

    def test_N13_absent_first_capture_cannot_activate_daily(self):
        self.hold(self.verify())
        with self.assertRaises(ValueError):
            self.verify(**self.list_input())
        self.hold(self.verify(robots_reply=self.robots(), **self.list_input()))

    def test_N14_repeat_fixture_is_not_daily_authority(self):
        before = self.verify(robots_reply=self.robots(), **self.list_input())
        after = self.verify(robots_reply=self.robots(), **self.list_input())
        self.assertEqual(before, after)
        self.hold(before)
        with self.assertRaises(ValueError):
            self.verify(self.entry(daily_active=True))

    def test_N15_history_or_alias_closure_not_rewritten(self):
        for change in (dict(history=[]), dict(aliases=["new-grant"]),
                       dict(alias_evidence_sha256=""), dict(previous_receipt=None)):
            with self.assertRaises(ValueError):
                self.verify(self.entry(**change))
        self.hold(self.verify())

    def test_N16_no_safety_override_or_install(self):
        for change in (dict(allow_live=True), dict(safety_hold=False),
                       dict(registry_install_allowed=True), dict(platform_allowed=True)):
            with self.assertRaises(ValueError):
                self.verify(self.entry(**change))
        self.hold(self.verify(robots_reply=self.robots(), **self.list_input()))


class GovOpenDataLocalCASTest(unittest.TestCase):
    def test_real_two_process_siblings_only_one_ref_winner_and_stale_retry_rejected(self):
        with tempfile.TemporaryDirectory() as path:
            root=Path(path)
            sandbox=root/"_od_cas_rehearsal"
            sandbox.mkdir(mode=0o700)
            repo=sandbox/"pilot-proof.git"
            subprocess.run(["/usr/bin/git","init","--bare","--object-format=sha1",str(repo)],
                           capture_output=True,check=True,timeout=10)
            repo.chmod(0o700)
            env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(Path(__file__).resolve().parents[2]),
                                                           os.environ.get("PYTHONPATH","")]))
            def cmd(label, expected, stamp):
                i=root/(label+".json")
                i.write_text(json.dumps({"kind":"EVENTRADAR_GOV_OD_LOCAL_CAS_REHEARSAL_V1",
                    "ledger":repo.name,"expected":expected,"receipt_sha256":stamp*64,
                    "intent_nonce_sha256":hashlib.sha256(label.encode()).hexdigest()}))
                out=root/"_isolated_review"/(label+".json")
                return [sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                        "--open-data-cas-rehearsal","--input",str(i),"--output",str(out)]
            genesis=subprocess.run(cmd("genesis","0"*40,"a"),env=env,cwd=root,
                                   capture_output=True,text=True,timeout=12)
            self.assertEqual(genesis.returncode,0,genesis.stderr)
            parent=json.loads(genesis.stdout)["readback"]
            commands=[cmd("worker-a",parent,"b"),cmd("worker-b",parent,"c")]
            children=[subprocess.Popen(a,env=env,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                       text=True) for a in commands]
            results=[]
            for child in children:
                out,err=child.communicate(timeout=15)
                self.assertEqual(child.returncode,0,err)
                results.append(json.loads(out))
            wins=[r for r in results if r["decision"]=="LOCAL_CAS_COMMIT_READBACK_ONLY"]
            losses=[r for r in results if r["decision"]=="LOCAL_CAS_NO_OWNERSHIP_HOLD"]
            self.assertEqual((len(wins),len(losses)),(1,1))
            self.assertNotEqual(wins[0]["candidate"],losses[0]["candidate"])
            self.assertIn(losses[0]["readback"], {parent,wins[0]["candidate"]})
            self.assertTrue(all(not r["pilot_active"] and r["native_get"]==r["source_claims"]==0 for r in results))
            fresh=subprocess.run(["/usr/bin/git","--git-dir="+str(repo),"rev-list","--parents",
                                  "--max-count=1","refs/eventradar/rehearsal/government-open-data"],
                                  capture_output=True,check=True,text=True,timeout=10)
            self.assertEqual(fresh.stdout.split(),[wins[0]["candidate"],parent])
            stale=subprocess.run(cmd("stale",parent,"d"),env=env,cwd=root,
                                capture_output=True,text=True,timeout=12)
            self.assertEqual(stale.returncode,0,stale.stderr)
            self.assertEqual(json.loads(stale.stdout)["decision"],"LOCAL_CAS_NO_OWNERSHIP_HOLD")
            self.assertEqual(json.loads(stale.stdout)["readback"],wins[0]["candidate"])
            repo.chmod(0o755)
            unsafe=subprocess.run(cmd("unsafe",parent,"e"),env=env,cwd=root,
                                 capture_output=True,text=True,timeout=12)
            self.assertNotEqual(unsafe.returncode,0)
            self.assertIn("OD_CAS_PRIVATE_REPO_HOLD",unsafe.stderr)


if __name__ == "__main__":
    unittest.main()

def _private_mobile_lab_for_operator(top):
    import os
    from contextlib import closing
    from scripts import p30_multisource_review_lkg as c
    import sqlite3

    root=top/".eventradar-v3-lab"; root.mkdir(mode=0o700)
    ledger=root/"ledger"; ledger.mkdir(mode=0o700)
    backup=root/"backup"; backup.mkdir(mode=0o700)
    def private(p,b):
        with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb") as f:
            f.write(b)
    private(root/".lab.lock",b"")
    private(root/"scope.json",b'{"scope":"V3_G01_SYNTHETIC_LAB","authority":"HOLD","pilot":"NOT_ACTIVE","source_gets":0}')
    act=c.PilotActivation(1800000000,1800000000+90*86400,"a"*64,"b"*64,"c"*64)
    plan=c.FirstCapturePlan("lab:1","e"*64,"https://fixture.example.gov.tw/list")
    version=c.TrustedClockBounds(1800000000,1800000000)
    umask=os.umask(0o077)
    try:
        with c.GovOpenDataLedger(ledger,act,bootstrap_offline=True) as journal:
            lid=journal.ledger_id
            private(root/"ledger_id",(lid+"\n").encode())
            journal.claim_pending(plan=plan,seq=0,clock=version)
            with closing(sqlite3.connect(backup/"ledger.db")) as snap:
                journal._db.backup(snap)
        with closing(sqlite3.connect(backup/"catalog.db")) as catalog:
            catalog.execute("CREATE TABLE fixture (value)")
            catalog.commit()
        manifest=json.dumps({"scope":"V3_G01_SYNTHETIC_LAB",
            **{f"{part}_sha256":hashlib.sha256((backup/f"{part}.db").read_bytes()).hexdigest()
               for part in ("catalog","ledger")}},sort_keys=True).encode()
        private(backup/"manifest.json",manifest)
        pin=hashlib.sha256(manifest).hexdigest()
    finally:
        os.umask(umask)
    return root, act, lid, pin


class MobileV3PinnedRecovery(unittest.TestCase):
    def test_real_durable_pending_matches_independent_snapshot_without_bypassing_host_guard(self):
        import shutil
        import sqlite3
        from contextlib import closing
        from scripts import p30_multisource_review_lkg as c

        with tempfile.TemporaryDirectory() as work:
            top=Path(work).resolve()
            root,act,lid,pin=_private_mobile_lab_for_operator(top)
            receipt=c.reconcile_mobile_lab_backup(root,pin,"f"*64)
            self.assertTrue(receipt["directory_pin_matches"])
            self.assertEqual(receipt["pending_rows"],1)
            self.assertEqual(receipt["decision"],"EVIDENCE_RECONCILED_ONLY")
            self.assertFalse(receipt["capture_authority"] or receipt["device_identity_proven"] or receipt["pilot_active"])
            self.assertEqual(receipt["native_get"],0)
            dest=top/"copy"; dest.mkdir()
            copied=dest/root.name; shutil.copytree(root,copied)
            original= {p.relative_to(copied):p.read_bytes() for p in copied.rglob("*") if p.is_file()}
            self.assertFalse(c.reconcile_mobile_lab_backup(copied,pin,"f"*64)["directory_pin_matches"])
            self.assertEqual(original,{p.relative_to(copied):p.read_bytes() for p in copied.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError,"OD_LEDGER_IDENTITY_OR_INTEGRITY_HOLD"):
                c.GovOpenDataLedger(copied/"ledger",act,expected_id=lid)
            with self.assertRaisesRegex(ValueError,"PRIOR_EXTERNAL_PIN_MISMATCH"):
                c.reconcile_mobile_lab_backup(root,"0"*64,"f"*64)
            with closing(sqlite3.connect(copied/"ledger"/"od-ledger.db")) as db:
                db.execute("UPDATE intents SET session=?",("1"*64,)); db.commit()
            with self.assertRaisesRegex(ValueError,"LIVE_DIFFERS_FROM_PINNED_BACKUP"):
                c.reconcile_mobile_lab_backup(copied,pin,"f"*64)
            with closing(sqlite3.connect(copied/"ledger"/"od-ledger.db")) as db:
                db.execute("DELETE FROM intents"); db.commit()
            with self.assertRaisesRegex(ValueError,"EXACT_ONE_PENDING"):
                c.reconcile_mobile_lab_backup(copied,pin,"f"*64)


class MobileV3RetiredHistory(unittest.TestCase):
    def packet(self, *, unknown_upper=ACT.effective_at-7*DAY, extra=()):
        stamp = ACT.effective_at-100
        entries = [
            dict(dataset="7778", aliases=["oldtourism-list"], host="media.taiwan.net.tw",
                 count=1, upper=stamp, receipt="a"*64),
            dict(dataset="123038", aliases=["oldntpc-list"], host="data.ntpc.gov.tw",
                 count=1, upper=stamp, receipt="b"*64),
            dict(dataset="tainex", aliases=[], host=None, count=None, upper=unknown_upper, receipt=None),
            *extra,
        ]
        raw = json.dumps({"kind":"EVENTRADAR_OD_HISTORY_V1","entries":entries}).encode()
        return raw, hashlib.sha256(raw).hexdigest()

    def multi_packet(self, *, extra=(), unknown_upper=ACT.effective_at-7*DAY):
        raw, _ = self.packet(unknown_upper=unknown_upper)
        v1 = json.loads(raw)
        entries = [dict(dataset=r.pop("dataset"), aliases=r.pop("aliases"), debits=[r])
                   for r in v1["entries"]]
        raw = json.dumps({"kind":"EVENTRADAR_OD_HISTORY_V2","entries":[*entries,*extra]}).encode()
        return raw, hashlib.sha256(raw).hexdigest()

    def test_multi_host_archive_keeps_both_debits_and_their_own_sliding_edges(self):
        older, fresher = ACT.effective_at-400, ACT.effective_at-100
        debit = lambda host, upper: dict(host=host, count=2, upper=upper, receipt="c"*64)
        entry = dict(dataset="prior-multi", aliases=["old-multi"],
                     debits=[debit("first.gov.tw", older), debit("second.gov.tw", fresher)])
        # They deliberately share one evidence digest; both debits must count.
        extra = [dict(dataset="prior-other", aliases=[], debits=[debit("second.gov.tw", fresher)])]
        raw, pin = self.multi_packet(extra=[entry, *extra])
        with tempfile.TemporaryDirectory() as root:
            with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                   expected_history_pin=pin) as ledger:
                ledger_id = ledger.ledger_id
                self.assertEqual(ledger._historical_quota(P(1), "second.gov.tw", ACT.effective_at),
                                 (8, 8, 4))
                with self.assertRaisesRegex(ValueError, "OD_ROLLING_QUOTA"):
                    ledger.claim_pending(plan=P(1), seq=0, clock=C(0))
                self.assertEqual(ledger.readback(), [])
            with self.assertRaisesRegex(ValueError, "OD_HISTORY_PIN"):
                GovOpenDataLedger(root, ACT, expected_id=ledger_id, expected_history_pin="f"*64)
            with GovOpenDataLedger(root, ACT, expected_id=ledger_id, expected_history_pin=pin) as ledger:
                t = ACT.effective_at + DAY - 400
                self.assertEqual(ledger._historical_quota(P(1), "first.gov.tw", t), (6, 8, 0))
                self.assertEqual(ledger._historical_quota(P(1), "second.gov.tw", t), (6, 8, 4))
                self.assertEqual(ledger._historical_quota(P(1), "second.gov.tw", t+6*DAY), (0, 6, 0))
                with self.assertRaisesRegex(ValueError, "OD_ROLLING_QUOTA"):
                    ledger.claim_pending(plan=P(1, host="second.gov.tw"), seq=0, clock=C(DAY-400))
                with self.assertRaisesRegex(ValueError, "OD_HISTORY_NEVER_RERUN"):
                    ledger.claim_pending(plan=FirstCapturePlan("gov:999","d"*64,"https://other.gov.tw/list",
                                         alias_keys=("old-multi",)), seq=0, clock=C(8*DAY))
                self.assertEqual(ledger.readback(), [])
                receipt = ledger.claim_pending(plan=P(1, host="first.gov.tw"), seq=0, clock=C(DAY-400))
                self.assertIs(receipt["production_authority"], False)
                self.assertEqual(ledger.readback()[0]["state"], "PENDING")

    def test_multi_host_archive_rejects_partial_unknown_and_holds_opaque_recency(self):
        stamp = ACT.effective_at-100
        a = dict(host="first.gov.tw", count=2, upper=stamp, receipt="c"*64)
        b = dict(host="second.gov.tw", count=2, upper=stamp, receipt="d"*64)
        opaque = dict(host=None, count=None, upper=stamp, receipt=None)
        bad = (
            (a,a), (a,dict(b,count=3)), (a,opaque), (),
            (a,dict(b,host="third.gov.tw"),b), (dict(a,count=True),),
        )
        for debits in bad:
            with self.subTest(debits=debits), tempfile.TemporaryDirectory() as root:
                raw, pin = self.multi_packet(extra=[dict(dataset="prior-multi", aliases=[], debits=debits)])
                with self.assertRaisesRegex(ValueError, "OD_HISTORY_FORMAT"):
                    GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                      expected_history_pin=pin)
                self.assertFalse((Path(root)/"od-ledger.db").exists())
        for unknown_upper, reason in ((None, "TIME_UNVERIFIED"),
                                      (ACT.effective_at-7*DAY+1, "UNKNOWN_QUOTA")):
            with self.subTest(unknown_upper=unknown_upper), tempfile.TemporaryDirectory() as root:
                raw, pin = self.multi_packet(unknown_upper=unknown_upper,
                    extra=[dict(dataset="prior-multi", aliases=[], debits=[a,b])])
                with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                       expected_history_pin=pin) as ledger:
                    with self.assertRaisesRegex(ValueError, "OD_HISTORY_"+reason):
                        ledger.claim_pending(plan=P(1), seq=0, clock=C(0))
                    self.assertEqual(ledger.readback(), [])
                    if unknown_upper is not None:
                        self.assertIs(ledger.claim_pending(plan=P(1),seq=0,clock=C(1))[
                                      "production_authority"], False)

    def test_independent_pin_required_on_reopen_and_alias_never_ages_out(self):
        raw, anchor = self.packet()
        with tempfile.TemporaryDirectory() as root:
            with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                   expected_history_pin=anchor) as ledger:
                ledger_id = ledger.ledger_id
            with self.assertRaisesRegex(ValueError, "OD_LEDGER_SCHEMA"):
                GovOpenDataLedger(root, ACT, expected_id=ledger_id)
            with self.assertRaisesRegex(ValueError, "OD_HISTORY_PIN"):
                GovOpenDataLedger(root, ACT, expected_id=ledger_id, expected_history_pin="f"*64)
            with GovOpenDataLedger(root, ACT, expected_id=ledger_id, expected_history_pin=anchor) as ledger:
                alias = FirstCapturePlan("gov:999", "d"*64, "https://elsewhere.gov.tw/api",
                                         alias_keys=("oldntpc-list",))
                with self.assertRaisesRegex(ValueError, "OD_HISTORY_NEVER_RERUN"):
                    ledger.claim_pending(plan=alias, seq=0, clock=C(8*DAY))
                self.assertEqual(ledger.readback(), [])

    def test_unknown_charge_is_not_zero_and_rolls_only_at_verified_seven_day_edge(self):
        for upper, reason in ((None, "TIME_UNVERIFIED"), (ACT.effective_at-7*DAY+1, "UNKNOWN_QUOTA")):
            with self.subTest(upper=upper), tempfile.TemporaryDirectory() as root:
                raw, anchor = self.packet(unknown_upper=upper)
                with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                       expected_history_pin=anchor) as ledger:
                    with self.assertRaisesRegex(ValueError, "OD_HISTORY_"+reason):
                        ledger.claim_pending(plan=P(1), seq=0, clock=C(0))
                    self.assertEqual(ledger.readback(), [])
                    if upper is not None:
                        claim = ledger.claim_pending(plan=P(1), seq=0, clock=C(1))
                        self.assertFalse(claim["production_authority"])

    def test_old_and_new_host_debits_share_same_rolling_quota_transaction(self):
        row = dict(dataset="closed-other", aliases=[], host="same.gov.tw", count=4,
                   upper=ACT.effective_at-100, receipt="c"*64)
        raw, anchor = self.packet(extra=[row])
        with tempfile.TemporaryDirectory() as root:
            with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                   expected_history_pin=anchor) as ledger:
                with self.assertRaisesRegex(ValueError, "OD_ROLLING_QUOTA"):
                    ledger.claim_pending(plan=P(1, host="same.gov.tw"), seq=0, clock=C(DAY-101))
                self.assertEqual(ledger.readback(), [])
                ledger.claim_pending(plan=P(1, host="same.gov.tw"), seq=0, clock=C(DAY-100))
                self.assertEqual(ledger.readback()[0]["state"], "PENDING")
                ledger_id = ledger.ledger_id
            with GovOpenDataLedger(root, ACT, expected_id=ledger_id, expected_history_pin=anchor) as ledger:
                with self.assertRaisesRegex(ValueError, "OD_UNCERTAIN_NO_REPLAY"):
                    ledger.claim_pending(plan=P(2), seq=0, clock=C(DAY))

    def test_missing_or_mutated_history_does_not_create_or_allow_a_clean_journal(self):
        raw, anchor = self.packet()
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "OD_HISTORY_PIN"):
                GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw+b" ",
                                  expected_history_pin=anchor)
            self.assertFalse((Path(root)/"od-ledger.db").exists())
            with GovOpenDataLedger(root, ACT, bootstrap_offline=True, history_payload=raw,
                                   expected_history_pin=anchor) as ledger:
                ledger._db.execute("DELETE FROM retired_history")
                with self.assertRaisesRegex(ValueError, "OD_HISTORY_READBACK"):
                    ledger.claim_pending(plan=P(1), seq=0, clock=C(0))
                self.assertEqual(ledger.readback(), [])


class MobileV3EntryReadback(unittest.TestCase):
    def test_operator_parser_failures_produce_only_redacted_hold(self):
        from scripts import p30_multisource_review_lkg as src
        args = (Path("/not-a-real-private-path"), "a"*64, "b"*64)
        with patch.object(src, "reconcile_mobile_lab_backup", side_effect=RecursionError("PRIVATE")):
            denied = src.review_mobile_operator_readiness(*args)
        self.assertEqual(denied["next_requirement"], "VERIFY_EXISTING_LAB_AND_PINNED_BACKUP")
        self.assertTrue(denied["evidence_rejected"])
        self.assertNotIn("PRIVATE", json.dumps(denied))
        with (patch.object(src, "reconcile_mobile_lab_backup",
                           return_value={"directory_pin_matches": True}),
              patch.object(src, "_review_mobile_readiness_signed_packet",
                           side_effect=RuntimeError("PRIVATE"))):
            denied = src.review_mobile_operator_readiness(*args, packet_path=Path("unread"))
        self.assertEqual(denied["next_requirement"], "RECHECK_PINNED_V3_CLOCK_DEVICE_WITNESS_AND_LEDGER")
        self.assertTrue(denied["evidence_rejected"])
        self.assertFalse(denied["signed_clock_device_witness_and_v3_readback_checked"])
        self.assertNotIn("PRIVATE", json.dumps(denied))

    def test_local_elapsed_clock_window_rejects_suspend_and_mixed_attempts(self):
        from scripts import p30_multisource_review_lkg as src
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            packet, sign = OpenDataActivationReadbackTest().create_attestations(root)
            pin = packet["trust_pins"]["clock_authority_sha256"]
            clock_key = (root/"clock-public.der").read_bytes()
            def openssl(*args):
                return subprocess.run(["/usr/bin/openssl", *args], cwd=root, capture_output=True,
                                      timeout=6, check=True).stdout
            openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-out", "mobile.key")
            public = openssl("pkey", "-in", "mobile.key", "-pubout", "-outform", "DER")
            raw, history = MobileV3RetiredHistory().packet()
            private = root/"writer"
            private.mkdir(mode=0o700)

            def proofs(challenge):
                envelope = {**challenge, "kind":src._GOV_OD_CLOCK_KIND, "purpose":"PENDING_SOURCE_STAGE",
                            "lower_utc":BASE+80, "upper_utc":BASE+81}
                sig, digest = sign("CLOCK", envelope, "clock")
                stmt = src.mobile_pending_device_statement_rehearsal(challenge, digest)
                (root/"elapsed-statement").write_bytes(src._gov_od_attestation_bytes("MOBILE_DEVICE", stmt))
                device = {"public_der":public, "signature":base64.b64encode(openssl(
                    "dgst", "-sha256", "-sign", "mobile.key", "elapsed-statement")).decode()}
                return dict(clock_evidence={"envelope":envelope, "signature":sig, "clock_public_der":clock_key},
                            clock_authority_sha256=pin, device_evidence=device)

            with GovOpenDataLedger(private,ACT,bootstrap_offline=True,history_payload=raw,
                                   expected_history_pin=history) as ledger:
                args = dict(ledger=ledger, plan=P(50), seq=0, verifier_nonce="8"*64,
                            device_key_sha256=hashlib.sha256(public).hexdigest())
                legacy = src.mobile_pending_clock_challenge_rehearsal(**args)
                with patch.object(src.time, "CLOCK_BOOTTIME", 7, create=True):
                    for phases, reason in (
                        ([3_000_000_000, 63_300_000_000], "OD_UTC_CLOCK_SPAN_HOLD"),
                        ([3_000_000_000, 3_150_000_000, 63_300_000_000], "OD_UTC_CLOCK_SPAN_HOLD"),
                        ([3_000_000_000, 3_150_000_000, 3_100_000_000], "OD_UTC_MONOTONIC_HOLD"),
                    ):
                        with (self.subTest(phases=phases),
                              patch.object(src.time, "clock_gettime_ns", side_effect=phases) as boot,
                              patch.object(src.time, "monotonic_ns", return_value=300_000_000) as legacy_now):
                            attempt, challenge = src.start_mobile_elapsed_clock_rehearsal(**args)
                            self.assertNotEqual(challenge["nonce_sha256"], legacy["nonce_sha256"])
                            payload = proofs(challenge)
                            with self.assertRaisesRegex(ValueError, reason):
                                src.prepare_mobile_pending_rehearsal(**args, **payload, elapsed_attempt=attempt)
                            with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_ATTEMPT_SPENT_HOLD"):
                                src.prepare_mobile_pending_rehearsal(**args, **payload, elapsed_attempt=attempt)
                            self.assertEqual(boot.call_args_list, [unittest.mock.call(7)]*len(phases))
                            legacy_now.assert_not_called()
                            self.assertEqual(ledger.readback(), [])
                    with (patch.object(src.time, "clock_gettime_ns", side_effect=OSError("no clock")),
                          patch.object(src.time, "monotonic_ns") as fallback):
                        with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_CLOCK_UNAVAILABLE_HOLD"):
                            src.start_mobile_elapsed_clock_rehearsal(**args)
                        fallback.assert_not_called()
                    with patch.object(src.time, "clock_gettime_ns",
                                      side_effect=[3_000_000_000, 3_010_000_000,
                                                   3_020_000_000, 3_030_000_000,
                                                   3_040_000_000, 3_050_000_000,
                                                   3_060_000_000, 3_070_000_000, 3_080_000_000]):
                        first, challenge = src.start_mobile_elapsed_clock_rehearsal(**args)
                        payload = proofs(challenge)
                        with self.assertRaisesRegex(ValueError, "OD_MOBILE_CLOCK_EVIDENCE_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**args, elapsed_attempt=first,
                                **{**payload,"clock_evidence":{**payload["clock_evidence"],"sent_mono_ns":0}})
                        with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_ATTEMPT_SPENT_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**args, **payload, elapsed_attempt=first)

                        second, newer = src.start_mobile_elapsed_clock_rehearsal(**args)
                        self.assertNotEqual(newer["nonce_sha256"], challenge["nonce_sha256"])
                        with self.assertRaisesRegex(ValueError, "OD_UTC_CLOCK_CHALLENGE_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**args, **payload, elapsed_attempt=second)
                        foreign, other = src.start_mobile_elapsed_clock_rehearsal(**args)
                        with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_BINDING_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**{**args,"plan":P(51)}, **proofs(other),
                                                                  elapsed_attempt=foreign)
                        valid, final = src.start_mobile_elapsed_clock_rehearsal(**args)
                        good = proofs(final)
                        foreign_pid = src.os.getpid()+1
                        with patch.object(src.os, "getpid", return_value=foreign_pid):
                            with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_PROCESS_HOLD"):
                                src.prepare_mobile_pending_rehearsal(**args, **good, elapsed_attempt=valid)
                        self.assertEqual(ledger.readback(), [])
                        # The legacy fixture preparation cannot reinterpret this domain.
                        with self.assertRaisesRegex(ValueError, "OD_UTC_CLOCK_CHALLENGE_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**args, **{**good, "clock_evidence":{
                                **good["clock_evidence"],"sent_mono_ns":0,"received_mono_ns":0,
                                "current_mono_ns":0}})
                        record = src.prepare_mobile_pending_rehearsal(**args, **good, elapsed_attempt=valid)
                        self.assertNotIn("url", record)
                        self.assertEqual(ledger.readback()[0]["state"], "PENDING")
                        with self.assertRaisesRegex(ValueError, "OD_MOBILE_ELAPSED_ATTEMPT_SPENT_HOLD"):
                            src.prepare_mobile_pending_rehearsal(**args, **good, elapsed_attempt=valid)
                    self.assertEqual(len(ledger.readback()), 1)

    def test_signed_clock_and_independent_witness_bind_the_same_committed_pending(self):
        from scripts import p30_multisource_review_lkg as src
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            packet,sign=OpenDataActivationReadbackTest().create_attestations(root)
            pin=packet["trust_pins"]
            clock_key=(root/"clock-public.der").read_bytes()
            def openssl(*args):
                return subprocess.run(["/usr/bin/openssl",*args],cwd=root,capture_output=True,
                                      timeout=6,check=True).stdout
            for key in ("mobile.key","unpaired.key"):
                openssl("genpkey","-algorithm","EC","-pkeyopt","ec_paramgen_curve:prime256v1","-out",key)
            mobile_key=openssl("pkey","-in","mobile.key","-pubout","-outform","DER")
            key_pin=hashlib.sha256(mobile_key).hexdigest()
            plan=P(50)
            nonce="8"*64
            prev_witness="7"*64
            journal=root/"writer"
            journal.mkdir(mode=0o700)
            old=root/"old"
            old.mkdir(mode=0o700)
            raw,history=MobileV3RetiredHistory().packet()
            with GovOpenDataLedger(journal,ACT,bootstrap_offline=True,history_payload=raw,
                                   expected_history_pin=history) as ledger:
                old_db=old/"od-ledger.db"
                with src.contextlib.closing(src.sqlite3.connect(old_db)) as copy:
                    ledger._db.backup(copy)
                old_db.chmod(0o600)
                args=dict(ledger=ledger,plan=plan,seq=0,verifier_nonce=nonce,device_key_sha256=key_pin)
                challenge=src.mobile_pending_clock_challenge_rehearsal(**args)
                msg={**challenge,"kind":src._GOV_OD_CLOCK_KIND,"purpose":"PENDING_SOURCE_STAGE",
                     "lower_utc":BASE+80,"upper_utc":BASE+81}
                sent=src.time.monotonic_ns()
                signature,clock_proof=sign("CLOCK",msg,"clock")
                received=src.time.monotonic_ns()
                statement=src.mobile_pending_device_statement_rehearsal(challenge,clock_proof)
                (root/"mobile-challenge").write_bytes(src._gov_od_attestation_bytes("MOBILE_DEVICE",statement))
                def device(key):
                    return dict(public_der=mobile_key,signature=base64.b64encode(openssl(
                        "dgst","-sha256","-sign",key,"mobile-challenge")).decode())
                mobile=device("mobile.key")
                wrong_device=device("unpaired.key")
                evidence=dict(envelope=msg,signature=signature,clock_public_der=clock_key,
                              sent_mono_ns=sent,received_mono_ns=received,current_mono_ns=src.time.monotonic_ns())
                clock=dict(clock_evidence=evidence,clock_authority_sha256=pin["clock_authority_sha256"],
                           device_evidence=mobile)
                with self.assertRaisesRegex(ValueError,"OD_ATTESTATION_SIGNATURE_HOLD"):
                    src.prepare_mobile_pending_rehearsal(**args,**{**clock,"device_evidence":wrong_device})

                with self.assertRaisesRegex(ValueError,"OD_UTC_CLOCK_CHALLENGE"):
                    src.prepare_mobile_pending_rehearsal(**{**args,"plan":P(51)},**clock)
                with patch.object(src.time,"monotonic_ns",return_value=sent+6*10**9):
                    with self.assertRaisesRegex(ValueError,"OD_UTC_CLOCK_SPAN_HOLD"):
                        src.prepare_mobile_pending_rehearsal(**args,**clock)
                self.assertEqual(ledger.readback(),[])
                pending=src.prepare_mobile_pending_rehearsal(**args,**clock)
                self.assertNotIn("url",pending)
                self.assertEqual(ledger.readback()[0]["state"],"PENDING")
                with self.assertRaisesRegex(ValueError,"OD_MOBILE_REVISION_HOLD"):
                    ledger.claim_pending(plan=P(51),seq=0,clock=C(80),
                                         expected_revision=challenge["ledger_revision_sha256"])
                with self.assertRaisesRegex(ValueError,"OD_UTC_CLOCK_CHALLENGE"):
                    src.prepare_mobile_pending_rehearsal(**args,**clock)
                witness=dict(kind="EVENTRADAR_V3_MOBILE_WITNESS_REHEARSAL",serial=pending["serial"],
                             pending_projection_sha256=src._gov_od_hash(pending),
                             previous_witness_sha256=prev_witness)
                sig,latest=sign("MOBILE_PEND_READBACK",witness,"readback")
                readback=dict(ledger_path=str(journal/"od-ledger.db"),pending=pending,witness=witness,
                    signature=sig,verifier_public_der=packet["verifier_public_der"],
                    verifier_authority_sha256=pin["verifier_key_sha256"],expected_latest_witness_sha256=latest,
                    expected_previous_witness_sha256=prev_witness,expected_history_sha256=history,
                    expected_ledger_id=ledger.ledger_id,expected_device_key_sha256=key_pin,
                    device_evidence={**mobile,"public_der":base64.b64encode(mobile_key).decode()})
                child = """
import json,base64,sys
def no_socket(event,args):
    if event.startswith('socket.'):
        raise PermissionError("NO_NETWORK")
sys.addaudithook(no_socket)
from scripts.p30_multisource_review_lkg import verify_mobile_pending_readback_rehearsal
a=json.load(sys.stdin)
a["verifier_public_der"]=base64.b64decode(a["verifier_public_der"])
a["device_evidence"]["public_der"]=base64.b64decode(a["device_evidence"]["public_der"])
print(json.dumps(verify_mobile_pending_readback_rehearsal(**a)))
"""
                def verify(**overrides):
                    return subprocess.run([sys.executable,"-B","-c",child],input=json.dumps({
                        **readback,**overrides}),text=True,capture_output=True,timeout=10)
                result=verify()
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(json.loads(result.stdout),{"decision":"MOBILE_PEND_WITNESS_REHEARSAL_ONLY",
                    "native_get":0,"pilot_active":False,"production_authority":False,"published_delta":0,
                    "release_state":src.HOLD,"source_claims":0})
                custody_opts = {"include_custody_handoff": True}
                held_db = journal/"od-ledger.db"
                before = tuple((p.name, p.read_bytes()) for p in (held_db, journal/"od-ledger.db-wal")
                               if p.exists())
                export = verify(**custody_opts)
                self.assertEqual(export.returncode, 0, export.stderr)
                custody = json.loads(export.stdout)
                self.assertEqual(custody.pop("custody_handoff"), {
                    "kind":"EVENTRADAR_V3_MOBILE_CUSTODY_HANDOFF_REHEARSAL_V1",
                    "serial":pending["serial"],
                    "revision_sha256":pending["pending_revision_sha256"],
                    "history_sha256":history,
                    "pending_sha256":pending["pending_sha256"],
                    "witness_sha256":latest,
                    "previous_witness_sha256":prev_witness,
                })
                self.assertEqual(custody, json.loads(result.stdout))
                for private in (str(root), nonce, ledger.ledger_id, sig,
                                pending["device_key_sha256"], pending["clock_authority_sha256"],
                                pending["previous_revision_sha256"], witness["pending_projection_sha256"]):
                    self.assertNotIn(private, export.stdout)
                self.assertEqual(verify(**custody_opts).stdout, export.stdout)
                for changes, hold in (
                    ({"expected_latest_witness_sha256":"6"*64}, "OD_MOBILE_WITNESS_NOT_LATEST_HOLD"),
                    ({"expected_previous_witness_sha256":"6"*64}, "OD_MOBILE_WITNESS_BINDING_HOLD"),
                    ({"expected_history_sha256":"6"*64}, "OD_MOBILE_PEND_READBACK_HOLD"),
                    ({"ledger_path":str(old_db)}, "OD_MOBILE_PEND_READBACK_HOLD"),
                    ({"include_custody_handoff":1}, "OD_MOBILE_PEND_READBACK_HOLD"),
                ):
                    with self.subTest(hold=hold, fields=tuple(changes)):
                        denied = verify(**{**custody_opts, **changes})
                        self.assertNotEqual(denied.returncode, 0)
                        self.assertEqual(denied.stdout, "")
                        self.assertIn(hold, denied.stderr)
                self.assertEqual(before, tuple((p.name, p.read_bytes()) for p in
                                 (held_db, journal/"od-ledger.db-wal") if p.exists()))
                self.assertIn("OD_MOBILE_WITNESS_AUTHORITY_HOLD",
                              verify(expected_device_key_sha256="5"*64).stderr)
                self.assertIn("OD_ATTESTATION_SIGNATURE_HOLD",verify(device_evidence={
                    **readback["device_evidence"],"signature":wrong_device["signature"]}).stderr)
                ledger_id=ledger.ledger_id
                sealed=root/"isolated-copy.db"
                with src.contextlib.closing(src.sqlite3.connect(sealed)) as copy:
                    ledger._db.backup(copy)
            import os
            sealed.chmod(0o600)
            phone_lab,_,_,prior_pin=_private_mobile_lab_for_operator(root)
            expected_challenge="f"*64
            readback.pop("ledger_path")
            fixture={ "kind":"EVENTRADAR_V3_MOBILE_OPERATOR_EVIDENCE_V1",
                      "report_challenge":expected_challenge,
                      "ledger_blob_sha256":hashlib.sha256(sealed.read_bytes()).hexdigest(),
                      "clock": {**evidence,"clock_public_der":base64.b64encode(clock_key).decode()},
                      "readback":readback}
            packet_file=root/"receipt.json"
            packet_file.touch(mode=0o600)
            entry=r"""
import sys
def offline(event, args):
    if event.startswith("socket."):
        raise PermissionError("NO_NETWORK")
sys.addaudithook(offline)
from scripts.p30_multisource_review_lkg import main
sys.argv[0]="eventradar"
raise SystemExit(main())
"""
            def operator(*extra,pin=prior_pin):
                opts=["--open-data-mobile-readiness","--input",str(phone_lab),
                      "--mobile-manifest-sha256",pin,"--mobile-readback-challenge",expected_challenge]
                return subprocess.run([sys.executable,"-B","-c",entry,*opts,*extra],cwd=Path(__file__).resolve().parents[2],
                                      capture_output=True,text=True,timeout=15)
            def run_packet(data, anchor=None, copy=sealed):
                body=src._mobile_export_json(data)
                packet_file.write_bytes(body)
                pin=hashlib.sha256(body).hexdigest() if anchor is None else anchor
                return operator("--mobile-readiness-packet",str(packet_file),
                                "--mobile-readiness-ledger",str(copy),
                                "--mobile-readiness-packet-sha256",pin)
            def files():
                return {p.relative_to(phone_lab):p.read_bytes() for p in phone_lab.rglob("*") if p.is_file()}
            old_phone, old_copy, old_files=files(),sealed.read_bytes(),set(root.iterdir())
            missing=operator()
            self.assertEqual(missing.returncode,0,missing.stderr)
            local=json.loads(missing.stdout)
            self.assertTrue(local["lab_backup_and_pending_reconciled"])
            self.assertEqual(local["next_requirement"],"SEPARATE_PINNED_V3_REHEARSAL_EVIDENCE")
            complete=run_packet(fixture)
            self.assertEqual(complete.returncode,0,complete.stdout+complete.stderr)
            good=json.loads(complete.stdout)
            self.assertTrue(good["signed_clock_device_witness_and_v3_readback_checked"])
            self.assertEqual(good["next_requirement"],"INDEPENDENT_PHONE_IDENTITY_ATTESTATION")
            for key in ("device_identity_proven","production_history_migrated","production_latest_witness_verified",
                        "production_utc_verified","pilot_active","production_authority"):
                self.assertIs(good[key],False)
            for key in ("native_get","source_claims","published_delta"):
                self.assertEqual(good[key],0)
            for private in (str(root),expected_challenge,prior_pin,witness["pending_projection_sha256"],
                            str(ledger_id),fixture["clock"]["clock_public_der"],str(phone_lab)):
                self.assertNotIn(private,complete.stdout+complete.stderr)
            invalid=[
                operator(pin="0"*64), run_packet(fixture,anchor="0"*64),
                run_packet({**fixture,"report_challenge":"0"*64}),
                run_packet({**fixture,"clock":{**fixture["clock"],"signature":sig}}),
                run_packet({**fixture,"readback":{**readback,"expected_latest_witness_sha256":"6"*64}}),
                run_packet(fixture,copy=old_db),
            ]
            for case in invalid:
                self.assertEqual(case.returncode,2,case.stdout+case.stderr)
                self.assertTrue(json.loads(case.stdout)["evidence_rejected"])
                self.assertFalse(json.loads(case.stdout)["signed_clock_device_witness_and_v3_readback_checked"])
            self.assertEqual((old_phone,old_copy,old_files),(files(),sealed.read_bytes(),set(root.iterdir())))
            with GovOpenDataLedger(journal,ACT,expected_id=ledger_id,expected_history_pin=history) as ledger:
                self.assertEqual(ledger.readback()[0]["state"],"PENDING")
                # A fresh clock alone does not authorize replay after process loss.
                with self.assertRaisesRegex(ValueError,"OD_UNCERTAIN_NO_REPLAY_HOLD"):
                    ledger.claim_pending(plan=P(51),seq=0,clock=C(180))


class MobileLabCandidateExport(unittest.TestCase):
    def test_cli_batch_export_and_rollback_rederive_history_and_all_event_identities(self):
        import sqlite3
        import zipfile
        from contextlib import closing
        src="scripts.p30_multisource_review_lkg"
        repo=Path(__file__).resolve().parents[2]
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        canonical=lambda v:json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"))
        role=dict(scope="V3_G01_SYNTHETIC_LAB",authority="HOLD",pilot="NOT_ACTIVE",
                  publisher="DISABLED",source_gets=0,production_published=0)
        def item(n,title,venue,day):
            return dict(activity_id=f"LAB-{n:03d}",title=title,location=venue,
                        start_date=day,end_date=day,price=None,showtimes=None,detail="HOLD")
        old=item(1,"合成舊活動","隔離舊館","2030-01-12")
        updated=item(1,"合成舊活動","隔離新館","2030-01-13")
        removed=item(2,"合成已移除","隔離山館","2030-01-15")
        added=item(3,"合成新增活動","隔離海館","2030-01-16")
        steady=item(4,"合成保留活動","隔離展演場","2030-01-17")
        delta={"changed":[{"id":"SYNTHETIC-1","fields":["location","date","period_end_date"]}],
               "added":["SYNTHETIC-3"],"removed":["SYNTHETIC-2"]}
        child="""import os,runpy,stat,sys
def fence(event,args):
    if event.startswith('socket.'):
        raise PermissionError('NO_NETWORK')
sys.addaudithook(fence)
fault=os.environ.get('ER_SYNTHETIC_EXPORT_FAULT')
if fault=='prelink':
    def link(*args,**kwargs):
        raise OSError('SYNTHETIC_PRELINK_TEST_HOLD')
    os.link=link
elif fault=='directory-fsync':
    original_fsync=os.fsync
    def fsync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError('SYNTHETIC_DIR_FSYNC_TEST')
        return original_fsync(fd)
    os.fsync=fsync
elif fault=='linked-readback':
    from scripts import p30_multisource_review_lkg as core
    original_read=core._mobile_export_bytes
    def read(path,*args,**kwargs):
        if path.name=='eventradar-v3-g03-synthetic.zip':
            raise OSError('SYNTHETIC_LINKED_READBACK_TEST')
        return original_read(path,*args,**kwargs)
    core._mobile_export_bytes=read
    raise SystemExit(core.main())
runpy.run_module('scripts.p30_multisource_review_lkg',run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            candidate=work/"_isolated_review"/"eventradar-v3-g03-synthetic.zip"
            backup=candidate.parent/".eventradar-v3-lab"/"backup"
            cf=backup/"catalog.db"
            ledger=backup/"ledger.db"
            mf=backup/"manifest.json"
            state=candidate.parent/"eventradar-v3-g03-sqlite-lkg.json"
            legacy=candidate.parent/"eventradar-v3-g03-lkg.json"
            def cli(*args,fault=""):
                return subprocess.run([sys.executable,"-B","-c",child,*args],cwd=work,
                    env={**os.environ,"PYTHONPATH":str(repo),"ER_SYNTHETIC_EXPORT_FAULT":fault},
                    capture_output=True,text=True,timeout=10)
            fixture=work/"synthetic-batch.json"
            fixture.write_text(canonical({"prior":[steady,removed,old],"current":[added,updated,steady]}))
            fixture.chmod(0o600)
            def build(pin,out=backup):
                return cli("--open-data-mobile-batch-fixture","--input",str(fixture),"--mobile-batch-input-sha256",
                           pin,"--output",str(out))
            self.assertIn("LAB_BATCH_INPUT_PIN_HOLD",build("f"*64).stderr)
            self.assertIn("ISOLATED_OUTPUT_ONLY_HOLD",build(digest(fixture),work/"backup").stderr)
            self.assertFalse(candidate.parent.exists())
            built=build(digest(fixture))
            self.assertEqual(built.returncode,0,built.stderr)
            mfpin=json.loads(built.stdout)["manifest_sha256"]
            self.assertEqual(mfpin,digest(mf))
            self.assertIn("LAB_BATCH_OUTPUT_HOLD",build(digest(fixture)).stderr)
            with closing(sqlite3.connect(cf.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
                self.assertEqual(db.execute("select count(*) from event").fetchone(),(4,))
                pair=db.execute("select from_sha256,to_sha256 from snapshot_diff").fetchone()
            def seal():
                mf.write_text(canonical(dict(scope=role["scope"],catalog_sha256=digest(cf),
                                             ledger_sha256=digest(ledger))))
                return digest(mf)
            hashes={p.name:digest(p) for p in backup.iterdir()}
            def export(pin):
                return cli("--open-data-mobile-export","--input",str(backup),"--mobile-manifest-sha256",pin,
                           "--output",str(candidate))
            result=export(mfpin)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)["real_activities"],0)
            intended=candidate.parent/"independently-retained.zip"
            candidate.rename(intended)
            zpin=json.loads(result.stdout)["zip_sha256"]
            self.assertEqual(digest(intended),zpin)
            export_args=("--open-data-mobile-export","--input",str(backup),
                         "--mobile-manifest-sha256",mfpin,"--output",str(candidate))
            invalid=cli(*export_args,fault="prelink")
            self.assertEqual(invalid.returncode,2,invalid.stderr)
            self.assertIn("SYNTHETIC_PRELINK_TEST_HOLD",invalid.stderr)
            self.assertFalse(candidate.exists())
            for fault in ("directory-fsync","linked-readback"):
                with self.subTest(fault=fault):
                    uncertain=cli(*export_args,fault=fault)
                    self.assertEqual(uncertain.returncode,2,uncertain.stderr)
                    self.assertIn("SYNTHETIC_EXPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED",uncertain.stderr)
                    self.assertEqual(digest(candidate),zpin)
                    before_file=candidate.stat()
                    bad=cli(*export_args,"--mobile-export-readback-sha256","0"*64)
                    self.assertIn("SYNTHETIC_EXPORT_READBACK_PIN_HOLD",bad.stderr)
                    good=cli(*export_args,"--mobile-export-readback-sha256",zpin)
                    self.assertEqual(good.returncode,0,good.stderr)
                    self.assertEqual(json.loads(good.stdout)["result"],"SYNTHETIC_EXPORT_READBACK_PASS")
                    self.assertEqual(export(mfpin).returncode,2)
                    self.assertEqual((candidate.stat().st_ino,candidate.stat().st_mtime_ns,digest(candidate)),
                                     (before_file.st_ino,before_file.st_mtime_ns,zpin))
                    candidate.unlink()
            intended.rename(candidate)
            with zipfile.ZipFile(candidate) as z:
                before,after=(json.loads(z.read(f)) for f in ("prior-candidate-feed.json","candidate-feed.json"))
                self.assertEqual([i["source_event_id"] for i in before],["SYNTHETIC-1","SYNTHETIC-2","SYNTHETIC-4"])
                self.assertEqual([i["source_event_id"] for i in after],["SYNTHETIC-1","SYNTHETIC-3","SYNTHETIC-4"])
                self.assertEqual(json.loads(z.read("candidate-diff.json")),dict(**delta,scope=role["scope"],
                                                                            previous_snapshot=pair[0],current_snapshot=pair[1]))
                self.assertTrue(all(i["url"]=="" and not i["published"] and not i["formal_field_pass"]
                        and i["_candidate"]["price"]=="UNKNOWN" for i in after+before))
            def select(action,pred,proof=True):
                kw=("--mobile-backup",str(backup),"--mobile-manifest-sha256",mfpin) if proof else ()
                return cli("--open-data-mobile-lkg","--input",str(candidate),"--mobile-bundle-sha256",zpin,
                           "--mobile-lkg-action",action,"--mobile-lkg-sha256",pred,
                           "--output",str(state if proof else legacy),*kw)
            self.assertIn("MOBILE_LKG_DIFF_HOLD",select("current","EMPTY",proof=False).stderr)
            self.assertFalse(legacy.exists())
            result=select("current","EMPTY")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(state.read_bytes())["candidate_feed"],after)
            self.assertEqual(json.loads(state.read_bytes())["kind"],"EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V2")
            cpin=digest(state)
            html=candidate.parent/"eventradar-v3-g03-sqlite-lkg-current.html"
            preview=cli("--open-data-mobile-lkg-preview","--input",str(candidate),"--mobile-bundle-sha256",zpin,
                        "--mobile-lkg-sha256",cpin,"--output",str(html),"--mobile-backup",str(backup),
                        "--mobile-manifest-sha256",mfpin)
            self.assertEqual(preview.returncode,0,preview.stderr)
            self.assertEqual(digest(state),cpin)
            report=html.read_text()
            for value in ("顯示 6 / 6","SYNTHETIC-1 · 場地","SYNTHETIC-2 · 移除","SYNTHETIC-3 · 新增","合成保留活動",
                          'value="added">新增（1）','value="removed">移除（1）',
                          'value="changed">欄位變動（1）','value="unchanged">無欄位變動（1）',
                          "新增／移除僅指前後快照是否收錄。"):
                self.assertIn(value,report)
            self.assertNotIn("SYNTHETIC-1 · 名稱",report)
            self.assertEqual(report.count('class="change-caption">欄位變動：場地、起日、迄日'),2)
            self.assertEqual(report.count('data-change="changed"'),2)
            self.assertEqual(report.count('data-change="unchanged"'),2)
            # Exercise the actual SQLite CLI preview controller and generated event bindings.
            import re
            import shutil
            current_script=re.search(r"<script>(.*?)</script>",report,re.S).group(1)
            cards=re.findall(r'<article data-version="([^"]+)" data-source="([^"]+)" data-change="([^"]+)" data-event="([^"]+)">',report)
            differences=re.findall(r'<tr data-event="([^"]+)">',report)
            self.assertEqual(differences,["1","1","1","2","3"])
            if node:=shutil.which("node"):
                model=r"""
                const assert = require("node:assert/strict"), vm = require("node:vm");
                const raw = JSON.parse(process.argv[1]);
                const el = () => ({value:"", hidden:true, listeners:{},
                  addEventListener(name,callback){this.listeners[name]=callback;}, focus(){}});
                const ids = {};
                const get = (id) => ids[id] ||= el();
                const cards = raw.cards.map(([version,source,change,event]) => ({
                  hidden:false, dataset:{version,source,change,event},
                  querySelector:() => ({textContent:"活動"}),
                }));
                const rows = raw.differences.map(event => ({hidden:false,dataset:{event}}));
                const document = {getElementById:get,querySelectorAll:(name) => {
                  assert.ok(["#review-cards > article","#review-delta tbody > tr"].includes(name));
                  return name.startsWith("#review-cards") ? cards : rows;
                }};
                vm.runInNewContext(raw.script,{document,window:el()},{timeout:1000});
                const visible = () => rows.filter(row => !row.hidden).map(row => row.dataset.event);
                assert.deepEqual(visible(),["1","1","1","2","3"]);
                get("review-version").value="prior";
                get("review-version").listeners.change();
                assert.deepEqual(visible(),["1","1","1","2"]);
                get("review-change").value="changed";
                get("review-change").listeners.change();
                assert.deepEqual(visible(),["1","1","1"]);
                get("review-change").value="unchanged";
                get("review-change").listeners.change();
                assert.deepEqual(visible(),[]);
                assert.equal(get("review-delta").hidden,true);
                assert.equal(get("review-delta-empty").textContent,"目前顯示的活動沒有欄位差異。");
                get("review-change").value="added";
                get("review-change").listeners.change();
                assert.deepEqual(visible(),[]);
                assert.equal(get("review-delta-empty").textContent,"沒有符合篩選的活動可比較。");
                get("review-reset").listeners.click();
                assert.deepEqual(visible(),["1","1","1","2","3"]);
                """
                payload=json.dumps({"script":current_script,"cards":cards,"differences":differences})
                # A finite synthetic argv value requires no parent pipe bytes
                # or EOF. Keep Node's process deadline and the VM bound.
                self.assertLessEqual(len(payload.encode("utf-8")),16*1024)
                checked=subprocess.run([node,"-e",model,"--",payload],stdin=subprocess.DEVNULL,
                                       capture_output=True,text=True,timeout=8)
                self.assertEqual(checked.returncode,0,checked.stderr)
            self.assertRegex(report,r'data-version="current" data-source="1" data-change="added" data-event="3">.*SYNTHETIC-3')
            self.assertRegex(report,r'data-version="prior" data-source="1" data-change="removed" data-event="2">.*SYNTHETIC-2')
            current_handoff=candidate.parent/"eventradar-v3-g03-pwa-handoff-current.zip"
            prior_handoff=candidate.parent/"eventradar-v3-g03-pwa-handoff-prior.zip"
            def handoff(state_pin,path,manifest_pin=mfpin):
                return cli("--open-data-mobile-pwa-handoff","--input",str(candidate),"--mobile-bundle-sha256",zpin,
                           "--mobile-lkg-sha256",state_pin,"--output",str(path),"--mobile-backup",str(backup),
                           "--mobile-manifest-sha256",manifest_pin)
            def inspect_handoff(path,result,selection,original_feed,snapshot,selected_state):
                self.assertEqual(result.returncode,0,result.stderr)
                status=json.loads(result.stdout)
                self.assertEqual(status["result"],"SYNTHETIC_PWA_HANDOFF_PASS")
                self.assertEqual((status["selected"],status["rows"],status["real_activities"],
                                  status["publish_permitted"],status["source_gets"]),
                                 (selection,len(original_feed),0,False,0))
                self.assertEqual(status["portable_sha256"],digest(path))
                self.assertEqual(path.stat().st_mode & 0o777,0o600)
                with zipfile.ZipFile(path) as portable:
                    picker_name="eventradar-v3-pwa-local-candidates.json"
                    receipt_name="eventradar-v3-pwa-local-receipt.json"
                    self.assertEqual(portable.namelist(),[picker_name,receipt_name])
                    self.assertIsNone(portable.testzip())
                    picker=portable.read(picker_name)
                    receipt=json.loads(portable.read(receipt_name))
                    self.assertEqual(receipt["picker_contract_git_sha"],"39140da9952569901e92ffbd92221a4b6e408977")
                    self.assertEqual(receipt["files"],{picker_name:hashlib.sha256(picker).hexdigest()})
                    self.assertEqual(receipt["files"][picker_name],status["picker_sha256"])
                    self.assertEqual((receipt["source_manifest_sha256"],receipt["bundle_sha256"],
                                      receipt["source_snapshot_sha256"],receipt["state_sha256"]),
                                     (mfpin,zpin,snapshot,selected_state))
                    self.assertEqual(receipt["source_feed_sha256"],json.loads(state.read_bytes())["feed_sha256"])
                    self.assertEqual(digest(state),selected_state)
                    projected=json.loads(picker)
                    self.assertEqual([i["source_event_id"] for i in projected],
                                     [i["source_event_id"] for i in original_feed])
                    for mapped,source in zip(projected,original_feed):
                        self.assertEqual(mapped["title"],"【合成預覽】"+source["title"])
                        self.assertEqual(mapped["url"],"https://eventradar-fixture.invalid/"+source["source_event_id"])
                        self.assertEqual([mapped[k] for k in ("date","location","price","description")],
                                         ["未確認","未確認","未確認",""])
                        self.assertFalse(any(k in mapped for k in ("img_url","scraped_at","ticket_url","reminders")))
                        meta=mapped["_candidate"]
                        self.assertEqual((meta["scope"],meta["decision"],meta["sources"],meta["field_evidence"]),
                                         ("CANDIDATE_PREVIEW_ONLY","REVIEW_WITH_HOLD",[],{}))
                        self.assertTrue(meta["hold_reasons"])
                        for key in ("published","formal_field_pass","golden_accepted"):
                            self.assertIs(mapped[key],False)
                            self.assertIs(meta[key],False)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",handoff("0"*64,current_handoff).stderr)
            self.assertIn("MOBILE_PWA_HANDOFF_SELECTION_NAME_HOLD",handoff(cpin,prior_handoff).stderr)
            self.assertIn("ISOLATED_OUTPUT_ONLY_HOLD",handoff(cpin,work/"data.json").stderr)
            self.assertFalse(prior_handoff.exists())
            inspect_handoff(current_handoff,handoff(cpin,current_handoff),"current",after,pair[1],cpin)
            current_handoff_before=digest(current_handoff)
            self.assertEqual(handoff(cpin,current_handoff).returncode,2)
            self.assertEqual(digest(current_handoff),current_handoff_before)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",select("prior","0"*64).stderr)
            self.assertIn("MOBILE_LKG_PRIOR_REQUIRED_HOLD",select("reselect-current",cpin).stderr)
            self.assertEqual(digest(state),cpin)
            rolled=select("prior",cpin)
            self.assertEqual(rolled.returncode,0,rolled.stderr)
            self.assertEqual(json.loads(state.read_bytes())["candidate_feed"],before)
            ppin=digest(state)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",handoff(cpin,prior_handoff).stderr)
            self.assertIn("MANIFEST_PIN_HOLD",handoff(ppin,prior_handoff,"0"*64).stderr)
            inspect_handoff(prior_handoff,handoff(ppin,prior_handoff),"prior",before,pair[0],ppin)
            self.assertNotEqual(digest(prior_handoff),current_handoff_before)
            self.assertEqual(digest(current_handoff),current_handoff_before)
            self.assertEqual(select("readback",ppin).returncode,0)

            # Explicit recovery of the SAME sealed pair after rollback. A
            # distinct state digest prevents replay of the original current pin.
            prior_bytes=state.read_bytes()
            self.assertIn("MOBILE_LKG_RESELECT_PROVENANCE_HOLD",
                          select("reselect-current",ppin,proof=False).stderr)
            self.assertIn("MOBILE_LKG_EXPECTED_STATE_HOLD",select("reselect-current","EMPTY").stderr)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",select("reselect-current",cpin).stderr)
            altered=json.loads(prior_bytes)
            altered["candidate_feed"][0]["location"]="隔離仿冒地點"
            state.write_text(canonical(altered))
            self.assertIn("MOBILE_LKG_PRIOR_REQUIRED_HOLD",
                          select("reselect-current",digest(state)).stderr)
            self.assertEqual(json.loads(state.read_bytes()),altered)
            state.write_bytes(prior_bytes)

            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as pool:
                attempts=list(pool.map(lambda _:select("reselect-current",ppin),range(2)))
            self.assertEqual(sorted(x.returncode for x in attempts),[0,2],attempts)
            status=json.loads(next(x.stdout for x in attempts if x.returncode==0))
            final_pin=digest(state)
            self.assertNotIn(final_pin,(cpin,ppin))
            transition={"kind":"SQLITE_BOUND_RESELECT_CURRENT_V1",
                        "from_prior_state_sha256":ppin,"original_current_state_sha256":cpin}
            self.assertEqual(status["state_sha256"],final_pin)
            self.assertEqual((status["selected"],status["selection_transition"],status["release_state"],
                              status["publish_permitted"],status["source_gets"]),
                             ("current",transition,"HARD_HOLD_NO_PUBLICATION",False,0))
            data=json.loads(state.read_bytes())
            self.assertEqual(data["candidate_feed"],after)
            self.assertEqual(data["selection_transition"],transition)
            self.assertEqual(json.loads(select("readback",final_pin).stdout)["selection_transition"],transition)
            for action,pred,reason in (
                    ("prior",cpin,"MOBILE_LKG_PREDECESSOR_HOLD"),
                    ("prior",final_pin,"MOBILE_LKG_CURRENT_REQUIRED_HOLD"),
                    ("reselect-current",ppin,"MOBILE_LKG_PREDECESSOR_HOLD"),
                    ("reselect-current",final_pin,"MOBILE_LKG_PRIOR_REQUIRED_HOLD")):
                self.assertIn(reason,select(action,pred).stderr)
            new_html=candidate.parent/"eventradar-v3-g03-sqlite-lkg-reselected-current.html"
            self.assertIn("MOBILE_LKG_PREVIEW_SELECTION_NAME_HOLD",
                cli("--open-data-mobile-lkg-preview","--input",str(candidate),"--mobile-bundle-sha256",zpin,
                    "--mobile-lkg-sha256",final_pin,"--output",str(html),"--mobile-backup",str(backup),
                    "--mobile-manifest-sha256",mfpin).stderr)
            new_view=cli("--open-data-mobile-lkg-preview","--input",str(candidate),"--mobile-bundle-sha256",zpin,
                         "--mobile-lkg-sha256",final_pin,"--output",str(new_html),"--mobile-backup",str(backup),
                         "--mobile-manifest-sha256",mfpin)
            self.assertEqual(new_view.returncode,0,new_view.stderr)
            self.assertIn("回復前版後重新選回",new_html.read_text())
            self.assertEqual(json.loads(new_view.stdout)["selection_transition"],transition)
            new_handoff=candidate.parent/"eventradar-v3-g03-pwa-handoff-reselected-current.zip"
            inspect_handoff(new_handoff,handoff(final_pin,new_handoff),"current",after,pair[1],final_pin)
            with zipfile.ZipFile(new_handoff) as portable:
                receipt=json.loads(portable.read("eventradar-v3-pwa-local-receipt.json"))
                self.assertEqual(receipt["selection_transition"],transition)
            self.assertEqual(html.read_text(),report)
            self.assertEqual(digest(current_handoff),current_handoff_before)
            self.assertEqual(digest(state),final_pin)
            self.assertEqual(digest(candidate),zpin)
            self.assertEqual({p.name:digest(p) for p in backup.iterdir()},hashes)

            # An internally incorrect diff stays HOLD with a freshly pinned input.
            candidate.unlink()
            with closing(sqlite3.connect(cf)) as db, db:
                db.execute("update snapshot_diff set change_record=?",(canonical({**delta,"removed":[]}),))
            self.assertIn("DERIVED_DIFF_MISMATCH_HOLD",export(seal()).stderr)
            self.assertFalse(candidate.exists())
            with closing(sqlite3.connect(cf)) as db, db:
                db.execute("update snapshot_diff set change_record=?",(canonical(delta),))
                db.execute("update event set venue='隔離不同展館' where event_key='LAB-004'")
            self.assertIn("LAB_BATCH_REGISTRY_BINDING_HOLD",export(seal()).stderr)
            self.assertFalse(candidate.exists())


    def test_cli_quote_heavy_valid_sqlite_batch_can_preview_current_and_rollback(self):
        import os
        import stat
        import subprocess
        import sys
        import zipfile
        from html.parser import HTMLParser

        class PreviewText(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.titles=[]
                self.capture=False
                self.attributes=[]
            def handle_starttag(self,tag,attrs):
                self.capture=tag=="h3"
                self.attributes.extend((tag,key,value) for key,value in attrs)
            def handle_endtag(self,tag):
                if tag=="h3":
                    self.capture=False
            def handle_data(self,data):
                if self.capture:
                    self.titles.append(data)

        repo=Path(__file__).resolve().parents[2]
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        quote_mix="'"+chr(34)
        prior_title="合成"+quote_mix*39+"前 & 國"
        current_title="合成"+quote_mix*39+"後 & 國"
        venue_base="隔離"+quote_mix*39
        def items(title,venue,day):
            return [dict(activity_id=f"LAB-{i:03d}",title=title,location=venue,
                         start_date=day,end_date=day,price=None,showtimes=None,detail="HOLD")
                    for i in range(1,13)]
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            allowed=work/"_isolated_review"
            backup=allowed/".eventradar-v3-lab"/"backup"
            archive=allowed/"eventradar-v3-g03-synthetic.zip"
            state=allowed/"eventradar-v3-g03-sqlite-lkg.json"
            source=work/"fixture.json"
            source.write_text(json.dumps({"prior":items(prior_title,venue_base+"前 & 場","2030-01-01"),
                                          "current":items(current_title,venue_base+"後 & 場","2030-01-02")},
                                         ensure_ascii=False),encoding="utf-8")
            source.chmod(0o600)

            def cli(*args):
                child=("import runpy,sys\n"
                       "def fence(event,args):\n"
                       "    if event.startswith('socket.'): raise PermissionError('NO_NETWORK')\n"
                       "sys.addaudithook(fence)\n"
                       "runpy.run_module('scripts.p30_multisource_review_lkg',run_name='__main__')\n")
                return subprocess.run([sys.executable,"-B","-c",child,*map(str,args)],cwd=work,
                    capture_output=True,text=True,env={**os.environ,"PYTHONPATH":str(repo)})

            stage=cli("--open-data-mobile-batch-fixture","--input",source,"--output",backup,
                      "--mobile-batch-input-sha256",digest(source))
            self.assertEqual(stage.returncode,0,stage.stderr)
            proof=("--mobile-manifest-sha256",json.loads(stage.stdout)["manifest_sha256"])
            exported=cli("--open-data-mobile-export","--input",backup,"--output",archive,*proof)
            self.assertEqual(exported.returncode,0,exported.stderr)
            pin=digest(archive)
            with zipfile.ZipFile(archive) as z:
                for name in ("prior-candidate-feed.json","candidate-feed.json"):
                    self.assertLessEqual(len(z.read(name)),8192)
                    self.assertEqual(len(json.loads(z.read(name))),12)

            pinned=("--input",archive,"--mobile-bundle-sha256",pin,"--mobile-backup",backup,*proof)
            def select(action,expected):
                return cli("--open-data-mobile-lkg",*pinned,"--output",state,
                           "--mobile-lkg-action",action,"--mobile-lkg-sha256",expected)
            initial=select("current","EMPTY")
            self.assertEqual(initial.returncode,0,initial.stderr)
            cpin=digest(state)
            for selection in ("current","prior"):
                if selection=="prior":
                    rollback=select("prior",cpin)
                    self.assertEqual(rollback.returncode,0,rollback.stderr)
                    self.assertNotEqual(digest(state),cpin)
                expected=digest(state)
                dest=allowed/f"eventradar-v3-g03-sqlite-lkg-{selection}.html"
                displayed=cli("--open-data-mobile-lkg-preview",*pinned,"--output",dest,
                              "--mobile-lkg-sha256",expected)
                self.assertEqual(displayed.returncode,0,displayed.stderr)
                self.assertEqual(json.loads(displayed.stdout)["selected"],selection)
                self.assertEqual((digest(state),digest(archive)),(expected,pin))
                self.assertEqual(stat.S_IMODE(dest.stat().st_mode),0o600)
                self.assertLessEqual(dest.stat().st_size,64*1024)
                raw=dest.read_text(encoding="utf-8")
                parsed=PreviewText()
                parsed.feed(raw)
                self.assertEqual(parsed.titles,[current_title]*12+[prior_title]*12)
                self.assertIn(quote_mix*39+"後 &amp; 國",raw)
                self.assertFalse(any(value and quote_mix*39 in value for _,_,value in parsed.attributes))

    def test_cli_sealed_backup_export_is_readonly_and_no_clobber(self):
        from scripts import p30_multisource_review_lkg as src
        import zipfile
        repo=Path(src.__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            lab=work/".eventradar-v3-lab"
            lab.mkdir(mode=0o700)
            backup=lab/"backup"
            backup.mkdir(mode=0o700)
            dbfile=backup/"catalog.db"
            ledger=backup/"ledger.db"
            ledger.write_bytes(b"synthetic sibling backup digest only")
            with src.contextlib.closing(src.sqlite3.connect(dbfile)) as db, db:
                db.executescript("""
                  PRAGMA user_version=1;
                  CREATE TABLE control(scope,pilot,provider,publisher);
                  INSERT INTO control VALUES('V3_G01_SYNTHETIC_LAB','NOT_ACTIVE','UNCONFIGURED','DISABLED');
                  CREATE TABLE historical_reference(dataset,state);
                  INSERT INTO historical_reference VALUES('#123038','NEVER_RERUN'),('#7778','NEVER_RERUN'),
                    ('TAINEX','HOLD_NEVER_RERUN');
                  CREATE TABLE publish_history(export_sha256,state);
                  CREATE TABLE snapshot_diff(to_sha256,from_sha256,change_kind,change_record);
                  CREATE TABLE source(source_key,policy_state);
                  INSERT INTO source VALUES('lab','SYNTHETIC_NOT_AUTHORITY');
                  CREATE TABLE event(event_key,source_key,source_event_id,title,venue,start_date,end_date,detail_state);
                  INSERT INTO event VALUES('LAB-001','lab','1','合成活動第二版','隔離場地','2030-01-01','2030-01-02','HOLD');
                  CREATE TABLE performance(start_at);
                  CREATE TABLE ticket(price_minor,status);
                  INSERT INTO ticket VALUES(NULL,'UNKNOWN');
                  CREATE TABLE snapshot(snapshot_sha256,prior_sha256,payload,status);
                """)
                previous=None
                hashes=[]
                for title in ("合成活動第一版","合成活動第二版"):
                    raw=src._mobile_export_json(dict(scope="V3_G01_SYNTHETIC_LAB",authority="HOLD",
                        pilot="NOT_ACTIVE",publisher="DISABLED",source_gets=0,production_published=0,
                        data=[dict(activity_id="LAB-001",title=title,location="隔離場地",
                                   start_date="2030-01-01",end_date="2030-01-02",price=None,
                                   showtimes=None,detail="HOLD")]))
                    latest=hashlib.sha256(raw).hexdigest()
                    db.execute("INSERT INTO snapshot VALUES(?,?,?,?)",
                               (latest,previous,raw.decode(),"SYNTHETIC_CANDIDATE_ONLY"))
                    hashes.append(latest)
                    previous=latest
                db.execute("INSERT INTO publish_history VALUES(?,?)",(latest,"LOCAL_CANDIDATE_NOT_PUBLISHED"))
                db.execute("INSERT INTO snapshot_diff VALUES(?,?,?,?)",
                           (latest,hashes[0],"SYNTHETIC_FIELD_CHANGE",
                            '{"activity_id":"LAB-001","field":"title"}'))
            manifest=backup/"manifest.json"
            def digest(p):
                return hashlib.sha256(p.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(dict(scope="V3_G01_SYNTHETIC_LAB",
                                                catalog_sha256=digest(dbfile),ledger_sha256=digest(ledger))))
            for p in (dbfile,ledger,manifest):
                p.chmod(0o600)
            original={p.name:digest(p) for p in backup.iterdir()}
            output=work/"_isolated_review"/"eventradar-v3-g03-synthetic.zip"
            child="""import runpy,sys
def fence(event,args):
    if event.startswith('socket.'):
        raise PermissionError('NO_NETWORK')
sys.addaudithook(fence)
runpy.run_module('scripts.p30_multisource_review_lkg',run_name='__main__')
"""
            def cli(pin, dest=output):
                return subprocess.run([sys.executable,"-B","-c",child,"--open-data-mobile-export",
                    "--input",str(backup),"--mobile-manifest-sha256",pin,"--output",str(dest)],
                    cwd=work,env={**src.os.environ,"PYTHONPATH":str(repo)},capture_output=True,text=True,timeout=8)
            self.assertIn("EXTERNAL_MANIFEST_PIN_HOLD",cli("f"*64).stderr)
            self.assertIn("ISOLATED_OUTPUT_ONLY_HOLD",cli(digest(manifest),work/"data.json").stderr)
            wal=backup/"catalog.db-wal"
            wal.write_bytes(b"not sealed")
            wal.chmod(0o600)
            self.assertIn("UNSEALED_BACKUP_HOLD",cli(digest(manifest)).stderr)
            wal.unlink()
            self.assertFalse(output.exists())
            result=cli(digest(manifest))
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(json.loads(result.stdout)["publish_permitted"])
            with zipfile.ZipFile(output) as z:
                receipt=json.loads(z.read("candidate-receipt.json"))
                self.assertEqual(receipt["real_activities"],0)
                self.assertEqual({k:hashlib.sha256(z.read(k)).hexdigest() for k in receipt["files"]},
                                 receipt["files"])
                old,new=(json.loads(z.read(n))[0] for n in ("prior-candidate-feed.json","candidate-feed.json"))
                self.assertEqual([k for k in old if old[k]!=new[k]],["title"])
                self.assertEqual(new["_candidate"],dict(scope="V3_G01_SYNTHETIC_LAB",detail="HOLD",
                                                        price="UNKNOWN",showtimes="UNKNOWN"))
                self.assertEqual(json.loads(z.read("candidate-diff.json"))["changed"],
                                 [{"id":"SYNTHETIC-1","fields":["title"]}])
            pin=digest(output)
            self.assertEqual(cli(digest(manifest)).returncode,2)
            self.assertEqual(digest(output),pin)
            self.assertEqual({p.name:digest(p) for p in backup.iterdir()},original)

            # Exercise verified selection in fresh CLI processes against the
            # exact export above. No prior G01 environment is reinitialized.
            lkg=output.parent/"eventradar-v3-g03-lkg.json"
            def select(action,expected,bundle=output,bundle_pin=pin,dest=lkg,proof_flags=()):
                return subprocess.run([sys.executable,"-B","-c",child,"--open-data-mobile-lkg",
                    "--input",str(bundle),"--mobile-bundle-sha256",bundle_pin,
                    "--mobile-lkg-action",action,"--mobile-lkg-sha256",expected,"--output",str(dest),
                    *proof_flags],cwd=work,env={**src.os.environ,"PYTHONPATH":str(repo)},capture_output=True,text=True,timeout=8)
            self.assertEqual(select("current","EMPTY",bundle_pin="0"*64).returncode,2)
            self.assertEqual(select("current","EMPTY",dest=work/"data.json").returncode,2)
            self.assertFalse(lkg.exists())

            accepted=select("current","EMPTY")
            self.assertEqual(accepted.returncode,0,accepted.stderr)
            current=json.loads(accepted.stdout)
            current_state=digest(lkg)
            self.assertEqual(current["state_sha256"],current_state)
            self.assertEqual(json.loads(lkg.read_bytes())["candidate_feed"],[new])
            self.assertIn("MOBILE_LKG_ALREADY_EXISTS_HOLD",select("current","EMPTY").stderr)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",select("prior","0"*64).stderr)

            # A hostile bundle rebuilt with a new outer pin still fails the
            # member receipt: no unverified rollback and no LKG rewrite.
            broken=work/"eventradar-v3-g03-synthetic.zip"
            # Rebuild a valid ZIP with one changed member but the old receipt.
            with zipfile.ZipFile(output) as before_zip, zipfile.ZipFile(broken,"w") as alternate:
                for info in before_zip.infolist():
                    body=before_zip.read(info)
                    if info.filename=="candidate-diff.json":
                        body=body.replace(b"title",b"venue")
                    alternate.writestr(info,body)
            broken.chmod(0o600)
            self.assertIn("MOBILE_LKG_RECEIPT_HOLD",
                          select("prior",current_state,broken,digest(broken)).stderr)
            self.assertEqual(digest(lkg),current_state)

            switched=select("prior",current_state)
            self.assertEqual(switched.returncode,0,switched.stderr)
            restored=json.loads(lkg.read_bytes())
            rollback_state=digest(lkg)
            self.assertEqual(json.loads(switched.stdout)["state_sha256"],rollback_state)
            self.assertNotEqual(rollback_state,current_state)
            self.assertEqual(restored["candidate_feed"],[old])
            self.assertEqual(restored["release_state"],src.HOLD)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",select("prior",current_state).stderr)
            self.assertIn("MOBILE_LKG_CURRENT_REQUIRED_HOLD",select("prior",rollback_state).stderr)
            receipt=select("readback",rollback_state)
            self.assertEqual(receipt.returncode,0,receipt.stderr)
            self.assertEqual(json.loads(receipt.stdout)["selected"],"prior")
            self.assertEqual(digest(lkg),rollback_state)
            self.assertEqual(digest(output),pin)
            self.assertEqual({p.name:digest(p) for p in backup.iterdir()},original)

            # Exercise the new selector from separate processes, against the
            # exact *same* pinned backup and export, without promoting V1.
            verified=output.parent/"eventradar-v3-g03-sqlite-lkg.json"
            proof_flags=("--mobile-backup",str(backup),"--mobile-manifest-sha256",original["manifest.json"])
            self.assertIn("MOBILE_LKG_OUTPUT_HOLD",select("current","EMPTY",dest=verified).stderr)
            self.assertIn("requires both",select("current","EMPTY",dest=verified,
                          proof_flags=proof_flags[:2]).stderr)
            self.assertFalse(verified.exists())
            self.assertIn("EXTERNAL_MANIFEST_PIN_HOLD",select("current","EMPTY",dest=verified,
                          proof_flags=(*proof_flags[:3],"1"*64)).stderr)
            self.assertFalse(verified.exists())
            chosen=select("current","EMPTY",dest=verified,proof_flags=proof_flags)
            self.assertEqual(chosen.returncode,0,chosen.stderr)
            current_verified=digest(verified)
            # Legacy SQLite-backed state remains usable for its established
            # preview, but is not a supported V2 PWA handoff input.
            legacy_handoff=output.parent/"eventradar-v3-g03-pwa-handoff-current.zip"
            legacy_result=subprocess.run([sys.executable,"-B","-c",child,
                "--open-data-mobile-pwa-handoff","--input",str(output),"--mobile-bundle-sha256",pin,
                "--mobile-lkg-sha256",current_verified,"--output",str(legacy_handoff),*proof_flags],
                cwd=work,env={**src.os.environ,"PYTHONPATH":str(repo)},capture_output=True,text=True,timeout=8)
            self.assertEqual(legacy_result.returncode,2)
            self.assertIn("MOBILE_PWA_HANDOFF_BATCH_V2_REQUIRED_HOLD",legacy_result.stderr)
            self.assertFalse(legacy_handoff.exists())
            self.assertEqual(digest(verified),current_verified)

            proven={"manifest_sha256":original["manifest.json"],"catalog_sha256":original["catalog.db"],
                    "previous_snapshot":hashes[0],"current_snapshot":hashes[1]}
            self.assertEqual(json.loads(chosen.stdout)["source_snapshot_proof"],proven)
            state=json.loads(verified.read_bytes())
            self.assertEqual(state["kind"],"EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V1")
            self.assertEqual(state["source_snapshot_proof"],proven)
            self.assertEqual(state["snapshot_sha256"],hashes[1])
            self.assertEqual(state["candidate_feed"],[new])
            self.assertEqual(digest(lkg),rollback_state)

            # The view is an actual CLI output, not a selection mutation or a
            # way to promote a ZIP-only selection into SQLite-bound evidence.
            def preview(expected,html_dest,required_flags=proof_flags):
                return subprocess.run([sys.executable,"-B","-c",child,"--open-data-mobile-lkg-preview",
                    "--input",str(output),"--mobile-bundle-sha256",pin,"--mobile-lkg-sha256",expected,
                    "--output",str(html_dest),*required_flags],cwd=work,
                    env={**src.os.environ,"PYTHONPATH":str(repo)},capture_output=True,text=True,timeout=8)

            report=verified.parent/"eventradar-v3-g03-sqlite-lkg-current.html"
            prior_report=verified.parent/"eventradar-v3-g03-sqlite-lkg-prior.html"
            self.assertIn("requires pinned SQLite",preview(rollback_state,report,()).stderr)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",preview(rollback_state,report).stderr)
            self.assertIn("MOBILE_LKG_PREVIEW_SELECTION_NAME_HOLD",
                          preview(current_verified,prior_report).stderr)
            self.assertIn("ISOLATED_OUTPUT_ONLY_HOLD",preview(current_verified,work/"index.html").stderr)
            report.symlink_to(verified)
            self.assertIn("MOBILE_LKG_PREVIEW_OUTPUT_HOLD",preview(current_verified,report).stderr)
            report.unlink()
            displayed=preview(current_verified,report)
            self.assertEqual(displayed.returncode,0,displayed.stderr)
            self.assertEqual(json.loads(displayed.stdout)["html_sha256"],digest(report))
            self.assertEqual(json.loads(displayed.stdout)["selected"],"current")
            html=report.read_text()
            for value in ("選取：目前版","合成資料・未發布","2030-01-01 至 2030-01-02","未知／未知",
                          "<td>合成活動第一版</td><td>合成活動第二版</td>",hashes[0],hashes[1],current_verified):
                self.assertIn(value,html)

            from html.parser import HTMLParser
            class OfflineMarkup(HTMLParser):
                def __init__(self,test):
                    super().__init__()
                    self.test=test
                    self.scripts=[]
                    self.script=False
                    self.policy=None

                def handle_starttag(self,tag,attrs):
                    self.test.assertNotIn(tag,{"link","iframe","form","img","object","embed","a","base"})
                    self.test.assertFalse(any(name.startswith("on") or name in {"src","href","srcset","action"}
                                              for name,_ in attrs))
                    values=dict(attrs)
                    if tag=="script":
                        self.test.assertFalse(attrs)
                        self.script=True
                        self.scripts.append("")
                    if tag=="meta" and values.get("http-equiv")=="Content-Security-Policy":
                        self.test.assertIsNone(self.policy)
                        self.test.assertFalse(self.scripts)
                        self.policy=values["content"]

                def handle_data(self,data):
                    if self.script:
                        self.scripts[-1]+=data

                def handle_endtag(self,tag):
                    if tag=="script":
                        self.script=False

            markup=OfflineMarkup(self)
            markup.feed(html)
            self.assertEqual(len(markup.scripts),1)
            script_pin=base64.b64encode(hashlib.sha256(markup.scripts[0].encode()).digest()).decode()
            self.assertEqual(set(markup.policy.split("; ")),{
                "default-src 'none'","connect-src 'none'","style-src 'unsafe-inline'",
                f"script-src 'sha256-{script_pin}'","form-action 'none'","base-uri 'none'"})
            self.assertIn('<div id="review-filters" class="filter-grid" hidden>',html)
            self.assertIn("<noscript>",html)
            self.assertIn('<p id="review-count" role="status" aria-atomic="true">顯示 2 / 2 筆候選版本',html)
            self.assertEqual(html.count('<article data-version='),2)
            self.assertIn('<article data-version="current" data-source="1" data-change="changed" data-event="1">',html)
            self.assertIn('<article data-version="prior" data-source="1" data-change="changed" data-event="1">',html)
            self.assertEqual(html.count("未知／未知"),2)
            self.assertEqual(html.count("待驗（HOLD）"),2)
            self.assertIn(f'<option value="1">{new["platform"]}</option>',html)

            # Run the exact controller emitted by the real CLI in a minimal DOM
            # model when Node is available; Android/native browser is separate.
            import shutil
            if node:=shutil.which("node"):
                model=r"""
                const assert = require("node:assert/strict"), vm = require("node:vm");
                const {script, entries} = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
                const el = () => ({
                  value: "", hidden: true, listeners: {}, focused: false,
                  addEventListener(name, fn) { this.listeners[name] = fn; },
                  focus() { this.focused = true; },
                });
                const ids = Object.fromEntries(["filters","query","version","source","change","reset","count","empty","delta","delta-empty"]
                  .map((key) => ["review-" + key, el()]));
                const [query, version, source, change, reset, count, empty, controls] =
                  ["query","version","source","change","reset","count","empty","filters"].map((key) => ids["review-" + key]);
                const rows = entries.map(([version, title, venue]) => ({
                  hidden: false, dataset: {version, source:"1", change:"changed", event:"1"},
                  querySelector(selector) {
                    assert.ok(["h3",".venue"].includes(selector));
                    return {textContent: selector === "h3" ? title : venue};
                  },
                }));
                const delta = [{hidden: false, dataset: {event:"1"}}];
                const document = {
                  getElementById: (key) => ids[key],
                  querySelectorAll: (selector) => {
                    if (selector === "#review-delta tbody > tr") return delta;
                    assert.equal(selector, "#review-cards > article");
                    return rows;
                  },
                };
                const window = el();
                vm.runInNewContext(script, {document, window}, {timeout: 1000});
                const expect = (visible) => {
                  assert.equal(rows.filter((row) => !row.hidden).map((row) => row.dataset.version).join(","), visible);
                  const length = visible ? visible.split(",").length : 0;
                  assert.equal(count.textContent, `顯示 ${length} / 2 筆候選版本`);
                  assert.equal(empty.hidden, length !== 0);
                  assert.equal(ids["review-delta"].hidden, length === 0);
                  assert.equal(ids["review-delta-empty"].hidden, length !== 0);
                  assert.equal(delta[0].hidden, length === 0);
                  if (!length) assert.equal(ids["review-delta-empty"].textContent, "沒有符合篩選的活動可比較。");
                };
                assert.equal(controls.hidden, false);
                expect("current,prior");
                change.value = "removed";
                change.listeners.change();
                expect("");
                change.value = "changed";
                change.listeners.change();
                expect("current,prior");
                query.value = "　" + entries[0][2] + "　　第二版　";
                query.listeners.input();
                expect("current");
                version.value = "prior";
                version.listeners.change();
                expect("");
                query.value = entries[1][2];
                query.listeners.input();
                expect("prior");
                source.value = "1";
                source.listeners.change();
                expect("prior");
                source.value = "unlisted";
                source.listeners.change();
                expect("");
                reset.listeners.click();
                expect("current,prior");
                assert.equal(query.focused, true);
                query.value = "找不到的詞";
                window.listeners.pageshow();
                expect("");
                """
                checked=subprocess.run([node,"-e",model],input=json.dumps({
                    "script":markup.scripts[0],
                    "entries":[(key,row["title"],row["location"]) for key,row in (("current",new),("prior",old))]
                }),capture_output=True,text=True,timeout=8)
                self.assertEqual(checked.returncode,0,checked.stderr)
            original_report=digest(report)
            self.assertEqual(preview(current_verified,report).returncode,2)
            self.assertEqual(digest(report),original_report)
            self.assertEqual(digest(verified),current_verified)

            # Rehash the ZIP *and* its internal receipt correctly. Changing
            # either independently sourced SQLite ID is still not allowed.
            with zipfile.ZipFile(output) as archived:
                infos=archived.infolist()
                original_members={info.filename:archived.read(info) for info in infos}
            attacks=(
                ("candidate-diff.json","previous_snapshot","1"*64),
                ("candidate-diff.json","current_snapshot","2"*64),
                ("candidate-receipt.json","source_manifest_sha256","3"*64),
            )
            for name,key,changed in attacks:
                with self.subTest(attack=key):
                    members=original_members.copy()
                    val=json.loads(members[name])
                    val[key]=changed
                    members[name]=src._mobile_export_json(val)
                    if name=="candidate-diff.json":
                        receipt=json.loads(members["candidate-receipt.json"])
                        receipt["files"][name]=hashlib.sha256(members[name]).hexdigest()
                        members["candidate-receipt.json"]=src._mobile_export_json(receipt)
                    with zipfile.ZipFile(broken,"w") as alternate:
                        for info in infos:
                            alternate.writestr(info,members[info.filename])
                    bad_pin=digest(broken)
                    # Historical V1 really does accept these coordinates when
                    # the user trusts a new outer pin; retain the earlier scope.
                    old_dest=work/key/"_isolated_review"/lkg.name
                    old_dest.parent.parent.mkdir()
                    legacy=src.select_mobile_lab_lkg(broken,bad_pin,old_dest,
                                                     old_dest.parent.parent,"current","EMPTY")
                    self.assertNotIn("source_snapshot_proof",legacy)
                    for action in ("prior","readback"):
                        refused=select(action,current_verified,broken,bad_pin,verified,proof_flags)
                        self.assertEqual(refused.returncode,2)
                        self.assertIn("MOBILE_LKG_SQLITE_PROJECTION_HOLD",refused.stderr)
                        self.assertEqual(digest(verified),current_verified)

            db_bytes=dbfile.read_bytes()
            try:
                dbfile.write_bytes(db_bytes+b"modified private DB")
                self.assertIn("CATALOG_PIN_HOLD",select("prior",current_verified,dest=verified,
                              proof_flags=proof_flags).stderr)
                self.assertEqual(digest(verified),current_verified)
            finally:
                dbfile.write_bytes(db_bytes)
            prior=select("prior",current_verified,dest=verified,proof_flags=proof_flags)
            self.assertEqual(prior.returncode,0,prior.stderr)
            prior_verified=digest(verified)
            self.assertNotEqual(current_verified,prior_verified)
            state=json.loads(verified.read_bytes())
            self.assertEqual(state["candidate_feed"],[old])
            self.assertEqual(state["snapshot_sha256"],hashes[0])
            self.assertEqual(state["source_snapshot_proof"],proven)
            self.assertEqual(state["release_state"],src.HOLD)
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",select("prior",current_verified,dest=verified,
                          proof_flags=proof_flags).stderr)
            observed=select("readback",prior_verified,dest=verified,proof_flags=proof_flags)
            self.assertEqual(observed.returncode,0,observed.stderr)
            self.assertEqual(json.loads(observed.stdout)["source_snapshot_proof"],proven)
            self.assertEqual(json.loads(observed.stdout)["selected"],"prior")
            self.assertIn("MOBILE_LKG_PREDECESSOR_HOLD",preview(current_verified,prior_report).stderr)
            displayed_prior=preview(prior_verified,prior_report)
            self.assertEqual(displayed_prior.returncode,0,displayed_prior.stderr)
            self.assertIn("選取：前版",prior_report.read_text())
            self.assertEqual(json.loads(displayed_prior.stdout)["selected"],"prior")
            self.assertEqual(digest(report),original_report)
            self.assertEqual(digest(lkg),rollback_state)
            self.assertEqual(digest(verified),prior_verified)
            self.assertEqual(digest(output),pin)
            self.assertEqual({p.name:digest(p) for p in backup.iterdir()},original)


class ArchivedCandidateQuality(unittest.TestCase):
    def carrier(self, *, drift=False, wrong_member_digest=False):
        import io
        import zipfile
        from scripts import p30_multisource_review_lkg as src

        def field(id_, role, reason="ARCHIVED_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE"):
            return {"event_id": id_, "role": role, "hold_reason": reason,
                    "decision": "REVIEW_ONLY_NOT_ACCEPTED", "value": "PRIVATE VALUE NOT FOR OUTPUT"}
        cases = [("event", str(i), i <= 2) for i in range(1, 19)]
        cases += [("program", str(i), i == 101) for i in range(101, 121)]
        cases += [("accupass", "opaque-7", False), ("kktix", "opaque-7", False)]
        rows = {}
        inventory = "2" * 64
        for namespace, id_, detail in cases:
            history = namespace in ("event", "program")
            key = ("tpac:" if history else "") + namespace + ":" + id_
            row = {"identity": key, "source_namespace": namespace, "event_id": id_,
                   "decision": "ISOLATED_REVIEW_CANDIDATE_ONLY", "source_current": False,
                   "fields": {}, "held_fields": {},
                   "detail_source_url": "https://example.invalid/sensitive?x=PRIVATE"}
            if history:
                row["tpac_archive_evidence"] = {"archive_detail_current": detail,
                                                 "inventory_sha256": inventory}
            else:
                row["source_evidence"] = {"list_url": "https://example.invalid/sensitive"}
            if detail:
                row["fields"]["title"] = field(id_, "EVENT_TITLE")
                row["held_fields"]["venue"] = {"event_id": id_, "value": None,
                    "role": "UNKNOWN", "decision": "HOLD",
                    "hold_reason": "ARCHIVED_FIELD_SEMANTICS_NOT_VERIFIED"}
            if detail and namespace == "event":
                row["fields"]["activity_period"] = field(
                    "other" if drift and id_ == "1" else id_, "EXHIBITION_PERIOD" if id_ == "1"
                    else "ACTIVITY_PERIOD")
            rows[key] = row
        snapshot = json.dumps({"kind": "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1",
                               "release_state": src.HOLD, "accepted_fields": 0, "published": 0,
                               "candidates": rows}).encode()
        receipt = json.dumps({"kind": "TPAC_REAL_ARCHIVE_SHARED_CANDIDATE_CAS_V1",
                              "shared_candidate_sha256": hashlib.sha256(snapshot).hexdigest(),
                              "release_state": src.HOLD, "new_official_http": 0, "accepted_fields": 0,
                              "published": 0, "tpac_identities": 38, "tpac_archived_detail_review": 3,
                              "tpac_pending_or_held": 35, "synthetic_other_provider_siblings": 2,
                              "source_archive_inventory_sha256": inventory}).encode()
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(src._QUALITY_SNAPSHOT, snapshot)
            archive.writestr(src._QUALITY_RECEIPT, receipt)
            archive.writestr("SHA256SUMS.txt", "".join(
                (("0" * 64 if wrong_member_digest and name == src._QUALITY_SNAPSHOT
                  else hashlib.sha256(raw).hexdigest()) + "  ./" + name + "\n")
                for name, raw in ((src._QUALITY_SNAPSHOT, snapshot), (src._QUALITY_RECEIPT, receipt))))
        return body.getvalue()

    def test_derived_report_preserves_review_roles_without_copying_private_values(self):
        from scripts import p30_multisource_review_lkg as src
        raw = self.carrier()
        digest = hashlib.sha256(raw).hexdigest()
        with patch.object(src, "_QUALITY_CARRIER_SHA256", digest):
            report = src._quality_report_from_archive(raw, digest)
        historical = report["groups"]["historical_tpac"]
        self.assertEqual((historical["rows"], historical["archived_detail_review"]), (38, 3))
        self.assertEqual(historical["field_coverage"]["activity_period"],
                         {"NOT_RECORDED": 36, "REVIEW_ONLY_NOT_ACCEPTED": 2})
        row = next(r for r in historical["items"] if r["identity"] == "tpac:event:1")
        self.assertEqual(row["fields"]["activity_period"]["role"], "EXHIBITION_PERIOD")
        self.assertEqual(row["fields"]["show_start"]["state"], "NOT_RECORDED")
        self.assertEqual(row["fields"]["venue"]["reason"], "ARCHIVED_FIELD_SEMANTICS_NOT_VERIFIED")
        self.assertEqual(report["groups"]["synthetic_controls"]["rows"], 2)
        self.assertEqual(report["same_opaque_id_observations"], [
            {"identities": ["accupass:opaque-7", "kktix:opaque-7"],
             "decision": "IDENTITY_NOT_CORROBORATED_DO_NOT_MERGE"}])
        self.assertEqual((report["accepted_fields"], report["cross_source_matches"]), (0, 0))
        self.assertNotIn("example.invalid", json.dumps(report))
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_exact_member_digest_and_field_identity_fail_closed(self):
        from scripts import p30_multisource_review_lkg as src
        for raw, reason in (
            (self.carrier(drift=True), "QUALITY_ARCHIVE_FIELD_IDENTITY_HOLD"),
            (self.carrier(wrong_member_digest=True), "QUALITY_MEMBER_DIGEST_HOLD"),
        ):
            digest = hashlib.sha256(raw).hexdigest()
            with patch.object(src, "_QUALITY_CARRIER_SHA256", digest):
                with self.assertRaisesRegex(ValueError, reason):
                    src._quality_report_from_archive(raw, digest)
        raw = self.carrier()
        with self.assertRaisesRegex(ValueError, "QUALITY_ARCHIVE_SHA_HOLD"):
            src._quality_report_from_archive(raw, hashlib.sha256(raw).hexdigest())

    def test_only_private_no_clobber_report_and_carrier_preserved(self):
        from scripts import p30_multisource_review_lkg as src
        raw = self.carrier()
        digest = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            carrier = root/"authorized.zip"
            carrier.write_bytes(raw)
            output = root/"_isolated_review"/"quality.json"
            with patch.object(src, "_QUALITY_CARRIER_SHA256", digest):
                result = src.write_archived_candidate_quality(carrier, digest, output, root)
                self.assertEqual(result["historical_rows"], 38)
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                prior = output.read_bytes()
                with self.assertRaises(FileExistsError):
                    src.write_archived_candidate_quality(carrier, digest, output, root)
                with self.assertRaisesRegex(ValueError, "QUALITY_OUTPUT_BOUNDARY_HOLD"):
                    src.write_archived_candidate_quality(carrier, digest, root/"data.json", root)
                self.assertEqual(output.read_bytes(), prior)
                self.assertEqual(carrier.read_bytes(), raw)


class MobileCity121340OriginalCliTest(unittest.TestCase):
    def test_independently_pinned_city_import_reports_raw_field_quality_without_changing_catalog(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            private=root/"private"
            private.mkdir(mode=0o700)
            original,manifest=(private/name for name in ("source.json","manifest.json"))
            target=root/"_isolated_review/.eventradar-v3-candidate/catalog.db"
            good={"DataSN":"CITY-QUALITY1","title":"合成活動不出現在收據","地點":"合成場館",
                  "活動開始時間":"2026-12-01","活動結束時間":"2026-12-31"}
            raw=json.dumps([good,{**good,"DataSN":"BAD-TITLE","title":None},
                {**good,"DataSN":"BAD-PLACE","地點":None},
                {**good,"DataSN":"EXPIRED-PREV","活動結束時間":"2026-12-14"},
                {**good,"DataSN":"AMBIGUOUS-PREV"},
                {**good,"DataSN":"AMBIGUOUS-PREV","title":"另一個只供隔離測試的名字"},
                dict(good),None],ensure_ascii=False).encode()
            raw_pin=hashlib.sha256(raw).hexdigest()
            moment="2026-12-15T09:00:00Z"
            manifest_raw=json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                list_file=original.name,list_sha256=raw_pin,observed_at=moment,as_of=moment)).encode()
            for path,body in ((original,raw),(manifest,manifest_raw)):
                path.write_bytes(body)
                path.chmod(0o600)
            manifest_pin=hashlib.sha256(manifest_raw).hexdigest()
            binding=("--mobile-city121340-manifest-sha256",manifest_pin)
            direct=("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                    "--input",str(manifest),"--output",str(target))

            def cli(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",*args],
                    cwd=root,capture_output=True,text=True,env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)

            def db_state():
                with closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                    return (db.execute("SELECT * FROM candidate_head").fetchall(),
                            db.execute("SELECT * FROM snapshot").fetchall(),
                            db.execute("SELECT * FROM snapshot_diff").fetchall())

            run=cli(*direct,*binding)
            self.assertEqual(run.returncode,0,run.stderr)
            result=json.loads(run.stdout)
            revision=result["revision_sha256"]
            expected_counts={"input_rows":8,"id_present":7,"title_present":6,"location_present":6,
                "period_present":7,"required_fields_complete":5,"invalid_rows":3,"expired_rows":1,
                "ambiguous_ids":1,"duplicate_identical_rows":1,"candidate_rows":1,
                "price_verified":0,"showtimes_verified":0}
            quality=result["source_field_quality"]
            self.assertEqual(quality,{"scope":"REQUEST_LOCAL_NOT_STORED_AS_RECEIPT",
                "source_id":"TAIPEI121340","list_sha256":raw_pin,
                "source_snapshot_sha256":quality["source_snapshot_sha256"],"counts":expected_counts})
            self.assertEqual(result["coverage"]["input_rows"],1)
            self.assertEqual((result["production_authority"],result["independently_accepted_fields"],
                              result["native_get"],result["published_delta"]),(False,0,0,0))
            for forbidden in (good["title"],good["DataSN"],good["地點"],str(original)):
                self.assertNotIn(forbidden,run.stdout)
            before=db_state()
            payload=json.loads(before[1][0][3])
            self.assertEqual(quality["source_snapshot_sha256"],payload["inputs"][0]["snapshot_sha256"])
            self.assertNotIn("source_field_quality",payload)

            # Only this verified reparse can freshly report the same raw counts.
            replay=cli(*direct,*binding,"--previous-sha256",revision)
            self.assertEqual(replay.returncode,0,replay.stderr)
            body=json.loads(replay.stdout)
            self.assertEqual(body["decision"],"MOBILE_LIST_ONLY_CANDIDATE_READBACK")
            self.assertEqual(body["source_field_quality"],quality)
            for result_without_input_binding in (
                cli(*direct,"--previous-sha256",revision),
                cli("--open-data-mobile-catalog-readback","--input",str(target),"--previous-sha256",revision)):
                self.assertEqual(result_without_input_binding.returncode,0,result_without_input_binding.stderr)
                unbound=json.loads(result_without_input_binding.stdout)
                self.assertEqual(unbound["revision_sha256"],revision)
                self.assertNotIn("source_field_quality",unbound)
            denied=cli(*direct,binding[0],"0"*64,"--previous-sha256",revision)
            self.assertEqual((denied.returncode,denied.stdout,denied.stderr.strip()),
                             (2,"","MOBILE_CITY_INDEPENDENT_MANIFEST_PIN_HOLD"))
            self.assertEqual(db_state(),before)
            self.assertEqual(original.read_bytes(),raw)
            self.assertEqual(manifest.read_bytes(),manifest_raw)

    def test_direct_city_import_can_require_independently_retained_manifest_bytes(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            private=root/"private"
            private.mkdir(mode=0o700)
            original=private/"source.json"
            manifest=private/"manifest.json"
            isolated=root/"_isolated_review"
            target=isolated/".eventradar-v3-candidate/catalog.db"
            raw=json.dumps([{"DataSN":"CITY123","title":"合成測試活動","地點":"合成場館",
                "活動開始時間":"2026-12-01","活動結束時間":"2026-12-31"}],
                ensure_ascii=False).encode()
            raw_pin=hashlib.sha256(raw).hexdigest()
            original.write_bytes(raw)
            original.chmod(0o600)

            def stage(observed, as_of=None, *, raw_hash=raw_pin):
                body=(json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                    list_file=original.name,list_sha256=raw_hash,observed_at=observed,
                    as_of=as_of or observed),sort_keys=True)+"\n").encode()
                manifest.write_bytes(body)
                manifest.chmod(0o600)
                return hashlib.sha256(body).hexdigest()

            def run(*args, city=True):
                flags=["--open-data-review-board","--mobile-catalog",
                       "--mobile-city121340-original" if city else "--mobile-culture151940-original",
                       "--input",str(manifest),"--output",str(target)]
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                    *flags,*args],cwd=root,capture_output=True,text=True,
                    env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)

            def stored():
                with closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                    return (db.execute("SELECT * FROM candidate_head").fetchall(),
                            db.execute("SELECT * FROM snapshot ORDER BY rowid").fetchall(),
                            db.execute("SELECT * FROM snapshot_diff").fetchall())

            option="--mobile-city121340-manifest-sha256"
            reason="MOBILE_CITY_INDEPENDENT_MANIFEST_PIN_HOLD"
            original_pin=stage("2026-12-15T09:00:00Z")
            stale_pin=stage("2026-12-12T09:00:00Z","2026-12-15T09:00:00Z")
            for pin in (original_pin,"not-a-digest"):
                denied=run(option,pin)
                self.assertEqual((denied.returncode,denied.stdout,denied.stderr.strip()),(2,"",reason))
                self.assertFalse(isolated.exists())
            wrong_scope=run(option,stale_pin,city=False)
            self.assertEqual(wrong_scope.returncode,2)
            self.assertIn("requires --mobile-city121340-original",wrong_scope.stderr)
            self.assertFalse(isolated.exists())

            fresh_pin=stage("2026-12-15T09:00:00Z")
            self.assertEqual(fresh_pin,original_pin)
            first=run(option,fresh_pin)
            self.assertEqual(first.returncode,0,first.stderr)
            initial=json.loads(first.stdout)
            self.assertEqual(initial["independent_manifest_sha256"],fresh_pin)
            self.assertEqual(initial["input_authority"],"PRESERVED_FILES_UNATTESTED_ACQUISITION")
            self.assertEqual((initial["production_authority"],initial["native_get"],
                              initial["source_claims"],initial["published_delta"]),(False,0,0,0))
            prior=initial["revision_sha256"]
            before=stored()
            self.assertEqual((len(before[1]),len(before[2])),(1,0))

            # A later evaluation alone does not make the retained original fresh.
            stale_pin=stage("2026-12-15T09:00:00Z","2026-12-18T09:00:00Z")
            stale=run(option,stale_pin,"--previous-sha256",prior)
            self.assertEqual((stale.returncode,stale.stderr.strip()),
                             (2,"CITY121340_MANIFEST_CLOCK_OR_SIZE_HOLD"))
            self.assertEqual(stored(),before)
            edited=stage("2026-12-18T09:00:00Z")
            denied=run(option,stale_pin,"--previous-sha256",prior)
            self.assertEqual((denied.returncode,denied.stdout,denied.stderr.strip()),(2,"",reason))
            self.assertEqual(stored(),before)

            # Even matching the manifest does not allow replacing the raw bytes.
            original.write_bytes(raw+b" ")
            denied=run(option,edited,"--previous-sha256",prior)
            self.assertEqual((denied.returncode,denied.stderr.strip()),(2,"TOURISM_ORIGINAL_SHA_HOLD"))
            self.assertEqual(stored(),before)
            original.write_bytes(raw)
            append=run(option,edited,"--previous-sha256",prior)
            self.assertEqual(append.returncode,0,append.stderr)
            result=json.loads(append.stdout)
            self.assertEqual(result["independent_manifest_sha256"],edited)
            self.assertEqual(result["previous_revision_sha256"],prior)
            self.assertEqual((len(stored()[1]),len(stored()[2])),(2,1))
            self.assertEqual(stored()[1][0],before[1][0])
            self.assertEqual(original.read_bytes(),raw)
            self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),edited)

    def test_existing_city_catalog_can_advance_when_every_prior_event_has_ended(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            private=root/"private"
            private.mkdir(mode=0o700)
            original=private/"source.json"
            manifest=private/"manifest.json"
            target=root/"_isolated_review/.eventradar-v3-candidate/catalog.db"
            standalone=root/"_isolated_review/standalone.json"
            fixed={"title":"合成測試活動","地點":"合成場館"}
            timestamp=dict(fixed,DataSN="EXACT",**{
                "活動開始時間":"2026-12-18T18:30:00+08:00","活動結束時間":"2026-12-18T23:59:58+08:00"})
            calendar=dict(fixed,DataSN="CALENDAR",**{
                "活動開始時間":"2026-12-17","活動結束時間":"2026-12-18"})
            def stage(rows,as_of,*,bad_pin=False):
                raw=json.dumps(rows,ensure_ascii=False).encode()
                original.write_bytes(raw)
                original.chmod(0o600)
                manifest.write_text(json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                    list_file=original.name,list_sha256="0"*64 if bad_pin else hashlib.sha256(raw).hexdigest(),
                    observed_at=as_of,as_of=as_of)))
                manifest.chmod(0o600)
                return raw
            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                      env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)
            flags=("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                   "--input",manifest,"--output",target)
            def stored():
                with closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                    return (db.execute("SELECT * FROM candidate_head").fetchall(),
                            db.execute("SELECT * FROM snapshot ORDER BY rowid").fetchall(),
                            db.execute("SELECT * FROM snapshot_diff").fetchall())
            def holds(reason=None):
                fail=run(*flags,"--previous-sha256",prior)
                self.assertEqual((fail.returncode,fail.stdout),(2,""),fail.stderr)
                if reason:
                    self.assertEqual(fail.stderr.strip(),reason)
                self.assertEqual(stored(),before)
            stage([timestamp,calendar],"2026-12-18T15:59:57Z")
            first=run(*flags)
            self.assertEqual(first.returncode,0,first.stderr)
            prior=json.loads(first.stdout)["revision_sha256"]
            before=stored()
            self.assertEqual(len(before[1]),1)
            self.assertEqual(len(json.loads(before[1][0][3])["cards"]),2)

            # Both replacement rows claim expiry, but the pinned past date-only
            # event still has one second left in Taiwan. No premature retirement.
            shortened=dict(calendar,**{"活動結束時間":"2026-12-17"})
            stage([timestamp,shortened],"2026-12-18T15:59:59Z")
            holds("OD_DIFF_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD")
            now="2026-12-18T16:00:00Z"
            for unproven in ([],[timestamp,dict(calendar,title="")],
                             [timestamp,calendar,dict(calendar,title="衝突")],
                             [timestamp,calendar,calendar]):
                stage(unproven,now)
                holds("CITY121340_UNVERIFIED_JSON_ENVELOPE_OR_ROW_CAP_HOLD" if not unproven
                      else "CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD")
            stage([timestamp,calendar],now,bad_pin=True)
            holds("TOURISM_ORIGINAL_SHA_HOLD")

            original_bytes=stage([timestamp,calendar],now)
            raw_snapshot=run("--taipei-121340","--open-data-list-only",
                             "--input",manifest,"--output",standalone)
            self.assertEqual(raw_snapshot.returncode,1,raw_snapshot.stderr)
            self.assertIn("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD",raw_snapshot.stderr)
            self.assertFalse(standalone.exists())
            fresh_path=root/"other"
            fresh_path.mkdir()
            fresh=subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                    "--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                    "--input",str(manifest),"--output",
                    str(fresh_path/"_isolated_review/.eventradar-v3-candidate/catalog.db")],
                    cwd=fresh_path,capture_output=True,text=True,
                    env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)
            self.assertEqual(fresh.returncode,2,fresh.stdout)
            self.assertIn("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD",fresh.stderr)

            accepted=run(*flags,"--previous-sha256",prior)
            self.assertEqual(accepted.returncode,0,accepted.stderr)
            record=json.loads(accepted.stdout)
            head=record["revision_sha256"]
            self.assertNotEqual(head,prior)
            self.assertEqual(record["previous_revision_sha256"],prior)
            self.assertEqual(record["coverage"],{"sources":1,"input_rows":2,"expired_rows":2,
                "display_cards":0,"retained_source_rows":0,"possible_duplicate_groups":0})
            self.assertEqual((record["native_get"],record["published_delta"]),(0,0))
            after=stored()
            self.assertEqual((len(after[1]),len(after[2])),(2,1))
            self.assertEqual(after[1][0],before[1][0])
            self.assertEqual(json.loads(after[1][1][3])["cards"],[])
            change=json.loads(after[2][0][3])
            self.assertEqual(change["lkg_action"],"RETAIN_PINNED_PRIOR")
            self.assertEqual(change["counts"]["expired"],2)
            self.assertEqual(change["counts"]["not_observed"],0)
            self.assertEqual({row["state"] for row in change["changes"]},{"EXPIRED_BY_PRIOR_PERIOD"})
            result=run("--open-data-mobile-catalog-readback","--input",target,"--previous-sha256",head,
                       "--mobile-catalog-proof-revision-sha256",prior)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(stored(),after)
            self.assertEqual(original.read_bytes(),original_bytes)

    def test_mobile_candidate_v202_append_uncertainty_receipt_requires_exact_readback(self):
        import contextlib
        import os
        import sqlite3
        import subprocess
        import sys

        repo=Path(__file__).resolve().parents[2]
        fault_script=r"""
import sqlite3,sys
from unittest.mock import patch
from scripts import p30_multisource_review_lkg as source
fault=sys.argv.pop(1)
connect=sqlite3.connect
class CandidateConnection:
    def __init__(self,db): self.db=db
    def __getattr__(self,key): return getattr(self.db,key)
    def execute(self,sql,*args):
        if fault=="dml" and sql.startswith("INSERT INTO snapshot_diff"):
            raise sqlite3.OperationalError("PRIVATE-DML")
        return self.db.execute(sql,*args)
    def commit(self):
        if fault=="pre_commit": raise sqlite3.OperationalError("PRIVATE-BEFORE-COMMIT")
        self.db.commit()
        if fault=="post_commit": raise sqlite3.OperationalError("PRIVATE-AFTER-COMMIT")
    def rollback(self):
        self.db.rollback()
        if fault=="post_commit": raise sqlite3.OperationalError("PRIVATE-ROLLBACK")
    def close(self):
        self.db.close()
        if fault in ("post_commit","post_close"): raise sqlite3.OperationalError("PRIVATE-CLOSE")
with patch.object(source.sqlite3,"connect",side_effect=lambda *a,**kw: CandidateConnection(connect(*a,**kw))):
    sys.exit(int(source.main() or 0))
"""
        with tempfile.TemporaryDirectory() as d:
            def revise(fault=None):
                root=Path(d)/(fault or "control")
                private=root/"private"
                private.mkdir(mode=0o700,parents=True)
                original=private/"source.json"
                manifest=private/"manifest.json"
                target=root/"_isolated_review/.eventradar-v3-candidate/catalog.db"
                def stage(hour):
                    raw=json.dumps([{"DataSN":"LOCAL-APPEND","title":f"候選合成展{hour}","地點":"場館",
                                     "活動開始時間":"2026-12-18","活動結束時間":"2026-12-19"}],
                                   ensure_ascii=False).encode()
                    original.write_bytes(raw)
                    original.chmod(0o600)
                    observed=f"2026-12-15T0{hour}:00:00Z"
                    manifest.write_text(json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                        list_file=original.name,list_sha256=hashlib.sha256(raw).hexdigest(),
                        observed_at=observed,as_of=observed)))
                    manifest.chmod(0o600)
                def run(*args):
                    return subprocess.run([sys.executable,"-B",*args],cwd=root,capture_output=True,text=True,
                        env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)
                module=("-m","scripts.p30_multisource_review_lkg")
                flags=("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                       "--input",str(manifest),"--output",str(target))
                stage(1)
                prior=run(*module,*flags)
                self.assertEqual(prior.returncode,0,prior.stderr)
                previous=json.loads(prior.stdout)["revision_sha256"]
                stage(2)
                stale=run(*module,*flags,"--previous-sha256","0"*64)
                self.assertEqual((stale.returncode,stale.stdout,stale.stderr.strip()),
                                 (2,"","MOBILE_CANDIDATE_PRIOR_PIN_HOLD"))
                actual=run(*(("-c",fault_script,fault) if fault else module),*flags,"--previous-sha256",previous)
                if not fault:
                    self.assertEqual(actual.returncode,0,actual.stderr)
                    return previous,json.loads(actual.stdout)["revision_sha256"]
                self.assertEqual((actual.returncode,actual.stdout),(2,""),actual.stderr)
                if fault=="dml":
                    self.assertEqual(actual.stderr.strip(),"MOBILE_CANDIDATE_INPUT_OR_OUTPUT_HOLD")
                else:
                    self.assertEqual(json.loads(actual.stderr),{
                        "decision":"MOBILE_CANDIDATE_IMPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED",
                        "expected_revision_sha256":expected,"next_action":"READBACK_ONLY_DO_NOT_REPLAY",
                        "production_authority":False,"pilot":"NOT_ACTIVE","publisher":"DISABLED",
                    })
                self.assertEqual(previous,control_prior)
                stored=fault in ("post_commit","post_close")
                def readback(pin):
                    return run(*module,"--open-data-mobile-catalog-readback","--input",str(target),
                               "--previous-sha256",pin)
                refused=readback(previous if stored else expected)
                self.assertEqual(refused.returncode,2,refused.stdout)
                self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",refused.stderr)
                retained=expected if stored else previous
                good=readback(retained)
                self.assertEqual(good.returncode,0,good.stderr)
                self.assertEqual(json.loads(good.stdout)["revision_sha256"],retained)
                with contextlib.closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone(),(202,))
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                    self.assertEqual(db.execute("SELECT count(*) FROM snapshot").fetchone(),(2 if stored else 1,))
                    self.assertEqual(db.execute("SELECT count(*) FROM snapshot_diff").fetchone(),(1 if stored else 0,))
            control_prior,expected=revise()
            for fault in ("dml","pre_commit","post_commit","post_close"):
                with self.subTest(fault=fault):
                    revise(fault)

    def test_first_catalog_install_reports_readback_pin_only_after_no_clobber_link(self):
        import os
        import subprocess
        import sys

        repo=Path(__file__).resolve().parents[2]
        fault_script=r"""
import errno, os, stat, sys
from pathlib import Path
from unittest.mock import patch
from scripts import p30_multisource_review_lkg as src
fault=sys.argv.pop(1)
target=Path(sys.argv[-1]).absolute()
if fault=="before_link":
    real=os.link
    def fail_link(old,new,*args,**kwargs):
        if Path(new)==target:
            assert Path(old).is_file() and not target.exists()
            raise OSError(errno.EIO,"PRIVATE-PRELINK-DETAIL")
        return real(old,new,*args,**kwargs)
    obj,method,wrapper=os,"link",fail_link
elif fault=="racing_link":
    real=os.link
    def race_link(old,new,*args,**kwargs):
        if Path(new)==target:
            with target.open("xb") as winner:
                winner.write(b"COMPETING_INSTALL_BYTES")
        return real(old,new,*args,**kwargs)
    obj,method,wrapper=os,"link",race_link
else:
    real=os.fsync
    def fail_sync(fd):
        st=os.fstat(fd)
        if fault=="before_link_file_sync" and stat.S_ISREG(st.st_mode):
            assert not target.exists()
            raise OSError(errno.EIO,"PRIVATE-PRELINK-SYNC-DETAIL")
        if fault=="after_link" and stat.S_ISDIR(st.st_mode):
            expected=target.parent.stat()
            if (st.st_dev,st.st_ino)==(expected.st_dev,expected.st_ino):
                assert target.is_file() and target.stat().st_nlink==1
                raise OSError(errno.EIO,"PRIVATE-POSTLINK-SYNC-DETAIL")
        return real(fd)
    obj,method,wrapper=os,"fsync",fail_sync
with patch.object(obj,method,side_effect=wrapper):
    sys.exit(int(src.main() or 0))
"""
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            private=root/"private"
            private.mkdir(mode=0o700)
            database=root/"_isolated_review/.eventradar-v3-candidate/catalog.db"
            original=private/"source.json"
            manifest=private/"manifest.json"
            raw=json.dumps([{"DataSN":"LOCAL-1","title":"入庫驗收活動","地點":"驗收場館",
                             "活動開始時間":"2026-12-18","活動結束時間":"2026-12-19"}],
                           ensure_ascii=False).encode()
            original.write_bytes(raw)
            original.chmod(0o600)
            manifest.write_text(json.dumps(dict(
                catalogue="https://data.gov.tw/dataset/121340",list_file=original.name,
                list_sha256=hashlib.sha256(raw).hexdigest(),
                observed_at="2026-12-15T01:00:00Z",as_of="2026-12-15T02:00:00Z")))
            manifest.chmod(0o600)
            flags=("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                   "--input",str(manifest),"--output",str(database))
            def run(*args):
                return subprocess.run([sys.executable,"-B",*args],cwd=root,capture_output=True,
                                      text=True,env={**os.environ,"PYTHONPATH":str(repo)},timeout=10)
            for fault in ("before_link","before_link_file_sync","racing_link"):
                refused=run("-c",fault_script,fault,*flags)
                self.assertEqual((refused.returncode,refused.stdout),(2,""),refused.stderr)
                self.assertEqual(refused.stderr.strip(),"MOBILE_CANDIDATE_INPUT_OR_OUTPUT_HOLD")
                if fault=="racing_link":
                    self.assertEqual(database.read_bytes(),b"COMPETING_INSTALL_BYTES")
                    database.unlink()  # synthetic competing file only
                self.assertFalse(database.exists())
                self.assertFalse(list(database.parent.glob(".candidate-catalog-*")))
            uncertain=run("-c",fault_script,"after_link",*flags)
            self.assertEqual((uncertain.returncode,uncertain.stdout),(2,""),uncertain.stderr)
            self.assertTrue(database.is_file())
            self.assertFalse(list(database.parent.glob(".candidate-catalog-*")))
            self.assertNotIn("PRIVATE-",uncertain.stderr)
            receipt=json.loads(uncertain.stderr)
            pin=receipt["expected_revision_sha256"]
            self.assertRegex(pin,r"^[0-9a-f]{64}$")
            self.assertEqual(receipt,{
                "decision":"MOBILE_CANDIDATE_BOOTSTRAP_COMMIT_UNCERTAIN_READBACK_REQUIRED",
                "expected_revision_sha256":pin,"next_action":"READBACK_ONLY_DO_NOT_REPLAY",
                "production_authority":False,"pilot":"NOT_ACTIVE","publisher":"DISABLED",
            })
            observed=run("-m","scripts.p30_multisource_review_lkg",
                         "--open-data-mobile-catalog-readback","--input",str(database),
                         "--previous-sha256",pin)
            self.assertEqual(observed.returncode,0,observed.stderr)
            self.assertEqual(json.loads(observed.stdout)["revision_sha256"],pin)
            mismatch=run("-m","scripts.p30_multisource_review_lkg",
                         "--open-data-mobile-catalog-readback","--input",str(database),
                         "--previous-sha256","0"*64)
            self.assertEqual(mismatch.returncode,2,mismatch.stdout)
            self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",mismatch.stderr)
            retry=run("-m","scripts.p30_multisource_review_lkg",*flags)
            self.assertEqual(retry.returncode,2,retry.stdout)
            self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",retry.stderr)
            verify=run("-m","scripts.p30_multisource_review_lkg",
                       "--open-data-mobile-catalog-readback","--input",str(database),
                       "--previous-sha256",pin)
            self.assertEqual(verify.stdout,observed.stdout)
            self.assertEqual(original.read_bytes(),raw)

    def test_private_original_ingests_without_intermediate_and_replays_legacy_projection(self):
        import os
        import sqlite3
        import subprocess
        import sys

        repo = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "private"
            private.mkdir(mode=0o700)
            isolated = root / "_isolated_review"
            isolated.mkdir(mode=0o700)
            db = isolated / ".eventradar-v3-candidate/catalog.db"
            original = private / "source.json"
            manifest_path = private / "input.json"
            raw = json.dumps([{
                "DataSN": "SYNTHETIC-LOCAL-001", "title": "Synthetic event", "地點": "Synthetic hall",
                "活動開始時間": "2026-12-18", "活動結束時間": "2026-12-19",
                "raw_only": "SYNTHETIC-NOT-FOR-CATALOG"
            }], ensure_ascii=False).encode()
            original.write_bytes(raw)
            original.chmod(0o600)
            manifest = dict(catalogue="https://data.gov.tw/dataset/121340", list_file=original.name,
                            list_sha256=hashlib.sha256(raw).hexdigest(),
                            observed_at="2026-12-15T01:00:00Z", as_of="2026-12-15T02:00:00Z")
            manifest_path.write_text(json.dumps(manifest))
            manifest_path.chmod(0o600)

            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                      env={**os.environ,"PYTHONPATH":str(repo)})
            flags = ("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                     "--input",manifest_path,"--output",db)
            original.chmod(0o644)
            invalid = run(*flags)
            self.assertEqual(invalid.returncode,2,invalid.stdout)
            self.assertFalse(db.exists())
            original.chmod(0o600)
            first = run(*flags)
            self.assertEqual(first.returncode,0,first.stderr)
            first_doc = json.loads(first.stdout)
            self.assertEqual(first_doc["native_get"],0)
            self.assertFalse(list(isolated.glob("*.json")))
            with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as sql:
                (stored,) = sql.execute("SELECT payload FROM snapshot").fetchone()
                self.assertNotIn(b"SYNTHETIC-NOT-FOR-CATALOG",stored)
                card = json.loads(stored)["cards"][0]
                self.assertEqual(card["title"],"Synthetic event")

            snap = isolated / "legacy.json"
            legacy = run("--taipei-121340","--open-data-list-only","--input",manifest_path,
                         "--output",snap)
            self.assertEqual(legacy.returncode,0,legacy.stderr)
            board_manifest = private / "board.json"
            snap_hash = hashlib.sha256(snap.read_bytes()).hexdigest()
            board_manifest.write_text(json.dumps({"as_of":manifest["as_of"],
                                      "snapshots":[{"file":snap.name,"sha256":snap_hash}]}))
            pin = first_doc["revision_sha256"]
            replay = run("--open-data-review-board","--mobile-catalog","--input",board_manifest,
                         "--output",db,"--previous-sha256",pin)
            self.assertEqual(replay.returncode,0,replay.stderr)
            replay_doc = json.loads(replay.stdout)
            self.assertEqual(replay_doc["revision_sha256"],pin)
            self.assertEqual(replay_doc["candidate_sha256"],first_doc["candidate_sha256"])
            self.assertEqual(replay_doc["decision"],"MOBILE_LIST_ONLY_CANDIDATE_READBACK")
            manifest["list_sha256"] = "0"*64
            manifest_path.write_text(json.dumps(manifest))
            bad = run(*flags,"--previous-sha256",pin)
            self.assertEqual(bad.returncode,2,bad.stdout)
            self.assertIn("TOURISM_ORIGINAL_SHA_HOLD",bad.stderr)
            self.assertEqual(original.read_bytes(),raw)
            with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as sql:
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(1,))


    def test_required_visible_title_and_venue_before_list_or_sqlite_lkg(self):
        import os
        import sqlite3
        import subprocess
        import sys

        repo = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "private"
            private.mkdir(mode=0o700)
            isolated = root / "_isolated_review"
            isolated.mkdir(mode=0o700)
            db = isolated / ".eventradar-v3-candidate/catalog.db"
            original = private / "source.json"
            manifest = private / "manifest.json"
            output = isolated / "city.json"
            visible_title = "台北 Cafe\u0301 👩\u200d🎨"
            visible_venue = "★"
            base = {"DataSN":"LOCAL-1","title":visible_title,"地點":visible_venue,
                    "活動開始時間":"2026-12-18","活動結束時間":"2026-12-19"}
            invalid = [dict(base, DataSN="BLANK-TITLE", title="\u200b\u2060\ufeff"),
                       dict(base, DataSN="BLANK-VENUE", **{"地點":"\u0301\ufe0f\u2800"}),
                       dict(base, DataSN="BLANK-GROUP", title="\u115f\u1160\u3164\uffa0")]
            conflict = dict(base, DataSN="CONFLICT", title="有內容的活動")
            conflict_bad = dict(conflict, title="\ufe0f\u200d")

            def stage(rows, hour):
                raw = json.dumps(rows,ensure_ascii=False).encode()
                original.write_bytes(raw)
                original.chmod(0o600)
                manifest.write_text(json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                    list_file=original.name,list_sha256=hashlib.sha256(raw).hexdigest(),
                    observed_at=f"2026-12-15T{hour:02}:00:00Z",
                    as_of=f"2026-12-15T{hour:02}:30:00Z")))
                manifest.chmod(0o600)
            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                      env={**os.environ,"PYTHONPATH":str(repo)})
            def install(*args):
                return run("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                           "--input",manifest,"--output",db,*args)
            def snapshot(*args):
                return run("--taipei-121340","--open-data-list-only","--input",manifest,"--output",output,*args)

            stage([invalid[0],conflict,base,invalid[1],conflict_bad,invalid[2]],1)
            stored = install()
            self.assertEqual(stored.returncode,0,stored.stderr)
            first = json.loads(stored.stdout)
            self.assertEqual(first["coverage"]["retained_source_rows"],1)
            self.assertEqual((first["native_get"],first["published_delta"]),(0,0))
            resolved = snapshot()
            self.assertEqual(resolved.returncode,0,resolved.stderr)
            original_snapshot = output.read_bytes()
            (row,) = json.loads(original_snapshot)["review_rows"]
            self.assertEqual(row["_candidate"]["source_event_id"],"LOCAL-1")
            self.assertEqual((row["title"],row["location"]),("台北 Café 👩\u200d🎨","★"))
            self.assertEqual(row["_candidate"]["detail_decision"],"HOLD")
            self.assertEqual(row["_candidate"]["field_evidence"]["Price"],"UNKNOWN")
            self.assertEqual(row["_candidate"]["field_evidence"]["Showtimes"],"UNKNOWN")

            stage(list(reversed(invalid)),2)
            pin = first["revision_sha256"]
            rejected = install("--previous-sha256",pin)
            self.assertEqual(rejected.returncode,2,rejected.stderr)
            self.assertIn("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD",rejected.stderr)
            rejected_snapshot = snapshot("--previous-sha256",hashlib.sha256(original_snapshot).hexdigest())
            self.assertEqual(rejected_snapshot.returncode,1,rejected_snapshot.stderr)
            self.assertIn("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD",rejected_snapshot.stderr)
            self.assertEqual(output.read_bytes(),original_snapshot)
            with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as sql:
                (count,) = sql.execute("SELECT COUNT(*) FROM snapshot").fetchone()
                self.assertEqual(count,1)
                (head,) = sql.execute("SELECT snapshot_sha256 FROM candidate_head").fetchone()
                self.assertEqual(head,pin)


    def test_partial_source_refresh_cannot_hide_unexpired_sqlite_lkg_row(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            private=root/"private"
            private.mkdir(mode=0o700)
            db=root/"_isolated_review"/".eventradar-v3-candidate"/"catalog.db"
            original=private/"source.json"
            manifest=private/"manifest.json"
            absent={"DataSN":"LOCAL-MISSING","title":"仍有效的合成活動","地點":"測試場地",
                    "活動開始時間":"2026-12-14","活動結束時間":"2026-12-15"}
            steady=dict(absent,DataSN="LOCAL-STAYS",title="持續觀測的合成活動")
            steady["活動結束時間"]="2026-12-19"
            changed=dict(steady,**{"地點":"不同測試場地"})

            def stage(rows,stamp):
                raw=json.dumps(rows,ensure_ascii=False).encode()
                original.write_bytes(raw)
                original.chmod(0o600)
                manifest.write_text(json.dumps(dict(catalogue="https://data.gov.tw/dataset/121340",
                    list_file=original.name,list_sha256=hashlib.sha256(raw).hexdigest(),
                    observed_at=stamp,as_of=stamp)))
                manifest.chmod(0o600)
            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                       env={**os.environ,"PYTHONPATH":str(repo)})
            def install(*args):
                return run("--open-data-review-board","--mobile-catalog","--mobile-city121340-original",
                           "--input",manifest,"--output",db,*args)
            def readback(pin):
                return run("--open-data-mobile-catalog-readback","--input",db,
                           "--previous-sha256",pin)

            stage([absent,steady],"2026-12-15T01:00:00+08:00")
            first=install()
            self.assertEqual(first.returncode,0,first.stderr)
            before=json.loads(first.stdout)
            self.assertEqual(before["coverage"]["retained_source_rows"],2)
            pin=before["revision_sha256"]
            stage([changed],"2026-12-15T23:59:59+08:00")
            blocked=install("--previous-sha256",pin)
            self.assertEqual(blocked.returncode,2,blocked.stdout)
            self.assertIn("MOBILE_CANDIDATE_UNOBSERVED_ACTIVE_RETAIN_LKG_HOLD",blocked.stderr)
            unchanged=readback(pin)
            self.assertEqual(unchanged.returncode,0,unchanged.stderr)
            self.assertEqual(json.loads(unchanged.stdout)["candidate_sha256"],before["candidate_sha256"])
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(1,))
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot_diff").fetchone(),(0,))

            # It is now next local day. A genuinely expired earlier card may
            # disappear while another still-active, changed card is accepted.
            stage([changed],"2026-12-16T00:00:00+08:00")
            remaining=install("--previous-sha256",pin)
            self.assertEqual(remaining.returncode,0,remaining.stderr)
            newer=json.loads(remaining.stdout)
            self.assertEqual(newer["coverage"]["retained_source_rows"],1)
            self.assertEqual(newer["previous_revision_sha256"],pin)
            self.assertEqual((newer["native_get"],newer["published_delta"]),(0,0))
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                (stored,)=sql.execute("SELECT change_record FROM snapshot_diff").fetchone()
                counts=json.loads(stored)["counts"]
                self.assertEqual((counts["expired"],counts["not_observed"],counts["fields_changed"]),(1,0,1))


    def test_private_culture_list_direct_sqlite_preserves_existing_list_contract(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            private=root/"private"
            private.mkdir(mode=0o700)
            isolated=root/"_isolated_review"
            db=isolated/".eventradar-v3-candidate"/"catalog.db"
            original=private/"culture.json"
            manifest=private/"manifest.json"
            raw=json.dumps([{"ID":"CULTURE-LOCAL-1","Caption":"合成文化活動","Venue":"合成展館",
                "Category":"展覽","StartDate":"2026/12/16","EndDate":"2026/12/19",
                "UnselectedFixtureField":"RAW-FIXTURE-NOT-SQLITE"}],ensure_ascii=False).encode()
            original.write_bytes(raw)
            original.chmod(0o600)
            exact=dict(catalogue="https://data.gov.tw/dataset/151940",list_file=original.name,
                       list_sha256=hashlib.sha256(raw).hexdigest(),
                       observed_at="2026-12-15T01:00:00Z",as_of="2026-12-15T01:30:00Z")
            def prepare(**changes):
                manifest.write_text(json.dumps({**exact,**changes}))
                manifest.chmod(0o600)
            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                      env={**os.environ,"PYTHONPATH":str(repo)})
            direct=("--open-data-review-board","--mobile-catalog","--mobile-culture151940-original",
                    "--input",manifest,"--output",db)
            prepare()
            installed=run(*direct)
            self.assertEqual(installed.returncode,0,installed.stderr)
            first=json.loads(installed.stdout)
            self.assertEqual(first["coverage"]["retained_source_rows"],1)
            self.assertEqual((first["native_get"],first["source_claims"],first["published_delta"]),(0,0,0))
            self.assertIs(first["production_authority"],False)
            self.assertFalse(list(isolated.glob("*.json")))
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                (stored,)=sql.execute("SELECT payload FROM snapshot").fetchone()
                self.assertNotIn(b"RAW-FIXTURE-NOT-SQLITE",stored)
                (card,)=json.loads(stored)["cards"]
                self.assertEqual(card["members"][0]["record_id"],"TAIPEI151940:CULTURE-LOCAL-1")
                self.assertEqual((card["period_start"],card["period_end"],card["price"],card["showtimes"],card["detail"]),
                                 ("2026-12-16","2026-12-19","UNKNOWN","UNKNOWN","HOLD"))

            pin=first["revision_sha256"]
            for change,reason in (({"catalogue":"https://data.gov.tw/dataset/121340"},"CE_MANIFEST_CLOCK_OR_SIZE_HOLD"),
                                  ({"list_sha256":"0"*64},"TOURISM_ORIGINAL_SHA_HOLD"),
                                  ({"detail_file":"none.json"},"MOBILE_CITY_ORIGINAL_MANIFEST_HOLD")):
                with self.subTest(change=change):
                    prepare(**change)
                    denied=run(*direct,"--previous-sha256",pin)
                    self.assertEqual(denied.returncode,2,denied.stderr)
                    self.assertIn(reason,denied.stderr)
            prepare()
            both=run(*direct,"--mobile-city121340-original","--previous-sha256",pin)
            self.assertEqual(both.returncode,2,both.stderr)
            original.chmod(0o644)
            denied=run(*direct,"--previous-sha256",pin)
            self.assertEqual(denied.returncode,2,denied.stderr)
            self.assertIn("PRIVATE_BACKUP_REQUIRED",denied.stderr)
            original.chmod(0o600)

            standalone=isolated/"culture-projection.json"
            legacy=run("--taipei-151940","--open-data-list-only","--input",manifest,"--output",standalone)
            self.assertEqual(legacy.returncode,0,legacy.stderr)
            old_manifest=private/"legacy-board.json"
            old_manifest.write_text(json.dumps({"as_of":exact["as_of"],"snapshots":[{
                "file":standalone.name,"sha256":hashlib.sha256(standalone.read_bytes()).hexdigest()}]}))
            replayed=run("--open-data-review-board","--mobile-catalog","--input",old_manifest,"--output",db,
                         "--previous-sha256",pin)
            self.assertEqual(replayed.returncode,0,replayed.stderr)
            readback=json.loads(replayed.stdout)
            self.assertEqual(readback["decision"],"MOBILE_LIST_ONLY_CANDIDATE_READBACK")
            self.assertEqual((readback["revision_sha256"],readback["candidate_sha256"]),
                             (pin,first["candidate_sha256"]))
            self.assertEqual(original.read_bytes(),raw)
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(1,))

    def test_private_taipei_pair_commits_atomically_and_replays_legacy_board(self):
        import os
        import sqlite3
        import subprocess
        import sys
        from contextlib import closing

        repo=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            private=root/"private"
            private.mkdir(mode=0o700)
            isolated=root/"_isolated_review"
            db=isolated/".eventradar-v3-candidate"/"catalog.db"
            envelope=private/"pair.json"
            city_raw={"DataSN":"X","title":"合成共同活動","地點":"共同場地",
                      "活動開始時間":"2026-12-16","活動結束時間":"2026-12-19"}
            culture_raw={"ID":"X","Caption":"合成共同活動","Venue":"共同場地","Category":"展覽",
                         "StartDate":"2026/12/16","EndDate":"2026/12/19"}

            def private_json(path,value):
                raw=json.dumps(value,ensure_ascii=False).encode()
                path.write_bytes(raw)
                path.chmod(0o600)
                return hashlib.sha256(raw).hexdigest()

            def original(dataset,name,row,observed,evaluated):
                return dict(catalogue=f"https://data.gov.tw/dataset/{dataset}",list_file=name,
                            list_sha256=private_json(private/name,[dict(row,Extra="RAW-PAIR-SENTINEL")]),
                            observed_at=observed,as_of=evaluated)

            def run(*args):
                return subprocess.run([sys.executable,"-B","-m","scripts.p30_multisource_review_lkg",
                                       *map(str,args)],cwd=root,capture_output=True,text=True,
                                       env={**os.environ,"PYTHONPATH":str(repo)})

            def install(*args):
                return run("--open-data-review-board","--mobile-catalog","--mobile-taipei-original-pair",
                           "--input",envelope,"--output",db,*args)

            city=original(121340,"city.json",city_raw,"2026-12-15T08:00:00+08:00","2026-12-15T09:00:00+08:00")
            culture=original(151940,"culture.json",culture_raw,"2026-12-15T01:10:00Z","2026-12-15T01:30:00Z")
            pair={"as_of":"2026-12-15T02:00:00Z","city121340":city,"culture151940":culture}
            private_json(envelope,{**pair,"culture151940":{**culture,"list_sha256":"0"*64}})
            bad_first=install()
            self.assertEqual(bad_first.returncode,2,bad_first.stderr)
            self.assertIn("TOURISM_ORIGINAL_SHA_HOLD",bad_first.stderr)
            self.assertFalse(db.exists())

            private_json(envelope,pair)
            installed=install()
            self.assertEqual(installed.returncode,0,installed.stderr)
            before=json.loads(installed.stdout)
            pin=before["revision_sha256"]
            self.assertEqual(before["coverage"]["sources"],2)
            self.assertEqual(before["coverage"]["retained_source_rows"],2)
            self.assertEqual(before["coverage"]["possible_duplicate_groups"],1)
            self.assertEqual((before["native_get"],before["source_claims"],before["published_delta"]),(0,0,0))
            self.assertIs(before["production_authority"],False)
            self.assertFalse(list(isolated.glob("*.json")))
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                (stored,)=sql.execute("SELECT payload FROM snapshot").fetchone()
                self.assertNotIn(b"RAW-PAIR-SENTINEL",stored)
                (card,)=json.loads(stored)["cards"]
                self.assertEqual({m["record_id"] for m in card["members"]},{"TAIPEI121340:X","TAIPEI151940:X"})
                self.assertEqual((card["price"],card["showtimes"],card["detail"]),("UNKNOWN","UNKNOWN","HOLD"))

            for manifest,reason in (
                ({**pair,"as_of":"2026-12-15T01:29:59Z"},"OD_BOARD_FUTURE_SNAPSHOT_RETAIN_LKG_HOLD"),
                ({**pair,"culture151940":{**culture,"list_file":city["list_file"]}},"MOBILE_TAIPEI_PAIR_REUSED_LIST_HOLD"),
                ({**pair,"culture151940":{**culture,"list_sha256":city["list_sha256"]}},"MOBILE_TAIPEI_PAIR_REUSED_LIST_HOLD"),
                ({**pair,"culture151940":{**culture,"catalogue":city["catalogue"]}},"CE_MANIFEST_CLOCK_OR_SIZE_HOLD"),
                ({**pair,"city121340":{**city,"detail_file":"unexpected.json"}},"MOBILE_CITY_ORIGINAL_MANIFEST_HOLD"),
                ({"as_of":pair["as_of"],"city121340":city},"MOBILE_TAIPEI_PAIR_MANIFEST_HOLD"),
            ):
                with self.subTest(reason=reason):
                    private_json(envelope,manifest)
                    denied=install("--previous-sha256",pin)
                    self.assertEqual(denied.returncode,2,denied.stderr)
                    self.assertIn(reason,denied.stderr)

            snapshots=[]
            for number,source in ((121340,city),(151940,culture)):
                single=private/f"manifest-{number}.json"
                private_json(single,source)
                projected=isolated/f"projected-{number}.json"
                legacy=run(f"--taipei-{number}","--open-data-list-only","--input",single,"--output",projected)
                self.assertEqual(legacy.returncode,0,legacy.stderr)
                snapshots.append({"file":projected.name,"sha256":hashlib.sha256(projected.read_bytes()).hexdigest()})
            legacy_board=private/"legacy-board.json"
            private_json(legacy_board,{"as_of":pair["as_of"],"snapshots":snapshots[::-1]})
            replay=run("--open-data-review-board","--mobile-catalog","--input",legacy_board,"--output",db,
                       "--previous-sha256",pin)
            self.assertEqual(replay.returncode,0,replay.stderr)
            after=json.loads(replay.stdout)
            self.assertEqual(after["decision"],"MOBILE_LIST_ONLY_CANDIDATE_READBACK")
            self.assertEqual((after["revision_sha256"],after["candidate_sha256"]),(pin,before["candidate_sha256"]))
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot").fetchone(),(1,))
                self.assertEqual(sql.execute("SELECT COUNT(*) FROM snapshot_diff").fetchone(),(0,))
                self.assertEqual(sql.execute("SELECT payload FROM snapshot").fetchone(),(stored,))

            def run_fault(fault,*args):
                child="""import runpy,sqlite3,sys
fault=sys.argv.pop(1)
connect=sqlite3.connect
class Fault(sqlite3.Connection):
    def execute(self, sql, *args, **kwargs):
        if fault=="after-head-update" and sql.startswith("UPDATE candidate_selection"):
            raise sqlite3.OperationalError("SYNTHETIC_SELECTOR_UPDATE_FAILURE")
        return super().execute(sql,*args,**kwargs)
    def commit(self):
        super().commit()
        self.did_commit=True
        if fault=="after-commit-cleanup":
            raise sqlite3.OperationalError("SYNTHETIC_COMMIT_ACK_LOST")
    def rollback(self):
        super().rollback()
        if fault=="after-commit-cleanup" and getattr(self,"did_commit",False):
            raise sqlite3.OperationalError("SYNTHETIC_ROLLBACK_CLEANUP_LOST")
    def close(self):
        was_committed=getattr(self,"did_commit",False)
        super().close()
        if was_committed and fault in ("after-commit-cleanup","after-close"):
            raise sqlite3.OperationalError("SYNTHETIC_CLOSE_ACK_LOST")
def opened(*args,**kwargs):
    return connect(*args,**kwargs,factory=Fault)
sqlite3.connect=opened
runpy.run_module("scripts.p30_multisource_review_lkg",run_name="__main__")
"""
                return subprocess.run([sys.executable,"-B","-c",child,fault,*map(str,args)],
                    cwd=root,capture_output=True,text=True,env={**os.environ,"PYTHONPATH":str(repo)})

            def prove(head,revision):
                return run("--open-data-mobile-catalog-readback","--input",db,"--previous-sha256",head,
                           "--mobile-catalog-proof-revision-sha256",revision)

            initial_proof=prove(pin,pin)
            self.assertEqual(initial_proof.returncode,0,initial_proof.stderr)
            self.assertIsNone(json.loads(initial_proof.stdout)["head_transition_diff_sha256"])
            initial_revision=pin
            older_report=before
            for hour in (3,4):
                next_clock=f"2026-12-15T0{hour}:00:00Z"
                coherent=original(151940,"culture.json",dict(culture_raw,Venue=f"更新合成場地 {hour}"),
                                  next_clock,next_clock)
                private_json(envelope,{**pair,"as_of":next_clock,"culture151940":coherent})
                advanced=install("--previous-sha256",pin)
                self.assertEqual(advanced.returncode,0,advanced.stderr)
                older_report,data=(before if hour==3 else data),json.loads(advanced.stdout)
                pin=data["revision_sha256"]

            predecessor=data["previous_revision_sha256"]
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                expected_diff=hashlib.sha256(sql.execute(
                    "SELECT change_record FROM snapshot_diff WHERE to_sha256=? AND from_sha256=?",
                    (pin,predecessor)).fetchone()[0]).hexdigest()
                rows_before=tuple(sql.iterdump())
            for revision,relation,board in (
                (pin,"CURRENT",data["candidate_sha256"]),
                (predecessor,"IMMEDIATE_PREDECESSOR",older_report["candidate_sha256"]),
            ):
                checked=prove(pin,revision)
                self.assertEqual(checked.returncode,0,checked.stderr)
                result=json.loads(checked.stdout)
                self.assertEqual(result["kind"],"EVENTRADAR_V3_ERC2_REVISION_PROOF_V1")
                self.assertEqual((result["verified_head_revision_sha256"],result["head_parent_revision_sha256"],
                                  result["head_transition_diff_sha256"]),(pin,predecessor,expected_diff))
                self.assertEqual((result["proved_revision_relation"],result["proved_revision_sha256"],
                                  result["proved_board_sha256"]),(relation,revision,board))
                self.assertEqual((result["head_changed"],result["rollback_performed"],
                                  result["production_authority"]),(False,False,False))
                self.assertNotIn("合成共同活動",checked.stdout)
                self.assertNotIn("TAIPEI121340:X",checked.stdout)
                self.assertNotIn("RAW-PAIR-SENTINEL",checked.stdout)
                self.assertNotIn("fields_changed",checked.stdout)

            for head,revision,reason in (
                (predecessor,predecessor,"MOBILE_CANDIDATE_PRIOR_PIN_HOLD"),
                (pin,initial_revision,"MOBILE_CANDIDATE_PROOF_REVISION_HOLD"),
                (pin,data["candidate_sha256"],"MOBILE_CANDIDATE_PROOF_REVISION_HOLD"),
                (pin,"not-a-digest","MOBILE_CANDIDATE_PROOF_REVISION_HOLD"),
            ):
                with self.subTest(reason=reason,revision=revision):
                    held=prove(head,revision)
                    self.assertEqual(held.returncode,2,held.stderr)
                    self.assertIn(reason,held.stderr)
                    self.assertFalse(held.stdout)
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                self.assertEqual(tuple(sql.iterdump()),rows_before)
                self.assertEqual(sql.execute("SELECT snapshot_sha256 FROM candidate_head").fetchone(),(pin,))

            def select(head,action,expected):
                return run("--open-data-mobile-catalog-selection","--input",db,"--previous-sha256",head,
                           "--mobile-catalog-selection-action",action,"--mobile-catalog-selection-pin",expected)

            def successful(head,action,expected):
                response=select(head,action,expected)
                self.assertEqual(response.returncode,0,response.stderr)
                return json.loads(response.stdout)

            with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
                def history():
                    return (sql.execute("SELECT * FROM snapshot ORDER BY snapshot_sha256").fetchall(),
                            sql.execute("SELECT * FROM snapshot_diff ORDER BY to_sha256").fetchall(),
                            sql.execute("SELECT * FROM candidate_head").fetchall())
                original_history=history()
                self.assertEqual(sql.execute("PRAGMA user_version").fetchone(),(202,))
                self.assertIn("MOBILE_CANDIDATE_SELECTION_MIGRATION_REQUIRED_HOLD",
                              select(pin,"readback","0"*64).stderr)
                self.assertEqual(prove(pin,predecessor).returncode,0)
                self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",select(predecessor,"migrate","EMPTY").stderr)
                self.assertEqual(sql.execute("PRAGMA user_version").fetchone(),(202,))

                start=successful(pin,"migrate","EMPTY")
                self.assertEqual(sql.execute("PRAGMA user_version").fetchone(),(203,))
                self.assertEqual((start["mode"],start["generation"],start["selected_revision_sha256"]),
                                 ("CURRENT",0,pin))
                self.assertIn("MOBILE_CANDIDATE_SELECTION_MIGRATION_HOLD",select(pin,"migrate","EMPTY").stderr)

                current_pin=start["selection_sha256"]
                ahead=sqlite3.connect(db.as_uri()+"?mode=rw",uri=True,timeout=0,isolation_level=None)
                with closing(ahead):
                    ahead.execute("BEGIN IMMEDIATE")
                    locked=select(pin,"prior",current_pin)
                    self.assertEqual(locked.returncode,2,locked.stderr)
                    ahead.rollback()
                self.assertEqual(successful(pin,"readback",current_pin)["mode"],"CURRENT")

                # Independent expected pin, derived from the pre-operation
                # head/predecessor, not from a post-error DB snapshot.
                psel=hashlib.sha256(json.dumps(["EVENTRADAR_V3_ERC2_LOCAL_SELECTION_V1",
                    pin,predecessor,"PRIOR",1],separators=(",",":")).encode("ascii")).hexdigest()
                lost=run_fault("after-commit-cleanup","--open-data-mobile-catalog-selection","--input",db,
                               "--previous-sha256",pin,"--mobile-catalog-selection-action","prior",
                               "--mobile-catalog-selection-pin",current_pin)
                self.assertEqual(lost.returncode,2,lost.stderr)
                self.assertIn("MOBILE_CANDIDATE_SELECTION_COMMIT_UNCERTAIN_READBACK_REQUIRED",lost.stderr)
                rolled=successful(pin,"readback",psel)
                self.assertNotEqual(psel,current_pin)
                self.assertEqual((rolled["mode"],rolled["generation"],rolled["selected_revision_sha256"],
                                  rolled["selected_board_sha256"]),("PRIOR",1,predecessor,older_report["candidate_sha256"]))
                self.assertFalse(rolled["selection_rollback_performed"])  # Readback didn't execute rollback.
                self.assertFalse(rolled["catalog_head_changed"])
                exact_replay=install("--previous-sha256",pin)
                self.assertEqual(exact_replay.returncode,0,exact_replay.stderr)
                replay_report=json.loads(exact_replay.stdout)
                self.assertEqual((replay_report["decision"],replay_report["revision_sha256"],
                                  replay_report["candidate_selection_sha256"],replay_report["candidate_selection_mode"]),
                                 ("MOBILE_LIST_ONLY_CANDIDATE_READBACK",pin,psel,"PRIOR"))
                self.assertIn("MOBILE_CANDIDATE_SELECTION_PIN_HOLD",select(pin,"prior",current_pin).stderr)
                self.assertEqual(successful(pin,"readback",psel)["selected_revision_sha256"],predecessor)
                self.assertEqual(history(),original_history)

                latest=successful(pin,"reselect-current",psel)
                latest_pin=latest["selection_sha256"]
                self.assertNotIn(latest_pin,(current_pin,psel))
                self.assertEqual((latest["mode"],latest["generation"],latest["selected_revision_sha256"]),
                                 ("RESELECTED_CURRENT",2,pin))
                self.assertIn("MOBILE_CANDIDATE_SELECTION_PRIOR_HOLD",select(pin,"prior",latest_pin).stderr)
                self.assertEqual(history(),original_history)

                valid_time="2026-12-15T05:00:00Z"
                changed=original(151940,"culture.json",dict(culture_raw,Venue="新合成場地"),valid_time,valid_time)
                private_json(envelope,{**pair,"as_of":valid_time,"culture151940":changed})
                forced=run_fault("after-head-update","--open-data-review-board","--mobile-catalog",
                                 "--mobile-taipei-original-pair","--input",envelope,"--output",db,
                                 "--previous-sha256",pin)
                self.assertEqual(forced.returncode,2,forced.stderr)
                self.assertIn("SYNTHETIC_SELECTOR_UPDATE_FAILURE",forced.stderr)
                self.assertEqual(history(),original_history)
                self.assertEqual(successful(pin,"readback",latest_pin)["selected_revision_sha256"],pin)

                advanced=install("--previous-sha256",pin)
                self.assertEqual(advanced.returncode,0,advanced.stderr)
                updated=json.loads(advanced.stdout)
                self.assertEqual(updated["previous_revision_sha256"],pin)
                newhead=updated["revision_sha256"]
                self.assertIn("MOBILE_CANDIDATE_PRIOR_PIN_HOLD",select(pin,"readback",latest_pin).stderr)
                self.assertIn("MOBILE_CANDIDATE_SELECTION_PIN_HOLD",select(newhead,"readback",latest_pin).stderr)
                newpin=updated["candidate_selection_sha256"]
                self.assertEqual((updated["candidate_selection_mode"],updated["candidate_selection_generation"]),
                                 ("CURRENT",3))
                self.assertEqual(sql.execute("SELECT selection_sha256 FROM candidate_selection").fetchone(),(newpin,))
                read=successful(newhead,"readback",newpin)
                self.assertEqual((read["mode"],read["generation"],read["selected_revision_sha256"]),
                                 ("CURRENT",3,newhead))
                self.assertEqual(history()[2],[(1,newhead)])
                self.assertEqual(prove(newhead,pin).returncode,0)

                # Independently fix intended new pins from input + the pinned
                # predecessor before trying an import whose close will fail.
                from scripts import p30_multisource_review_lkg as core
                next_time="2026-12-15T06:00:00Z"
                next_source=original(151940,"culture.json",dict(culture_raw,Venue="最後合成場地"),
                                     next_time,next_time)
                intended={**pair,"as_of":next_time,"culture151940":next_source}
                private_json(envelope,intended)
                before_close_fault=history()
                clock_data={}
                candidate=core._mobile_candidate_taipei_original_pair(intended,envelope,db,
                                                                     candidate_clocks=clock_data)
                new_raw=core._mobile_export_json(candidate)
                old_board=sql.execute("SELECT payload,payload_sha256 FROM snapshot WHERE snapshot_sha256=?",
                                      (newhead,)).fetchone()
                board_pin=hashlib.sha256(new_raw).hexdigest()
                clock_pin=hashlib.sha256(core._mobile_export_json(clock_data)).hexdigest()
                computed_diff=core.diff_open_data_review_boards(prior_raw=old_board[0],prior_sha256=old_board[1],
                                                                 candidate_raw=new_raw,candidate_sha256=board_pin)
                diff_pin=hashlib.sha256(core._mobile_export_json(computed_diff)).hexdigest()
                def hash_receipt(parts):
                    return hashlib.sha256(json.dumps(parts,separators=(",",":")).encode("ascii")).hexdigest()
                intended_head=hash_receipt(["V3_G02_PINNED_LIST_ONLY_CANDIDATE",newhead,board_pin,clock_pin,diff_pin])
                intended_sel=hash_receipt(["EVENTRADAR_V3_ERC2_LOCAL_SELECTION_V1",intended_head,
                                           intended_head,"CURRENT",4])
                uncertain=run_fault("after-close","--open-data-review-board","--mobile-catalog",
                                    "--mobile-taipei-original-pair","--input",envelope,"--output",db,
                                    "--previous-sha256",newhead)
                self.assertEqual(uncertain.returncode,2,uncertain.stderr)
                self.assertIn("MOBILE_CANDIDATE_IMPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED",uncertain.stderr)
                recovered=successful(intended_head,"readback",intended_sel)
                self.assertEqual((recovered["selected_board_sha256"],recovered["generation"]),(board_pin,4))
                self.assertEqual(history()[2],[(1,intended_head)])
                self.assertEqual((len(history()[0]),len(history()[1])),
                                 (len(before_close_fault[0])+1,len(before_close_fault[1])+1))


class TestMobileR02PreclaimSnapshot(unittest.TestCase):
    @staticmethod
    def new_snapshot():
        import sqlite3

        db = sqlite3.connect(":memory:", autocommit=True)
        db.executescript("""
            PRAGMA user_version=3;
            CREATE TABLE meta(singleton INTEGER PRIMARY KEY, ledger_id TEXT NOT NULL,
                              activation_pin TEXT NOT NULL, root_pin TEXT NOT NULL);
            CREATE TABLE retired_history(id INTEGER PRIMARY KEY, payload BLOB NOT NULL);
            CREATE TABLE intents(serial INTEGER PRIMARY KEY, dataset TEXT, seq INTEGER,
                manifest_pin TEXT, session TEXT, role TEXT, host TEXT, url TEXT,
                possible_upper INTEGER, min_gap INTEGER, completed_upper INTEGER,
                receipt TEXT, proceed INTEGER, selected_id_sha256 TEXT, retry_after_upper INTEGER);
        """)
        history = json.dumps({"kind": "EVENTRADAR_OD_HISTORY_V1", "entries": [
            {"dataset": dataset, "aliases": [], "host": host, "count": count,
             "upper": 200, "receipt": None if host is None else "a"*64}
            for dataset, host, count in (("tainex", None, None),
                                         ("7778", "media.taiwan.net.tw", 1),
                                         ("123038", "data.ntpc.gov.tw", 1))
        ]}).encode()
        db.execute("INSERT INTO meta VALUES(1,?,?,?)", ("b"*64, "c"*64, "d"*64))
        db.execute("INSERT INTO retired_history VALUES(1,?)", (history,))
        return db, hashlib.sha256(history).hexdigest()

    @staticmethod
    def lock_read(db):
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")

    def test_preclaim_empty_and_repeated_readback_never_activate_or_write(self):
        from scripts.p30_multisource_review_lkg import read_mobile_r02_preclaim_snapshot

        db, pin = self.new_snapshot()
        self.addCleanup(db.close)
        with self.assertRaisesRegex(ValueError, "R02_READ_ONLY_CONNECTION_REQUIRED_HOLD"):
            read_mobile_r02_preclaim_snapshot(db, "b"*64, pin)
        self.lock_read(db)
        before = db.serialize()
        for _ in range(2):
            report = read_mobile_r02_preclaim_snapshot(db, "b"*64, pin)
            self.assertEqual((report["result"], report["pilot"], report["pending_count"]),
                             ("HOLD", "NOT_ACTIVE", 0))
            self.assertIs(report["production_authority"], False)
            self.assertFalse(db.in_transaction)
        with self.assertRaisesRegex(ValueError, "OD_HISTORY_PIN_HOLD"):
            read_mobile_r02_preclaim_snapshot(db, "b"*64, "e"*64)
        self.assertFalse(db.in_transaction)
        self.assertEqual(db.serialize(), before)

    def test_preexisting_read_transaction_is_not_owned_by_intake(self):
        from scripts.p30_multisource_review_lkg import read_mobile_r02_preclaim_snapshot

        db, pin = self.new_snapshot()
        self.addCleanup(db.close)
        self.lock_read(db)
        db.execute("BEGIN")
        with self.assertRaisesRegex(ValueError, "R02_READ_ONLY_CONNECTION_REQUIRED_HOLD"):
            read_mobile_r02_preclaim_snapshot(db, "b"*64, pin)
        self.assertTrue(db.in_transaction)

    def test_earlier_pending_is_retained_even_if_last_row_is_completed(self):
        from scripts.p30_multisource_review_lkg import read_mobile_r02_preclaim_snapshot

        db, pin = self.new_snapshot()
        self.addCleanup(db.close)
        db.execute("INSERT INTO intents(serial,possible_upper) VALUES(1,100)")
        db.execute("INSERT INTO intents(serial,possible_upper,completed_upper,receipt,proceed) "
                   "VALUES(2,101,103,?,0)", ("a"*64,))
        self.lock_read(db)
        before = db.serialize()
        report = read_mobile_r02_preclaim_snapshot(db, "b"*64, pin)
        self.assertEqual((report["intent_count"], report["pending_count"],
                          report["next_requirement"]), (2, 1, "PENDING_DISPOSITION_REQUIRED"))
        self.assertFalse(db.in_transaction)
        self.assertEqual(db.serialize(), before)

    def test_temp_shadow_attached_shadow_missing_table_and_false_completion_hold(self):
        from scripts.p30_multisource_review_lkg import read_mobile_r02_preclaim_snapshot

        scenarios = (
            ("CREATE TEMP TABLE intents(v INT)", "R02_SINGLE_MAIN_DATABASE_REQUIRED_HOLD"),
            ("ATTACH DATABASE ':memory:' AS extra; DROP TABLE intents; "
             "CREATE TABLE extra.intents(v INT)", "R02_SINGLE_MAIN_DATABASE_REQUIRED_HOLD"),
            ("DROP TABLE retired_history", "R02_LEDGER_SCHEMA_HOLD"),
            ("INSERT INTO intents(serial,possible_upper,completed_upper) VALUES(1,10,20)",
             "R02_INTENT_RECEIPT_INCONSISTENT_HOLD"),
        )
        for sql, expected in scenarios:
            with self.subTest(expected=expected, sql=sql):
                db, pin = self.new_snapshot()
                self.addCleanup(db.close)
                db.executescript(sql)
                self.lock_read(db)
                before = db.serialize()
                with self.assertRaisesRegex(ValueError, expected):
                    read_mobile_r02_preclaim_snapshot(db, "b"*64, pin)
                self.assertFalse(db.in_transaction)
                self.assertEqual(db.serialize(), before)

    @staticmethod
    def run_preclaim_cli(snapshot, blob_sha256, ledger_id, history_sha256, *extra):
        import subprocess
        import sys

        root = Path(__file__).resolve().parents[2]
        return subprocess.run(
            [sys.executable, "-m", "scripts.p30_multisource_review_lkg",
             "--open-data-mobile-r02-preclaim", "--input", str(snapshot),
             "--r02-ledger-sha256", blob_sha256, "--r02-ledger-id", ledger_id,
             "--r02-history-sha256", history_sha256, *extra],
            cwd=root, capture_output=True, text=True, timeout=15)

    def make_cli_snapshot(self):
        import contextlib
        import sqlite3

        work = tempfile.TemporaryDirectory(prefix="eventradar-r02-cli-test-")
        self.addCleanup(work.cleanup)
        db, history_pin = self.new_snapshot()
        self.addCleanup(db.close)
        db.execute("INSERT INTO intents(serial,possible_upper,url) VALUES(1,100,?)",
                   ("https://private.example/never-output",))
        db.execute("INSERT INTO intents(serial,possible_upper,completed_upper,receipt,proceed) "
                   "VALUES(2,101,103,?,0)", ("a"*64,))
        snapshot = Path(work.name) / "already-retained-ledger.db"
        with contextlib.closing(sqlite3.connect(snapshot)) as out:
            db.backup(out)
            self.assertEqual(out.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        snapshot.chmod(0o600)
        self.assertEqual(tuple(snapshot.parent.iterdir()), (snapshot,))
        original = snapshot.read_bytes()
        self.assertEqual(original[18:20], b"\x02\x02")
        return snapshot, original, history_pin

    def test_cli_closed_wal_copy_reports_pending_without_claim_or_mutation(self):
        snapshot, original, history_pin = self.make_cli_snapshot()
        blob_pin = hashlib.sha256(original).hexdigest()
        p = self.run_preclaim_cli(snapshot, blob_pin, "b"*64, history_pin)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "")
        self.assertNotIn(str(snapshot), p.stdout)
        self.assertNotIn("private.example", p.stdout)
        r = json.loads(p.stdout)
        self.assertEqual((r["result"], r["pilot"], r["pending_count"], r["intent_count"]),
                         ("HOLD", "NOT_ACTIVE", 1, 2))
        self.assertIs(r["production_authority"], False)
        self.assertIs(r["evidence_rejected"], False)
        self.assertEqual(r["retained_copy_sha256"], blob_pin)
        self.assertEqual(r["source_claims"], r["native_get"], r["published_delta"])
        self.assertEqual(r["source_claims"], 0)
        self.assertEqual(snapshot.read_bytes(), original)
        self.assertEqual(tuple(snapshot.parent.iterdir()), (snapshot,))

    def test_cli_wrong_copy_pins_or_sidecars_never_emit_evidence(self):
        snapshot, original, history_pin = self.make_cli_snapshot()
        blob_pin = hashlib.sha256(original).hexdigest()
        cases = (
            ("z"*64, "b"*64, history_pin, None, "R02_VALID_RETAINED_COPY_PINS_REQUIRED"),
            ("f"*64, "b"*64, history_pin, None, "R02_RETAINED_COPY_DIGEST_MISMATCH"),
            (blob_pin, "f"*64, history_pin, None, "R02_RECHECK_LEDGER_SCHEMA_ID_HISTORY_OR_RECEIPTS"),
            (blob_pin, "b"*64, "e"*64, None, "R02_RECHECK_LEDGER_SCHEMA_ID_HISTORY_OR_RECEIPTS"),
            (blob_pin, "b"*64, history_pin, "-wal", "R02_CLOSED_COPY_WITHOUT_SIDECARS_REQUIRED"),
            (blob_pin, "b"*64, history_pin, "-shm", "R02_CLOSED_COPY_WITHOUT_SIDECARS_REQUIRED"),
            (blob_pin, "b"*64, history_pin, "-journal", "R02_CLOSED_COPY_WITHOUT_SIDECARS_REQUIRED"),
        )
        for digest, identity, history, suffix, expected in cases:
            with self.subTest(suffix=suffix, expected=expected):
                sidecar = snapshot.with_name(snapshot.name + suffix) if suffix else None
                if sidecar is not None:
                    sidecar.touch()
                try:
                    p = self.run_preclaim_cli(snapshot, digest, identity, history)
                    self.assertEqual(p.returncode, 2, p.stderr)
                    self.assertEqual(p.stderr, "")
                    self.assertNotIn(str(snapshot), p.stdout)
                    r = json.loads(p.stdout)
                    self.assertEqual(r["next_requirement"], expected)
                    self.assertTrue(r["evidence_rejected"])
                    self.assertFalse(r["production_authority"])
                    self.assertNotIn("ledger_revision_sha256", r)
                    if sidecar is not None:
                        self.assertTrue(sidecar.is_file())
                    self.assertEqual(snapshot.read_bytes(), original)
                finally:
                    if sidecar is not None:
                        sidecar.unlink()

    def test_cli_refuses_nonprivate_symlink_and_output_or_second_mode(self):
        snapshot, original, history_pin = self.make_cli_snapshot()
        digest = hashlib.sha256(original).hexdigest()
        alias = snapshot.with_name("alias.db")
        alias.symlink_to(snapshot)
        outfile = snapshot.with_name("not-created.json")
        p = self.run_preclaim_cli(alias, digest, "b"*64, history_pin)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertEqual(json.loads(p.stdout)["next_requirement"],
                         "R02_READABLE_PRIVATE_CLOSED_COPY_REQUIRED")
        for args in (("--output", str(outfile)), ("--open-data-mobile-readiness",),
                     ("--open-data-list-only",)):
            with self.subTest(args=args):
                p = self.run_preclaim_cli(snapshot, digest, "b"*64, history_pin, *args)
                self.assertEqual(p.returncode, 2, p.stderr)
                self.assertEqual(p.stdout, "")
        self.assertFalse(outfile.exists())
        self.assertEqual(snapshot.read_bytes(), original)


class Moc6478FileListReview(unittest.TestCase):
    catalogue = "https://data.gov.tw/dataset/6478"
    observed = datetime(2026, 12, 30, 1, tzinfo=timezone.utc)
    evaluated = datetime(2026, 12, 30, 2, tzinfo=timezone.utc)

    def row(self, uid="art-a", venue="示例展演場館", title="示例活動"):
        return {"UID": uid, "title": title, "category": "6",
                "startDate": "2026/12/30", "endDate": "2027/01/02",
                "showInfo": [{"locationName": venue, "time": "2026/12/30 10:00:00",
                              "endTime": "2026/12/30 12:00:00", "price": "500"}]}

    def review(self, rows=None, *, raw=None, **kwargs):
        from scripts import p30_multisource_review_lkg as core
        if raw is None:
            raw = json.dumps(rows, ensure_ascii=False).encode()
        args = dict(raw=raw, list_sha256=hashlib.sha256(raw).hexdigest(),
                    catalogue=self.catalogue, observed_at=self.observed, as_of=self.evaluated)
        args.update(kwargs)
        with patch("urllib.request.urlopen", side_effect=AssertionError("NO NETWORK")):
            return core.moc_6478_list_review(**args)

    def test_01_multivenue_distinct_uid_without_cksmh_filter(self):
        result = self.review([self.row("moc-b", "高雄文化場館"), self.row("moc-a", "桃園文化場館")])
        self.assertEqual(result["kind"], "EVENTRADAR_MOC_6478_FILE_LIST_ONLY_V1")
        self.assertEqual([r["_candidate"]["record_id"] for r in result["review_rows"]],
                         ["MOC6478:moc-a", "MOC6478:moc-b"])
        self.assertEqual([r["location"] for r in result["review_rows"]], ["桃園文化場館", "高雄文化場館"])
        self.assertEqual(result["coverage"]["candidate_rows"], 2)
        self.assertEqual(result["native_get"], 0)
        self.assertEqual(result["published_delta"], 0)
        self.assertEqual(result["independently_accepted_fields"], 0)
        self.assertFalse(result["source_ready"])
        self.assertFalse(result["commit_permitted"])
        self.assertFalse(result["formal_data_mutated"])

    def test_02_unknown_roles_privacy_and_source_not_event_detail(self):
        item = self.row()
        item.update(descriptionFilterHtml="<b>PrivateName</b>", imageURL="https://example.invalid/private.png",
                    webSales="https://example.invalid/buy", sourceWebPromote="https://example.invalid/event",
                    category="UNKNOWN_CATEGORY", showUnit="private@example.invalid")
        item["showInfo"][0].update(Price="900", onSales="Y", location="0912345678")
        result = self.review([item]); row = result["review_rows"][0]; candidate = row["_candidate"]
        self.assertEqual(row["url"], self.catalogue)
        self.assertEqual(row["price"], "未確認")
        self.assertEqual(row["date"], "未確認")
        for k in ("Price", "Showtimes", "Category"):
            self.assertEqual(candidate["field_evidence"][k], "UNKNOWN")
        self.assertEqual(candidate["detail_decision"], "HOLD")
        self.assertEqual(candidate["evidence_mode"], "LIST_ONLY")
        self.assertFalse(candidate["showtimes_verified"])
        self.assertFalse(candidate["formal_field_pass"])
        self.assertIsNone(result["detail_sha256"])
        wire = json.dumps(result, ensure_ascii=False)
        for forbidden in ("PrivateName", "private@example.invalid", "0912345678", "example.invalid", '"900"'):
            self.assertNotIn(forbidden, wire)

    def test_03_duplicate_uid_no_silent_overwrite_including_identical(self):
        a = self.row("dup-a"); b = self.row("dup-b"); conflict = self.row("dup-b", venue="另一場館")
        keep = self.row("keep")
        for data in ([a, copy.deepcopy(a), b, conflict, keep], [keep, conflict, b, copy.deepcopy(a), a]):
            result = self.review(data)
            self.assertEqual(result["coverage"]["ambiguous_ids"], 2)
            self.assertEqual([x["_candidate"]["source_event_id"] for x in result["review_rows"]], ["keep"])

    def test_04_uid_type_and_exact_spelling(self):
        bad = [None, 12, True, "a b", " a", "a/2", "a@b.invalid", "0912345678"]
        result = self.review([self.row(v) for v in bad] + [self.row("A_B-2"), self.row("a_b-2")])
        self.assertEqual(result["coverage"]["invalid_rows"], len(bad))
        self.assertEqual([x["_candidate"]["source_event_id"] for x in result["review_rows"]], ["A_B-2", "a_b-2"])

    def test_05_venue_roles_and_session_structure(self):
        multi = self.row("multi"); multi["showInfo"].append({"locationName": "另一場館"})
        missing = self.row("organizer"); missing["showInfo"] = [{"location": "地址"}]; missing["masterUnit"] = "主辦非場館"
        wrong_shape = self.row("shape"); wrong_shape["showInfo"] = "場館"
        contact = self.row("contact", venue="請聯絡 private@example.invalid")
        result = self.review([multi, missing, wrong_shape, contact, self.row("keep")])
        self.assertEqual(result["coverage"]["invalid_rows"], 4)
        self.assertEqual(result["coverage"]["candidate_rows"], 1)
        self.assertEqual(result["review_rows"][0]["_candidate"]["source_event_id"], "keep")

    def test_06_alias_conflict_and_exact_historical_alias(self):
        title_conflict = self.row("title-conflict"); title_conflict["titile"] = "不同活動"
        session_conflict = self.row("session-conflict"); session_conflict["showinfo"] = [{"locationName": "另一場館"}]
        valid = self.row("legacy"); valid["titile"] = valid.pop("title"); valid["showinfo"] = valid.pop("showInfo")
        equal = self.row("equal"); equal["titile"] = equal["title"]; equal["showinfo"] = copy.deepcopy(equal["showInfo"])
        result = self.review([title_conflict, session_conflict, valid, equal])
        self.assertEqual(result["coverage"]["invalid_rows"], 2)
        self.assertEqual([r["_candidate"]["source_event_id"] for r in result["review_rows"]], ["equal", "legacy"])

    def test_07_clock_source_roles_expiry_and_session_period_conflicts(self):
        invalid_period = self.row("bad-period"); invalid_period["endDate"] = "2026/12/29"
        invalid_time = self.row("bad-time"); invalid_time["showInfo"][0]["time"] = "2026/12/30 25:00:00"
        off_period = self.row("off-period"); off_period["showInfo"][0]["time"] = "2026/12/29 10:00:00"
        reversed_time = self.row("reverse-time"); reversed_time["showInfo"][0]["endTime"] = "2026/12/30 09:00:00"
        expired = self.row("expired"); expired.update(startDate="2026/12/20", endDate="2026/12/21"); expired["showInfo"] = [{"locationName": "舊場館"}]
        result = self.review([invalid_period, invalid_time, off_period, reversed_time, expired, self.row("keep")])
        self.assertEqual(result["coverage"]["invalid_rows"], 4)
        self.assertEqual(result["coverage"]["expired_rows"], 1)
        self.assertEqual(result["coverage"]["candidate_rows"], 1)
        c = result["review_rows"][0]["_candidate"]
        self.assertEqual((c["period_start_date"], c["period_end_date"]), ("2026-12-30", "2027-01-02"))
        self.assertEqual(c["period_precision"], "LIST_CALENDAR_DAYS_ONLY")

    def test_08_raw_pin_bounds_and_json_duplicate_constants(self):
        for changes in ({"list_sha256": "0"*64}, {"catalogue": "https://data.gov.tw/dataset/10045"},
                        {"observed_at": self.evaluated.replace(tzinfo=None)}, {"observed_at": self.evaluated.replace(hour=5)}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.review([self.row()], **changes)
        for raw in (b'[{"UID":"a","UID":"b"}]', b'[{"x":NaN}]', b'{}', b'[]', b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.review(raw=raw)

    def test_09_no_valid_active_candidates_retains_lkg_hold(self):
        row = self.row("dup")
        with self.assertRaisesRegex(ValueError, "MOC6478_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD"):
            self.review([row, copy.deepcopy(row)])

    def test_10_multiple_sessions_same_venue_optional_unknown_preserved(self):
        row = self.row("same")
        row["showInfo"].append({"locationName": row["showInfo"][0]["locationName"], "time": None, "endTime": ""})
        result = self.review([row])
        self.assertEqual(result["coverage"]["candidate_rows"], 1)
        self.assertFalse(result["review_rows"][0]["_candidate"]["showtimes_verified"])
        self.assertEqual(result["coverage"]["price_verified"], 0)
        self.assertEqual(result["coverage"]["showtimes_verified"], 0)


import contextlib
import sqlite3
from datetime import timedelta
class Moc6478ExistingCandidateCatalog(unittest.TestCase):
    """Synthetic-only integration of file REVIEW into the existing catalog."""
    def stage(self, root, *, minute=0, venue="示例展演場館", extra=()):
        from scripts import p30_multisource_review_lkg as src
        fixture=Moc6478FileListReview()
        observed=fixture.observed+timedelta(minutes=minute)
        evaluated=fixture.evaluated+timedelta(minutes=minute)
        doc=fixture.review([fixture.row("moc-a",venue)], observed_at=observed,as_of=evaluated)
        raw=src._mobile_export_json(doc)
        path=root/"_isolated_review/moc6478.json"
        path.write_bytes(raw)
        snapshots=[{"file":path.name,"sha256":hashlib.sha256(raw).hexdigest()},*extra]
        manifest={"as_of":evaluated.isoformat(),"snapshots":snapshots}
        (root/"manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
        return doc,raw,manifest

    def test_moc_existing_board_catalog_readback_selection(self):
        from scripts import p30_multisource_review_lkg as src
        runner=MobilePinnedListCandidateCatalogTest()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"_isolated_review").mkdir(mode=0o700)
            doc,raw,manifest=self.stage(root)
            clocks={}
            board=src._build_open_data_review_board([(raw,hashlib.sha256(raw).hexdigest())],
                _stamp:=datetime.fromisoformat(manifest["as_of"]),candidate_clocks=clocks)
            self.assertEqual(clocks,{"MOC6478":[doc["observed_at"],doc["as_of"]]})
            self.assertEqual(board["inputs"][0]["source_id"],"MOC6478")
            self.assertEqual(board["cards"][0]["members"][0]["record_id"],"MOC6478:moc-a")
            self.assertEqual(board["cards"][0]["price"],"UNKNOWN")
            self.assertEqual(board["cards"][0]["showtimes"],"UNKNOWN")
            self.assertEqual(board["cards"][0]["detail"],"HOLD")
            self.assertEqual(board["native_get"],0)
            self.assertFalse(board["commit_permitted"])
            first=runner.store(root)
            self.assertEqual(first.returncode,0,first.stderr)
            info=json.loads(first.stdout); pin=info["revision_sha256"]
            self.assertFalse(info["production_authority"])
            self.assertEqual((info["native_get"],info["source_claims"],info["published_delta"]),(0,0,0))
            result=runner.readback(root,pin)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)["candidate_sha256"],info["candidate_sha256"])
            with contextlib.closing(sqlite3.connect((root/runner.target).as_uri()+"?mode=ro",uri=True)) as db:
                stored=db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(pin,)).fetchone()[0]
                self.assertEqual(json.loads(stored),board)
            self.stage(root,minute=1,venue="另一文化場館")
            latest=runner.store(root,pin)
            self.assertEqual(latest.returncode,0,latest.stderr)
            head=json.loads(latest.stdout)["revision_sha256"]
            self.assertNotEqual(head,pin)
            with patch.object(src.Path,"cwd",return_value=root):
                migrated=src.select_mobile_candidate_catalog_revision(root/runner.target,head,"migrate","EMPTY")
                prior=src.select_mobile_candidate_catalog_revision(root/runner.target,head,"prior",migrated["selection_sha256"])
                self.assertEqual(prior["selected_revision_sha256"],pin)
                self.assertFalse(prior["production_authority"])
                self.assertEqual((prior["native_get"],prior["source_claims"],prior["published_delta"]),(0,0,0))
                current=src.select_mobile_candidate_catalog_revision(root/runner.target,head,"reselect-current",prior["selection_sha256"])
                self.assertEqual(current["selected_revision_sha256"],head)

    def test_moc_future_clock_and_tampered_board_rejected(self):
        from scripts import p30_multisource_review_lkg as src
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"_isolated_review").mkdir(mode=0o700)
            doc,raw,manifest=self.stage(root)
            with self.assertRaisesRegex(ValueError,"OD_BOARD_FUTURE_SNAPSHOT_RETAIN_LKG_HOLD"):
                src._build_open_data_review_board([(raw,hashlib.sha256(raw).hexdigest())],
                    datetime.fromisoformat(manifest["as_of"])-timedelta(minutes=1))
            for key,value in (("source_ready",True),("native_get",1),("published_delta",1),
                              ("catalogue","https://data.gov.tw/dataset/10045")):
                edited=src._mobile_export_json({**doc,key:value})
                with self.assertRaisesRegex(ValueError,"OD_BOARD_SNAPSHOT_BINDING_HOLD"):
                    src._build_open_data_review_board([(edited,hashlib.sha256(edited).hexdigest())],
                        datetime.fromisoformat(manifest["as_of"]))

    def test_moc_same_observation_conflict_and_downshift_keep_catalog(self):
        runner=MobilePinnedListCandidateCatalogTest()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"_isolated_review").mkdir(mode=0o700)
            self.stage(root)
            initial=runner.store(root)
            self.assertEqual(initial.returncode,0,initial.stderr)
            old=json.loads(initial.stdout)["revision_sha256"]
            self.stage(root,minute=1,venue="更新場館")
            result=runner.store(root,old)
            self.assertEqual(result.returncode,0,result.stderr)
            head=json.loads(result.stdout)["revision_sha256"]
            self.stage(root,minute=1,venue="不一致")
            self.assertIn("MOBILE_CANDIDATE_SOURCE_DOWNSHIFT_HOLD",runner.store(root,head).stderr)
            self.stage(root,minute=0)
            self.assertIn("MOBILE_CANDIDATE_SOURCE_DOWNSHIFT_HOLD",runner.store(root,head).stderr)
            self.assertEqual(runner.readback(root,head).returncode,0)


class Moc6478RetainedCatalogSourceBinding(unittest.TestCase):
    """Readback must validate first revision provenance just like appended revisions."""
    def test_root_readback_rejects_unbound_member_or_duplicate_source(self):
        from scripts import p30_multisource_review_lkg as src
        runner=MobilePinnedListCandidateCatalogTest()
        fixture=Moc6478ExistingCandidateCatalog()
        for alteration in ("foreign-declared-source","duplicate-declared-source","malformed-pin","source-without-any-row"):
            with self.subTest(alteration=alteration), tempfile.TemporaryDirectory() as d:
                root=Path(d);(root/"_isolated_review").mkdir(mode=0o700)
                fixture.stage(root)
                first=runner.store(root)
                self.assertEqual(first.returncode,0,first.stderr)
                pin=json.loads(first.stdout)["revision_sha256"]
                self.assertEqual(runner.readback(root,pin).returncode,0)
                dbpath=root/runner.target
                with contextlib.closing(sqlite3.connect(dbpath)) as db,db:
                    payload,clock_raw=db.execute(
                        "SELECT payload,source_clocks FROM snapshot WHERE snapshot_sha256=?",(pin,)).fetchone()
                    board=json.loads(payload)
                    clocks=json.loads(clock_raw)
                    if alteration=="foreign-declared-source":
                        board["inputs"][0]["source_id"]="TAIPEI121340"
                        clocks["TAIPEI121340"]=clocks.pop("MOC6478")
                    elif alteration=="duplicate-declared-source":
                        board["inputs"].append(copy.deepcopy(board["inputs"][0]))
                        board["coverage"].update(sources=2,input_rows=2,expired_rows=1)
                    elif alteration=="malformed-pin":
                        board["inputs"][0]["list_sha256"]="not-a-digest"
                    else:
                        board["inputs"].append({**board["inputs"][0],"source_id":"TAIPEI121340"})
                        clocks["TAIPEI121340"]=clocks["MOC6478"]
                        board["coverage"]["sources"]=2
                        # Two active members from MOC, zero expired: no row
                        # can substantiate the advertised second source.
                        extra=copy.deepcopy(board["cards"][0])
                        extra["members"][0].update(record_id="MOC6478:moc-b",source_event_id="moc-b")
                        extra["group_id"]=src._gov_od_hash("fixture-extra")
                        board["cards"].append(extra)
                        board["coverage"].update(input_rows=2,display_cards=2,retained_source_rows=2)
                    candidate=src._mobile_export_json(board)
                    digest=hashlib.sha256(candidate).hexdigest()
                    clock_bytes=src._mobile_export_json(clocks)
                    new_pin=src._mobile_candidate_revision(None,digest,clock_bytes,None)
                    db.execute("UPDATE snapshot SET snapshot_sha256=?,payload_sha256=?,payload=?,source_clocks=?",
                               (new_pin,digest,candidate,clock_bytes))
                    db.execute("UPDATE candidate_head SET snapshot_sha256=?",(new_pin,))
                before=dbpath.read_bytes()
                denied=runner.readback(root,new_pin)
                self.assertNotEqual(denied.returncode,0,denied.stdout)
                self.assertIn("MOBILE_CANDIDATE_SOURCE_BINDING_HOLD",denied.stderr)
                self.assertEqual(dbpath.read_bytes(),before)


    def test_declared_source_may_have_only_expired_rows(self):
        from scripts import p30_multisource_review_lkg as src
        fixture=Moc6478FileListReview()
        moc=fixture.review([fixture.row("moc-active")])
        ce=CultureExpress151940FileOnlyTest()
        original=json.dumps([ce.row("ce-expired",StartDate="2026-12-01",EndDate="2026-12-29")],
                            ensure_ascii=False).encode()
        earlier=datetime(2026,12,12,10,tzinfo=timezone.utc)
        expired=src.cultureexpress_151940_list_review(raw=original,list_sha256=hashlib.sha256(original).hexdigest(),
                 catalogue=ce.catalogue,observed_at=earlier,as_of=earlier)
        raws=[src._mobile_export_json(doc) for doc in (moc,expired)]
        board=src._build_open_data_review_board([(r,hashlib.sha256(r).hexdigest()) for r in raws],fixture.evaluated)
        self.assertEqual(board["coverage"]["expired_rows"],1)
        self.assertEqual(board["coverage"]["sources"],2)
        raw=src._mobile_export_json(board)
        self.assertEqual(src._mobile_candidate_validated_board(raw,hashlib.sha256(raw).hexdigest()),board)


class Moc6478DirectOriginalMvpTest(unittest.TestCase):
    """First product Catalog from blank scratch: no source ledger or transport."""
    def setUp(self):
        import os
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.original_dir = self.root / "original"
        self.original_dir.mkdir(mode=0o700)
        self.manifest = self.original_dir / "manifest.json"
        self.raw = self.original_dir / "moc.json"
        self.target = self.root / "_isolated_review/.eventradar-v3-candidate/catalog.db"
        self.fixture = Moc6478FileListReview()
        self.net = patch("urllib.request.urlopen", side_effect=AssertionError("network prohibited"))
        self.net.start()
        self.addCleanup(self.net.stop)

    def stage(self, rows=None, *, raw=None, minute=0):
        body = raw if raw is not None else json.dumps(rows, ensure_ascii=False).encode()
        self.raw.write_bytes(body)
        self.raw.chmod(0o600)
        manifest = {"catalogue": self.fixture.catalogue, "list_file": self.raw.name,
                    "list_sha256": hashlib.sha256(body).hexdigest(),
                    "observed_at": (self.fixture.observed+timedelta(minutes=minute)).isoformat(),
                    "as_of": (self.fixture.evaluated+timedelta(minutes=minute)).isoformat()}
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        self.manifest.chmod(0o600)
        return manifest

    def store(self, manifest, expected=None):
        from scripts import p30_multisource_review_lkg as src
        with patch.object(src.Path, "cwd", return_value=self.root):
            return src.write_mobile_candidate_catalog(
                manifest, self.target, expected, city_original_manifest=self.manifest,
                moc_original=True)

    def readback(self, expected):
        from scripts import p30_multisource_review_lkg as src
        with patch.object(src.Path, "cwd", return_value=self.root):
            return src.read_mobile_candidate_catalog(self.target, expected)

    def state(self, revision):
        with contextlib.closing(sqlite3.connect(self.target.as_uri()+"?mode=ro",uri=True)) as db:
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone(),("ok",))
            return db.execute("SELECT payload FROM snapshot WHERE snapshot_sha256=?",(revision,)).fetchone()[0]

    def test_blank_product_db_and_direct_pinned_input(self):
        self.assertFalse(self.target.exists())
        m = self.stage([self.fixture.row("moc-a"), self.fixture.row("moc-b", "場館二")])
        receipt = self.store(m)
        self.assertEqual(receipt["decision"],"MOBILE_LIST_ONLY_CANDIDATE_STORED")
        rev = receipt["revision_sha256"]
        data = json.loads(self.state(rev))
        self.assertEqual({m["record_id"] for c in data["cards"] for m in c["members"]},
                         {"MOC6478:moc-a","MOC6478:moc-b"})
        self.assertFalse(receipt["production_authority"])
        self.assertEqual((receipt["native_get"],receipt["source_claims"],receipt["published_delta"]),(0,0,0))
        self.assertEqual(self.readback(rev)["candidate_sha256"],receipt["candidate_sha256"])
        self.assertEqual(self.store(m,rev)["revision_sha256"],rev)
        self.assertEqual(self.store(m,rev)["decision"],"MOBILE_LIST_ONLY_CANDIDATE_READBACK")

    def test_update_existing_uid_and_preserve_prior(self):
        m = self.stage([self.fixture.row("moc-a")])
        first = self.store(m)["revision_sha256"]
        old = self.state(first)
        m = self.stage([self.fixture.row("moc-a", "新場館"), self.fixture.row("moc-b","場館二")],minute=1)
        second = self.store(m,first)["revision_sha256"]
        self.assertNotEqual(first,second)
        self.assertEqual(self.state(first),old)
        data = json.loads(self.state(second))
        self.assertEqual(len(data["cards"]),2)
        self.assertEqual(self.readback(second)["revision_sha256"],second)

    def test_empty_corrupt_duplicates_invalid_clock_keep_lkg(self):
        m = self.stage([self.fixture.row("moc-a"),self.fixture.row("moc-b","場館二")])
        first = self.store(m)["revision_sha256"]
        old = self.state(first)
        invalid = self.fixture.row("moc-a")
        invalid["showInfo"][0]["time"]="2026/02/30 10:00:00"
        for rows,raw in (([],None),(None,b"{broken"),([self.fixture.row("moc-a"),self.fixture.row("moc-a")],None),
                         ([invalid,self.fixture.row("moc-b","場館二")],None)):
            with self.subTest(rows=rows,raw=raw):
                m = self.stage(rows,raw=raw,minute=1)
                with self.assertRaises(ValueError):
                    self.store(m,first)
                self.assertEqual(self.readback(first)["revision_sha256"],first)
                self.assertEqual(self.state(first),old)

    def test_wrong_source_digest_and_wrong_catalogue_no_db(self):
        m = self.stage([self.fixture.row("moc-a")])
        for modified in ({**m,"list_sha256":"0"*64},{**m,"catalogue":"https://data.gov.tw/dataset/10045"}):
            with self.assertRaises(ValueError):
                self.store(modified)
            self.assertFalse(self.target.exists())

    def test_scope_mixed_or_missing_original_rejected(self):
        from scripts import p30_multisource_review_lkg as src
        m=self.stage([self.fixture.row("moc-a")])
        with patch.object(src.Path,"cwd",return_value=self.root):
            for kw in ({"moc_original":True},{"moc_original":True,"culture_original":True,"city_original_manifest":self.manifest},
                       {"moc_original":True,"city_input_quality":{},"city_original_manifest":self.manifest}):
                with self.assertRaisesRegex(ValueError,"MOBILE_MOC_ORIGINAL_SCOPE_HOLD"):
                    src.write_mobile_candidate_catalog(m,self.target,None,**kw)
        self.assertFalse(self.target.exists())

    def test_cli_manifest_pin_and_existing_catalog(self):
        import contextlib, io, sys
        self.stage([self.fixture.row("moc-a")])
        from scripts import p30_multisource_review_lkg as src
        args=[str(Path(src.__file__).resolve()),"--open-data-review-board","--mobile-catalog",
              "--mobile-moc6478-original","--input",str(self.manifest),"--output",str(self.target)]
        with patch.object(src.Path,"cwd",return_value=self.root):
            for extra in ([],["--mobile-moc6478-manifest-sha256","0"*64]):
                stdout,stderr=io.StringIO(),io.StringIO()
                with patch.object(sys,"argv",args+extra),contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                    try:
                        status=src.main()
                    except SystemExit as exc:
                        status=exc.code
                self.assertNotEqual(status,0)
                self.assertFalse(self.target.exists())
            pin=hashlib.sha256(self.manifest.read_bytes()).hexdigest()
            stdout,stderr=io.StringIO(),io.StringIO()
            with patch.object(sys,"argv",args+["--mobile-moc6478-manifest-sha256",pin]),contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                status=src.main()
            self.assertEqual(status,0,stderr.getvalue())
            out=json.loads(stdout.getvalue())
            self.assertEqual(out["independent_manifest_sha256"],pin)
            self.assertEqual(out["source_claims"],0)
            self.assertTrue(self.target.is_file())

    def test_direct_input_selected_json_digest_and_prior(self):
        from scripts import p30_multisource_review_lkg as src
        first=self.store(self.stage([self.fixture.row("moc-a")]))
        p=first["revision_sha256"]
        self.assertEqual(hashlib.sha256(self.state(p)).hexdigest(),first["candidate_sha256"])
        with patch.object(src.Path,"cwd",return_value=self.root):
            selector=src.select_mobile_candidate_catalog_revision(self.target,p,"migrate","EMPTY")
        second=self.store(self.stage([self.fixture.row("moc-a","新場館")],minute=1),p)
        n=second["revision_sha256"]
        self.assertEqual(hashlib.sha256(self.state(n)).hexdigest(),second["candidate_sha256"])
        with patch.object(src.Path,"cwd",return_value=self.root):
            back=src.select_mobile_candidate_catalog_revision(
                self.target,n,"prior",second["candidate_selection_sha256"])
            self.assertEqual(back["selected_revision_sha256"],p)
            self.assertEqual(back["selected_board_sha256"],first["candidate_sha256"])
        self.assertFalse(back["production_authority"])
        self.assertEqual((back["native_get"],back["source_claims"],back["published_delta"]),(0,0,0))


class Moc6478BoardCategoryRetention(unittest.TestCase):
    """R05: retain source category as REVIEW metadata, never FIELD authority."""
    def board(self, category="6", minute=0):
        from scripts import p30_multisource_review_lkg as core
        from datetime import timedelta
        f=Moc6478FileListReview()
        item=f.row("moc-cat")
        item["category"]=category
        doc=f.review([item], observed_at=f.observed+timedelta(minutes=minute),
                     as_of=f.evaluated+timedelta(minutes=minute))
        raw=core._mobile_export_json(doc)
        clocks={}
        board=core._build_open_data_review_board([(raw,hashlib.sha256(raw).hexdigest())],
                     f.evaluated+timedelta(minutes=minute),candidate_clocks=clocks)
        return core,board,clocks

    def validated(self, core, board):
        raw=core._mobile_export_json(board)
        return core._mobile_candidate_validated_board(raw,hashlib.sha256(raw).hexdigest())

    def delta(self, core, before, after):
        a,b=map(core._mobile_export_json,(before,after))
        return core.diff_open_data_review_boards(prior_raw=a,prior_sha256=hashlib.sha256(a).hexdigest(),
               candidate_raw=b,candidate_sha256=hashlib.sha256(b).hexdigest())

    def test_category_retained_and_review_only(self):
        core,board,clocks=self.board()
        card=board["cards"][0]; member=card["members"][0]
        self.assertEqual(member.get("source_category"),"6")
        self.assertEqual((card["price"],card["showtimes"],card["detail"]),("UNKNOWN","UNKNOWN","HOLD"))
        self.assertEqual(board["independently_accepted_fields"],0)
        self.assertFalse(board["commit_permitted"])
        self.assertEqual(self.validated(core,board),board)
        core._mobile_candidate_clock_bindings(board,core._mobile_export_json(clocks))

    def test_category_change_is_review_diff(self):
        core,a,_=self.board("6"); _,b,_=self.board("1",1)
        result=self.delta(core,a,b)
        self.assertEqual(result["counts"]["fields_changed"],1)
        self.assertEqual(result["changes"][0]["changed_fields"],["source_category"])
        ra,rb=map(core._mobile_export_json,(a,b))
        html=core.render_open_data_review_preview(rb,hashlib.sha256(rb).hexdigest(),
                prior_raw=ra,prior_sha256=hashlib.sha256(ra).hexdigest())
        self.assertIn("來源類別".encode(),html)

    def test_unknown_category_not_invented(self):
        core,board,_=self.board("NOT_A_CATEGORY")
        self.assertNotIn("source_category",board["cards"][0]["members"][0])
        self.assertEqual(self.validated(core,board),board)

    def test_invalid_category_rejected_at_board_readback(self):
        core,board,_=self.board()
        for invalid in (True,6,"<script>","999",None):
            tampered=copy.deepcopy(board)
            tampered["cards"][0]["members"][0]["source_category"]=invalid
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError,"OD_PREVIEW_SOURCE_CATEGORY_HOLD"):
                self.validated(core,tampered)

    def test_legacy_boards_unchanged_and_new_evidence_distinct(self):
        core,a,_=self.board("6"); _,b,_=self.board("6",1)
        for board in (a,b):
            board["cards"][0]["members"][0].pop("source_category",None)
            self.assertEqual(self.validated(core,board),board)
        self.assertEqual(self.delta(core,a,b)["counts"]["unchanged"],1)
        _,new,_=self.board("6",2)
        self.assertEqual(self.delta(core,b,new)["changes"][0]["changed_fields"],["source_category"])


class Moc6478BoardCategoryCatalogIntegration(unittest.TestCase):
    """Only existing public Catalog candidate APIs; no payload extraction/export."""
    def test_category_update_revision_and_selection_readback(self):
        from scripts import p30_multisource_review_lkg as core
        f=Moc6478DirectOriginalMvpTest()
        f.setUp()
        try:
            item=f.fixture.row("moc-category")
            item["category"]="6"
            a=f.store(f.stage([item]))
            head=a["revision_sha256"]
            with patch.object(core.Path,"cwd",return_value=f.root):
                sel=core.select_mobile_candidate_catalog_revision(f.target,head,"migrate","EMPTY")
            item["category"]="1"
            b=f.store(f.stage([item],minute=1),head)
            new=b["revision_sha256"]
            self.assertNotEqual(new,head)
            self.assertNotEqual(a["candidate_sha256"],b["candidate_sha256"])
            self.assertEqual(f.readback(new)["candidate_sha256"],b["candidate_sha256"])
            with patch.object(core.Path,"cwd",return_value=f.root):
                prior=core.select_mobile_candidate_catalog_revision(f.target,new,"prior",b["candidate_selection_sha256"])
            self.assertEqual(prior["selected_revision_sha256"],head)
            self.assertEqual(prior["selected_board_sha256"],a["candidate_sha256"])
            self.assertFalse(prior["production_authority"])
            self.assertEqual((prior["native_get"],prior["source_claims"],prior["published_delta"]),(0,0,0))
        finally:
            f.doCleanups()

    def test_category_disappearance_not_invented_in_diff(self):
        f=Moc6478BoardCategoryRetention()
        core,a,_=f.board("6")
        _,b,_=f.board("NOT_A_CATEGORY",1)
        self.assertEqual(f.delta(core,a,b)["changes"][0]["changed_fields"],["source_category"])
        self.assertNotIn("source_category",b["cards"][0]["members"][0])
