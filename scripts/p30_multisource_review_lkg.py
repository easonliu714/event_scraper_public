"""Deterministic two-source REVIEW/LKG bridge; never a native GET or Publisher.

Ports independently developed TaiNEX #217 and FamiTicket #221 source-reader
contracts to the existing main candidate Core. Source-reader records are
historical, reconstructed observations, NOT independently reattested HTML.
No field is promoted to formal ACCEPTED; exhibition periods are not showtimes.
"""
from __future__ import annotations

from dataclasses import dataclass

import argparse
import contextlib
import os
import secrets
import sqlite3
import stat
import time
import base64
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from scripts import p30_venue02bo_tainex_exhibition as tainex
from scripts import p30_l9dc_famiticket_teca as famiticket
from scripts.p30_candidate_review_pipeline import build_candidate_dataset
from scripts.p30_tainex_archived_native_bridge import (
    SOURCE_CLASS as NATIVE_AUDIT_CLASS, archived_inputs,
    inspect_archived_native, validate_archived_prior,
)

HOLD = "HARD_HOLD_NO_PUBLICATION"
# Both reused readers are 2026-11-02 historical observations, not live adapters.
# The next local midnight is an upper bound, NOT a native evidence timestamp.
# Reject later caller-supplied clocks rather than laundering a replay into a
# newer LKG revision; fresh source data requires a separately attested adapter.
HISTORICAL_REPLAY_END_UTC = datetime(2026, 11, 2, 16, 0, tzinfo=timezone.utc)
REGISTRY = {
    "tainex": {"module": tainex, "platform_id": "TAINEX",
               "platform": "台北南港展覽館", "gate": "P30-VENUE-02BO",
               "expected_decision": "REVIEW", "expected_fields": 6,
               "namespace": "event", "source_pr": 217,
               "replay_clock": "2026-11-02T06:57:00+08:00"},
    "famiticket": {"module": famiticket, "platform_id": "FAMITICKET",
                   "platform": "FamiTicket", "gate": "P30-L9-DC",
                   "expected_decision": "REVIEW_WITH_HOLD", "expected_fields": 9,
                   "namespace": "Home/Activity/Info", "source_pr": 221,
                   "replay_clock": "2026-11-02T06:55:00+08:00"},
}


def utc(value):
    if not isinstance(value, str):
        raise ValueError("OBSERVED_AT_MISSING_HOLD")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("OBSERVED_AT_TIMEZONE_HOLD")
    return t.astimezone(timezone.utc)


def inspect_one(packet, as_of):
    """Reuse exact legacy source readers, then enforce a common role boundary."""
    if not isinstance(packet, dict) or packet.get("source") not in REGISTRY:
        raise ValueError("UNREGISTERED_SOURCE_HOLD")
    spec = REGISTRY[packet["source"]]
    obs = packet.get("observation")
    observed_at = packet.get("observed_at")
    seen_at = utc(observed_at)
    if seen_at > as_of:
        raise ValueError("FUTURE_OBSERVATION_HOLD")
    if seen_at >= HISTORICAL_REPLAY_END_UTC:
        raise ValueError("HISTORICAL_REPLAY_CLOCK_ESCALATION_HOLD")
    # A caller cannot backdate or advance the old reconstructed observation
    # within the historical day to replace a retained LKG. This clock is a
    # fixed replay reference, NOT an independently attested HTTP timestamp.
    if seen_at != utc(spec["replay_clock"]):
        raise ValueError("HISTORICAL_REPLAY_CLOCK_BINDING_HOLD")
    inspected = spec["module"].inspect(obs, observed_at)
    if (inspected.get("decision") != spec["expected_decision"]
            or inspected.get("acceptedFields") != 0
            or inspected.get("goldenAccepted") != 0
            or inspected.get("published") is not False
            or inspected.get("releaseState") != HOLD):
        raise ValueError("SOURCE_READER_ROLE_OR_IDENTITY_HOLD")
    fields = inspected.get("candidateFields")
    if not isinstance(fields, list) or len(fields) != spec["expected_fields"]:
        raise ValueError("SOURCE_FIELD_COUNT_HOLD")
    if (not isinstance(obs, dict) or obs.get("list_url") != spec["module"].LIST
            or obs.get("list_detail_href") != spec["module"].DETAIL
            or obs.get("detail_url") != spec["module"].DETAIL):
        raise ValueError("LIST_DETAIL_IDENTITY_HOLD")
    if any(not isinstance(f, dict) or f.get("decision") != "REVIEW"
           or f.get("observed_at") != observed_at or
           f.get("source") not in (spec["module"].DETAIL, spec["module"].LIST)
           for f in fields):
        raise ValueError("SOURCE_FIELD_PROVENANCE_HOLD")
    # A ticket product, presale or exhibition period cannot be promoted into
    # a showtime, available inventory or general minimum admission price.
    if any(f.get("role") in ("SHOW_START", "TICKET_SESSION_ID",
                             "EVENT_GENERAL_ADMISSION_MIN_PRICE")
           for f in fields):
        raise ValueError("UNAUTHORIZED_FIELD_ROLE_HOLD")
    u = urlsplit(spec["module"].DETAIL)
    if u.scheme != "https" or u.query or u.fragment:
        raise ValueError("DETAIL_NAMESPACE_HOLD")
    prefix = "/" + spec["namespace"] + "/"
    if not u.path.startswith(prefix):
        raise ValueError("DETAIL_NAMESPACE_HOLD")
    event_id = u.path[len(prefix):]
    if not event_id or "/" in event_id:
        raise ValueError("SOURCE_ID_HOLD")
    # Only the exact original source-reader's same-ID title is carried into
    # the review card. Optional PWA fields stay unknown until role acceptance.
    title = obs["detail_title"]
    candidate = {
        "title": title, "url": spec["module"].DETAIL,
        "platform": spec["platform"], "type": "展覽",
        "scraped_at": observed_at, "date": "未確認",
        "location": "未確認", "price": "未確認",
        "_candidate": {
            "scope": "CANDIDATE_PREVIEW_ONLY",
            "decision": "REVIEW_WITH_HOLD",
            "platform_id": spec["platform_id"],
            "source_event_id": event_id,
            "record_id": spec["platform_id"] + ":" + spec["namespace"] + ":" + event_id,
            "source_class": "HISTORICAL_SOURCE_READER_REPLAY",
            "sources": [spec["module"].LIST, spec["module"].DETAIL],
            "hold_reasons": [
                "SOURCE_READER_NOT_INDEPENDENT_NATIVE_ATTESTATION",
                "HISTORICAL_OBSERVATION_NOT_CURRENT_SOURCE",
                "EXHIBITION_PERIOD_NOT_SHOW_START",
                "TICKET_SESSION_AND_GENERAL_MIN_PRICE_NOT_ACCEPTED",
            ],
            "field_evidence": {},
            "formal_field_pass": False, "golden_accepted": False,
            "published": False, "ticket_session_id": None, "inventory": None,
        },
    }
    return {"candidate": candidate, "gate": spec["gate"],
            "source_pr": spec["source_pr"],
            "source_reader_fields": fields,
            "source_reader_decision": inspected["decision"],
            "freshness": "HISTORICAL_REPLAY_ONLY",
            "native_http_attested": False}


def validate_prior_binding(row, as_of):
    """Reject forged/stale historical LKG even if the generic preview schema accepts it."""
    meta = row["_candidate"]
    # Both historical source constructors emit the exact HOLD decision.
    # The generic REVIEW schema alone cannot attest historical authority.
    if (meta.get("scope") != "CANDIDATE_PREVIEW_ONLY"
            or meta.get("decision") != "REVIEW_WITH_HOLD"):
        raise ValueError("PRIOR_LKG_SOURCE_BINDING_HOLD")
    if meta.get("source_class") == NATIVE_AUDIT_CLASS:
        validate_archived_prior(row, as_of)
        return
    specs = [spec for spec in REGISTRY.values()
             if spec["platform_id"] == meta.get("platform_id")]
    if len(specs) != 1:
        raise ValueError("PRIOR_LKG_SOURCE_BINDING_HOLD")
    spec = specs[0]
    detail = spec["module"].DETAIL
    url = urlsplit(detail)
    event_id = url.path[len("/" + spec["namespace"] + "/"):]
    required_holds = {
        "SOURCE_READER_NOT_INDEPENDENT_NATIVE_ATTESTATION",
        "HISTORICAL_OBSERVATION_NOT_CURRENT_SOURCE",
        "EXHIBITION_PERIOD_NOT_SHOW_START",
        "TICKET_SESSION_AND_GENERAL_MIN_PRICE_NOT_ACCEPTED",
    }
    if (row.get("url") != detail or row.get("title") != spec["module"].TITLE
            or row.get("platform") != spec["platform"]
            or row.get("type") != "展覽"
            or meta.get("source_event_id") != event_id
            or meta.get("record_id") != (
                spec["platform_id"] + ":" + spec["namespace"] + ":" + event_id)
            or meta.get("source_class") != "HISTORICAL_SOURCE_READER_REPLAY"
            or meta.get("sources") != [spec["module"].LIST, detail]
            or not required_holds.issubset(set(meta.get("hold_reasons", [])))
            or meta.get("field_evidence") != {}
            or any(row.get(k) != "未確認" for k in ("date", "price", "location"))
            or utc(row["scraped_at"]) > as_of
            or utc(row["scraped_at"]) >= HISTORICAL_REPLAY_END_UTC
            or utc(row["scraped_at"]) != utc(spec["replay_clock"])):
        raise ValueError("PRIOR_LKG_SOURCE_BINDING_HOLD")



class _RawPairHTML(HTMLParser):
    """Parse visible source LIST links and DETAIL headings only.

    Hidden DOM cannot attest identity. Supplied bytes remain UNATTESTED,
    with no native HTTP, field acceptance, LKG or publication authority.
    """
    _VOID = frozenset(("area", "base", "br", "col", "embed", "hr",
                       "img", "input", "link", "meta", "param", "source",
                       "track", "wbr"))
    _NON_RENDERED = frozenset(("script", "style", "noscript", "template"))
    _HIDDEN_CLASSES = frozenset(("hidden", "sr-only", "visually-hidden",
                                 "d-none", "display-none", "invisible",
                                 "is-hidden", "ng-hide"))

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.headings, self.stack = [], [], []
        self.blocked_stack = []
        self.declared_bases = []

    @classmethod
    def _not_visible(cls, tag, attrs):
        attributes = dict(attrs)
        if tag in cls._NON_RENDERED or "hidden" in attributes or "inert" in attributes:
            return True

        def hides(name, value):
            value = value or ""
            if name == "aria-hidden":
                return value.strip().lower() == "true"
            if name == "class":
                return bool(set(value.lower().split()) & cls._HIDDEN_CLASSES)
            return bool(re.search(
                r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|"
                r"content-visibility\s*:\s*hidden)\b",
                value, flags=re.IGNORECASE,
            ))

        hidden = False
        for name in ("aria-hidden", "class", "style"):
            states = {hides(name, value) for key, value in attrs if key == name}
            if len(states) > 1:
                raise ValueError("RAW_VISIBILITY_ATTRIBUTE_CONFLICT_HOLD")
            hidden = hidden or True in states
        return hidden

    def handle_starttag(self, tag, attrs):
        if tag == "base":
            self.declared_bases.extend(value for name, value in attrs if name == "href")
        if self.blocked_stack:
            # Track EVERY non-void descendant while a hidden parent is open.
            # Otherwise an inner </div> can expose forged LIST/DETAIL identity.
            if tag not in self._VOID:
                self.blocked_stack.append(tag)
            return
        if self._not_visible(tag, attrs):
            # Void hidden elements do not create a blocking subtree.
            if tag not in self._VOID:
                self.blocked_stack.append(tag)
            return
        if tag == "a":
            hrefs = [value for name, value in attrs if name == "href"]
            # HTML permits recovery from duplicate attributes, but choosing
            # a later href can attest a different event from the first.
            if len(hrefs) > 1:
                raise ValueError("RAW_ANCHOR_DUPLICATE_HREF_HOLD")
            self.stack.append((tag, hrefs[0] if hrefs else None, []))
        elif tag in ("h1", "h2", "h3"):
            self.stack.append((tag, None, []))

    def handle_startendtag(self, tag, attrs):
        # A hidden non-void HTML tag cannot establish an immediate closing
        # boundary from self-closing syntax. Do not expose following content
        # by accepting HTMLParser's synthetic start/end pair.
        if tag not in self._VOID and (self.blocked_stack or self._not_visible(tag, attrs)):
            raise ValueError("RAW_HIDDEN_NONVOID_SELFCLOSE_HOLD")
        super().handle_startendtag(tag, attrs)

    def handle_data(self, data):
        if not self.blocked_stack:
            for item in self.stack:
                item[2].append(data)

    def handle_endtag(self, tag):
        if self.blocked_stack:
            if tag in self.blocked_stack:
                while self.blocked_stack:
                    if self.blocked_stack.pop() == tag:
                        break
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                kind, href, chunks = self.stack.pop(i)
                value = " ".join("".join(chunks).split())
                if kind == "a":
                    self.links.append((href, value))
                else:
                    self.headings.append(value)
                break

    def list_link_url(self, listing_url, href):
        """Do not infer relative event edges under an unverified document base."""
        if not isinstance(href, str):
            return None
        if self.declared_bases and self.declared_bases != [listing_url]:
            # A different or ambiguous base may change what a relative edge
            # identifies. Explicit HTTPS edges still pass the existing exact
            # source host and event namespace checks.
            return href if href.startswith("https://") else None
        return urljoin(listing_url, href)


def _raw_source_detail_id(spec, detail_url):
    """Validate a source-local event ID, not a caller-asserted ticket identity.

    Unlike historical frozen readers, this isolated raw-byte adapter accepts
    additional IDs under the exact official host and source-specific namespace.
    No HTTP origin, freshness, field, LKG, or publication authority is granted.
    """
    if not isinstance(detail_url, str):
        raise ValueError("RAW_DETAIL_ID_NAMESPACE_HOLD")
    try:
        actual = urlsplit(detail_url)
        expected = urlsplit(spec["module"].DETAIL)
        prefix = "/" + spec["namespace"] + "/"
        if (actual.scheme != "https" or actual.netloc != expected.netloc
                or actual.username is not None or actual.password is not None
                or actual.port is not None or actual.query or actual.fragment
                or not actual.path.startswith(prefix)
                or detail_url != "https://" + expected.netloc + actual.path):
            raise ValueError("RAW_DETAIL_ID_NAMESPACE_HOLD")
        event_id = actual.path[len(prefix):]
        pattern = (r"[0-9]{1,8}" if spec["platform_id"] == "TAINEX"
                   else r"[A-Za-z0-9_-]{16,256}")
        if not re.fullmatch(pattern, event_id, flags=re.ASCII):
            raise ValueError("RAW_DETAIL_ID_NAMESPACE_HOLD")
        return event_id
    except (ValueError, TypeError) as exc:
        raise ValueError("RAW_DETAIL_ID_NAMESPACE_HOLD") from exc


def inspect_raw_pair(packet, as_of):
    """Parse caller-supplied raw LIST/DETAIL bytes without claiming HTTP provenance.

    The raw bytes and clock are not an independently attested native capture.
    Never merge this result into accepted fields or REVIEW LKG. A separate
    source collector must preserve original bytes and prove origin, timing,
    source-specific policy and cross-host Claim before any promotion.
    """
    if not isinstance(packet, dict) or packet.get("source") not in REGISTRY:
        raise ValueError("RAW_SOURCE_ALLOWLIST_HOLD")
    spec = REGISTRY[packet["source"]]
    list_url, detail_url = spec["module"].LIST, packet.get("detail_url")
    if packet.get("list_url") != list_url:
        raise ValueError("RAW_URL_EXACT_HOLD")
    event_id = _raw_source_detail_id(spec, detail_url)
    if not isinstance(packet.get("observed_at"), str):
        raise ValueError("RAW_CLOCK_MISSING_HOLD")
    seen = utc(packet["observed_at"])
    if as_of.tzinfo is None or as_of.utcoffset() is None or seen > as_of.astimezone(timezone.utc):
        raise ValueError("RAW_CLOCK_FUTURE_HOLD")
    bodies, parsed = [], []
    for role in ("list", "detail"):
        encoded = packet.get(role + "_html_b64")
        if not isinstance(encoded, str):
            raise ValueError("RAW_BODY_MISSING_HOLD")
        try:
            raw = base64.b64decode(encoded, validate=True)
            if not 0 < len(raw) <= 1048576 or b"\x00" in raw:
                raise ValueError("RAW_BODY_SIZE_OR_BINARY_HOLD")
            html = raw.decode("utf-8", errors="strict")
        except (ValueError, UnicodeError, base64.binascii.Error) as exc:
            raise ValueError("RAW_BODY_ENCODING_HOLD") from exc
        p = _RawPairHTML()
        p.feed(html)
        p.close()
        bodies.append({"role": role.upper(), "sha256": hashlib.sha256(raw).hexdigest(),
                       "bytes": len(raw)})
        parsed.append(p)
    exact_links = [
        label for href, label in parsed[0].links
        if parsed[0].list_link_url(list_url, href) == detail_url
    ]
    # Title is derived from the actual supplied LIST bytes, never from
    # caller metadata or the frozen historical single-event constants.
    if len(exact_links) != 1 or not 0 < len(exact_links[0]) <= 200:
        raise ValueError("RAW_LIST_EXACT_ID_TITLE_HOLD")
    title = exact_links[0]
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in title):
        raise ValueError("RAW_LIST_EXACT_ID_TITLE_HOLD")
    if parsed[1].headings.count(title) != 1:
        raise ValueError("RAW_DETAIL_EXACT_TITLE_HOLD")
    return {
        "source": packet["source"], "record_id": spec["platform_id"] + ":" +
        spec["namespace"] + ":" + event_id, "source_event_id": event_id,
        "list_url": list_url, "detail_url": detail_url,
        "source_title_unattested": title, "raw_bodies": bodies,
        "observed_at_claimed": packet["observed_at"],
        "decision": "REVIEW_RAW_PAIR_IDENTITY_ONLY",
        "source_authority": "CALLER_SUPPLIED_UNATTESTED_BYTES",
        "source_time_authority": "UNATTESTED",
        "raw_html_retention_verified": False, "native_http_attested": False,
        "accepted_fields": 0, "lkg_promoted": False, "published": False,
        "commit_permitted": False,
    }


def _raw_archive_directory(repo_root, archive_id):
    """Return an isolated unique archive path, never a formal or shared path."""
    if not isinstance(archive_id, str) or not re.fullmatch(
            r"[a-z0-9][a-z0-9_-]{0,63}", archive_id, flags=re.ASCII):
        raise ValueError("RAW_ARCHIVE_ID_HOLD")
    root = Path(repo_root).resolve(strict=True)
    isolated = root / "_isolated_review"
    if isolated.is_symlink():
        raise ValueError("RAW_ARCHIVE_SYMLINK_HOLD")
    isolated.mkdir(exist_ok=True)
    base = isolated / "raw_pairs"
    if base.is_symlink():
        raise ValueError("RAW_ARCHIVE_SYMLINK_HOLD")
    base.mkdir(exist_ok=True)
    if not base.resolve().is_relative_to(root) or base.resolve() == root:
        raise ValueError("RAW_ARCHIVE_ISOLATION_HOLD")
    target = base / archive_id
    if target.is_symlink():
        raise ValueError("RAW_ARCHIVE_SYMLINK_HOLD")
    return target


def verify_raw_pair_archive(repo_root, archive_id, as_of):
    """Independently read back exact retained bytes; HTTP origin remains UNATTESTED."""
    target = _raw_archive_directory(repo_root, archive_id)
    if not target.is_dir() or target.is_symlink():
        raise ValueError("RAW_ARCHIVE_MISSING_HOLD")
    names = {"list.html", "detail.html", "manifest.json"}
    if {p.name for p in target.iterdir()} != names:
        raise ValueError("RAW_ARCHIVE_MEMBER_SET_HOLD")
    if any((target / name).is_symlink() for name in names):
        raise ValueError("RAW_ARCHIVE_SYMLINK_HOLD")
    try:
        raw_manifest = (target / "manifest.json").read_bytes()
        if len(raw_manifest) > 8192:
            raise ValueError("RAW_ARCHIVE_MANIFEST_SIZE_HOLD")
        manifest = json.loads(raw_manifest.decode("utf-8"))
        if not isinstance(manifest, dict) or manifest.get("kind") != (
                "EVENTRADAR_ISOLATED_RAW_PAIR_RETENTION_V1"):
            raise ValueError("RAW_ARCHIVE_MANIFEST_HOLD")
        if manifest.get("archive_id") != archive_id:
            raise ValueError("RAW_ARCHIVE_ID_MISMATCH_HOLD")
        if (manifest.get("native_http_attested") is not False
                or manifest.get("source_authority") != "CALLER_SUPPLIED_UNATTESTED_BYTES"
                or manifest.get("commit_permitted") is not False
                or manifest.get("published") is not False
                or manifest.get("accepted_fields") != 0):
            raise ValueError("RAW_ARCHIVE_AUTHORITY_HOLD")
        packet = {key: manifest[key] for key in
                  ("source", "list_url", "detail_url", "observed_at")}
        for role in ("list", "detail"):
            raw = (target / (role + ".html")).read_bytes()
            packet[role + "_html_b64"] = base64.b64encode(raw).decode("ascii")
        inspected = inspect_raw_pair(packet, as_of)
        if (manifest.get("record_id") != inspected["record_id"]
                or manifest.get("raw_bodies") != inspected["raw_bodies"]):
            raise ValueError("RAW_ARCHIVE_HASH_OR_ID_HOLD")
    except (OSError, UnicodeError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("RAW_ARCHIVE_UNREADABLE_HOLD") from exc
    return {
        "archive_id": archive_id,
        "record_id": inspected["record_id"],
        "raw_bodies": inspected["raw_bodies"],
        "manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "raw_html_retention_verified": True,
        "native_http_attested": False,
        "source_authority": "CALLER_SUPPLIED_UNATTESTED_BYTES",
        "independently_accepted_fields": 0,
        "lkg_promoted": False,
        "commit_permitted": False,
        "published": False,
    }


def archive_raw_pair(packet, *, repo_root, archive_id, as_of):
    """Persist exact supplied LIST/DETAIL bytes in a new isolated directory.

    This closes the missing *byte-retention mechanism*, not the independent
    HTTP provenance/Claim Gate. A future authorized collector must attest
    source response, rate budget and cross-host Claim separately. Never GET.
    """
    import os
    inspected = inspect_raw_pair(packet, as_of)
    target = _raw_archive_directory(repo_root, archive_id)
    try:
        target.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("RAW_ARCHIVE_REPLAY_OR_COLLISION_HOLD") from exc
    manifest = {
        "kind": "EVENTRADAR_ISOLATED_RAW_PAIR_RETENTION_V1",
        "archive_id": archive_id,
        "source": packet["source"],
        "list_url": inspected["list_url"],
        "detail_url": inspected["detail_url"],
        "observed_at": packet["observed_at"],
        "record_id": inspected["record_id"],
        "raw_bodies": inspected["raw_bodies"],
        "source_authority": "CALLER_SUPPLIED_UNATTESTED_BYTES",
        "native_http_attested": False,
        "accepted_fields": 0,
        "commit_permitted": False,
        "published": False,
    }
    for role in ("list", "detail"):
        raw = base64.b64decode(packet[role + "_html_b64"], validate=True)
        # Exclusive creation and fsync prevent silently replacing evidence.
        with (target / (role + ".html")).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    encoded = (json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")) + "\n").encode("utf-8")
    with (target / "manifest.json").open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    return verify_raw_pair_archive(repo_root, archive_id, as_of)


def plan(packets, *, previous=None, as_of, archived_native=None, raw_pairs=None):
    """Pure multi-source REVIEW merge, with fail-closed non-destructive LKG."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("CLOCK_TIMEZONE_HOLD")
    now = as_of.astimezone(timezone.utc)
    if not isinstance(packets, list) or len(packets) > 2000:
        raise ValueError("SOURCE_INPUT_CAP_HOLD")
    if previous is None:
        previous = []
    if not isinstance(previous, list):
        raise ValueError("PRIOR_LKG_SCHEMA_HOLD")
    prior, prior_report = build_candidate_dataset(previous)
    if prior_report["rejectedRows"] or len(prior) != len(previous):
        raise ValueError("PRIOR_LKG_INTEGRITY_HOLD")
    # The generic candidate Core may intentionally strip unsupported keys.
    # For a durable LKG input, silent sanitization would conceal a forged
    # field receipt or publication claim. Require exact canonical round-trip.
    for raw_row, old_row in zip(previous, prior):
        if raw_row != old_row:
            raise ValueError("PRIOR_LKG_NONCANONICAL_HOLD")
        validate_prior_binding(old_row, now)
    receipts, rejected = [], []
    for index, packet in enumerate(packets):
        try:
            receipts.append(inspect_one(packet, now))
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            rejected.append({"index": index, "reason": str(exc)})
    # Historical official native audit JSON, SHA-pinned to two independent
    # earlier GitHub artifacts. Original HTML was NOT retained; REVIEW only.
    if archived_native is None:
        archived_native = []
    if not isinstance(archived_native, list) or len(archived_native) > 2:
        raise ValueError("ARCHIVED_NATIVE_INPUT_CAP_HOLD")
    native_receipts, native_ids = [], set()
    for index, item in enumerate(archived_native):
        try:
            if not isinstance(item, dict):
                raise ValueError("ARCHIVED_NATIVE_INPUT_HOLD")
            receipt = inspect_archived_native(
                item.get("id"), item.get("audit_bytes"), now)
            record_id = receipt["candidate"]["_candidate"]["record_id"]
            # Only validated SHA-pinned receipts can occupy the identity.
            # The exported evidence list and the qualified count must agree.
            if record_id in native_ids:
                raise ValueError("ARCHIVED_NATIVE_DUPLICATE_ID_HOLD")
            native_ids.add(record_id)
            native_receipts.append(receipt)
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            rejected.append({"index": "native:" + str(index), "reason": str(exc)})
    # Raw HTML parsing is a real adapter capability, but caller-supplied
    # bytes cannot establish origin or retention. Do not add these records to
    # REVIEW LKG or independently accepted fields without a separate Gate.
    if raw_pairs is None:
        raw_pairs = []
    if not isinstance(raw_pairs, list) or len(raw_pairs) > 20:
        raise ValueError("RAW_PAIR_INPUT_CAP_HOLD")
    raw_pair_reviews, raw_groups, raw_rejected = [], {}, {}
    for index, pair in enumerate(raw_pairs):
        try:
            parsed_pair = inspect_raw_pair(pair, now)
            raw_groups.setdefault(parsed_pair["record_id"], []).append((index, parsed_pair))
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            raw_rejected[index] = str(exc)
    for group in raw_groups.values():
        first = group[0][1]
        # Identical receipts deduplicate as before. If any body hash, title
        # or claimed observation differs, do not choose evidence by arrival.
        if any(parsed != first for _, parsed in group[1:]):
            for index, _ in group:
                raw_rejected[index] = "RAW_PAIR_CONFLICTING_ID_HOLD"
            continue
        raw_pair_reviews.append(first)
        for index, _ in group[1:]:
            raw_rejected[index] = "RAW_PAIR_DUPLICATE_ID_HOLD"
    rejected.extend({"index": "raw:" + str(index), "reason": reason}
                    for index, reason in sorted(raw_rejected.items()))
    candidates, quality = build_candidate_dataset(
        [r["candidate"] for r in receipts + native_receipts])
    if quality["rejectedRows"]:
        rejected.extend({"index": x["index"], "reason": ",".join(x["reasons"])}
                        for x in quality["rejected"])
    # Keep the source reader's role/value/URL/observed_at receipts in the
    # isolated plan. The generic PWA Core deliberately drops unsupported
    # roles; these receipts are REVIEW only, not native HTML attestation.
    qualified_ids = {x["_candidate"]["record_id"] for x in candidates}
    source_receipts, audited_ids = [], set()
    for receipt in receipts:
        meta = receipt["candidate"]["_candidate"]
        record_id = meta["record_id"]
        if record_id not in qualified_ids or record_id in audited_ids:
            continue
        audited_ids.add(record_id)
        fields = receipt["source_reader_fields"]
        encoded = json.dumps(fields, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")
        source_receipts.append({
            "record_id": record_id,
            "source_gate": receipt["gate"],
            "source_pr": receipt["source_pr"],
            "source_reader_decision": receipt["source_reader_decision"],
            "source_reader_fields": fields,
            "source_reader_fields_sha256": hashlib.sha256(encoded).hexdigest(),
            "native_http_attested": False,
            "formal_field_accepted": False,
        })
    source_receipts.sort(key=lambda x: x["record_id"])
    old = {(x["_candidate"]["platform_id"], x["_candidate"]["source_event_id"]): x
           for x in prior}
    merged = dict(old)
    added = changed = unchanged = retained = 0
    for candidate in candidates:
        key = (candidate["_candidate"]["platform_id"],
               candidate["_candidate"]["source_event_id"])
        before = merged.get(key)
        if before is None:
            merged[key] = candidate
            added += 1
        elif utc(candidate["scraped_at"]) > utc(before["scraped_at"]):
            merged[key] = candidate
            changed += 1
        else:
            unchanged += 1
    retained = sum(key not in {(x["_candidate"]["platform_id"],
                                x["_candidate"]["source_event_id"]) for x in candidates}
                   for key in old)
    rows = [merged[k] for k in sorted(merged)]
    return {
        "kind": "EVENTRADAR_MULTISOURCE_HISTORICAL_REVIEW_LKG_V1",
        "decision": "REVIEW_ONLY" if candidates else "HOLD_NO_VALID_NEW_SOURCE",
        "source_reader_qualified": len({
            r["candidate"]["_candidate"]["record_id"] for r in receipts
            if r["candidate"]["_candidate"]["record_id"] in qualified_ids
        }),
        "archived_native_receipt_qualified": len({
            r["candidate"]["_candidate"]["record_id"] for r in native_receipts
            if r["candidate"]["_candidate"]["record_id"] in qualified_ids
        }),
        "source_platforms": sorted({x["_candidate"]["platform_id"] for x in candidates}),
        "source_gates": sorted({r["gate"] for r in receipts + native_receipts}),
        "new_review": added, "changed_review": changed,
        "unchanged_review": unchanged, "retained_lkg": retained,
        "review_rows": rows, "rejected": rejected,
        "raw_pair_reviews_unattested": raw_pair_reviews,
        "raw_pair_identity_parsed_unattested": len(raw_pair_reviews),
        "source_review_receipts": source_receipts,
        "archived_native_receipts": [
            {k: v for k, v in r.items() if k != "candidate"}
            for r in native_receipts
            if r["candidate"]["_candidate"]["record_id"] in qualified_ids
        ],
        "source_review_field_count": sum(
            len(x["source_reader_fields"]) for x in source_receipts),
        "independent_native_detail_new": 0,
        "independently_accepted_fields": 0,
        "published_delta": 0, "native_get": 0,
        "cross_host_cas_attested": False,
        "commit_permitted": False, "scheduler_enabled": False,
        "formal_data_mutated": False,
        "release_state": HOLD,
    }


def _isolated_snapshot_path(path, repo_root, *, boundary_error):
    """Bind local REVIEW snapshots to the real repository isolation directory."""
    root = Path(repo_root).resolve()
    allowed = root / "_isolated_review"
    # Resolving a symlinked isolation root before testing containment would
    # redefine the trusted boundary. Reject it before any read or write.
    if allowed.is_symlink() or allowed.resolve() != allowed:
        raise ValueError("ISOLATED_ROOT_SYMLINK_HOLD")
    target = Path(path).resolve()
    if not target.is_relative_to(allowed) or target == allowed:
        raise ValueError(boundary_error)
    return target


_ISOLATED_SNAPSHOT_MAX_BYTES = 10_000_000


def write_isolated(plan_data, out, repo_root):
    """Atomic local artifact only; explicitly NOT a cross-host CAS/claim."""
    import os
    import tempfile
    target = _isolated_snapshot_path(
        out, repo_root, boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    if plan_data.get("commit_permitted") is not False:
        raise ValueError("PUBLICATION_AUTHORITY_HOLD")
    data = (json.dumps(plan_data, ensure_ascii=False, indent=2, sort_keys=True)
            + "\n").encode("utf-8")
    if len(data) > _ISOLATED_SNAPSHOT_MAX_BYTES:
        # Never replace the last usable snapshot with one restart cannot load.
        raise ValueError("ISOLATED_SNAPSHOT_SIZE_HOLD")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".review-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return hashlib.sha256(data).hexdigest()


def load_previous_snapshot(path, expected_sha256, repo_root):
    """Load a SHA-pinned isolated LKG snapshot; never treat it as global CAS."""
    target = _isolated_snapshot_path(
        path, repo_root, boundary_error="PRIOR_SNAPSHOT_ISOLATION_HOLD")
    if (not isinstance(expected_sha256, str)
            or len(expected_sha256) != 64
            or any(c not in "0123456789abcdef" for c in expected_sha256)):
        raise ValueError("PRIOR_SNAPSHOT_SHA_FORMAT_HOLD")
    try:
        if target.stat().st_size > _ISOLATED_SNAPSHOT_MAX_BYTES:
            raise ValueError("PRIOR_SNAPSHOT_SIZE_HOLD")
        with target.open("rb") as stream:
            raw = stream.read(_ISOLATED_SNAPSHOT_MAX_BYTES + 1)
    except OSError as exc:
        raise ValueError("PRIOR_SNAPSHOT_UNREADABLE_HOLD") from exc
    if len(raw) > _ISOLATED_SNAPSHOT_MAX_BYTES:
        raise ValueError("PRIOR_SNAPSHOT_SIZE_HOLD")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("PRIOR_SNAPSHOT_SHA_MISMATCH_HOLD")
    try:
        previous = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("PRIOR_SNAPSHOT_JSON_HOLD") from exc
    if (not isinstance(previous, dict)
            or previous.get("kind") != "EVENTRADAR_MULTISOURCE_HISTORICAL_REVIEW_LKG_V1"
            or previous.get("release_state") != HOLD
            or previous.get("decision") not in ("REVIEW_ONLY", "HOLD_NO_VALID_NEW_SOURCE")
            or any(previous.get(k) is not False for k in
                   ("commit_permitted", "scheduler_enabled", "formal_data_mutated",
                    "cross_host_cas_attested"))
            or any(type(previous.get(k)) is not int or previous[k] != 0
                   for k in ("native_get", "published_delta",
                             "independently_accepted_fields"))
            or not isinstance(previous.get("review_rows"), list)
            or len(previous["review_rows"]) > 2000):
        raise ValueError("PRIOR_SNAPSHOT_AUTHORITY_HOLD")
    rows = previous["review_rows"]
    ids = [r.get("_candidate", {}).get("record_id") for r in rows
           if isinstance(r, dict) and isinstance(r.get("_candidate"), dict)]
    if len(ids) != len(rows) or len(set(ids)) != len(ids):
        raise ValueError("PRIOR_SNAPSHOT_IDENTITY_HOLD")
    # plan() independently revalidates each retained row's source binding.
    return rows


# Public catalogue 7778, Tourism Administration. The published EventList XML
# distribution and the Portal detail record are separate authorities for the
# same EventID. This adapter accepts preserved files only, and never fetches.
_TOURISM_7778 = "https://data.gov.tw/dataset/7778"
_TOURISM_LICENSE = "https://data.gov.tw/license"
_TOURISM_ID = re.compile(r"Event_[A-Z0-9]{10}_[0-9]{6}")
_TOURISM_TZ = timezone(timedelta(hours=8))
_TOURISM_LIST_CAP = 24 * 1024 * 1024
_TOURISM_DETAIL_CAP = 2 * 1024 * 1024


def _tourism_read(path, cap):
    with Path(path).open("rb") as f:
        blob = f.read(cap + 1)
    if not blob or len(blob) > cap:
        raise ValueError("TOURISM_ORIGINAL_SIZE_HOLD")
    return blob


def _tourism_match_hash(raw, digest):
    if (not isinstance(raw, bytes) or not isinstance(digest, str)
            or hashlib.sha256(raw).hexdigest() != digest):
        raise ValueError("TOURISM_ORIGINAL_SHA_HOLD")


def _tourism_list_record(raw, event_id):
    from xml.etree import ElementTree as ET

    body = raw.decode("utf-8-sig", errors="strict")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", body, flags=re.I):
        raise ValueError("TOURISM_XML_DECLARATION_HOLD")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise ValueError("TOURISM_XML_SYNTAX_HOLD") from exc
    namespaces = ("https://media.taiwan.net.tw/standard/schema/2.0",
                  "https://media.taiwan.net.tw/standard/schema/2.1")
    ns = next(("{" + n + "}" for n in namespaces if root.tag == "{" + n + "}EventList"), None)
    if ns is None:
        raise ValueError("TOURISM_EVENTLIST_SCHEMA_HOLD")

    def one(node, tag, *, child=False):
        if node is None:
            raise ValueError("TOURISM_FIELD_HOLD:" + tag)
        matches = node.findall(ns + tag)
        if len(matches) != 1:
            raise ValueError("TOURISM_FIELD_HOLD:" + tag)
        if child:
            return matches[0]
        value = " ".join((matches[0].text or "").split())
        if not value or len(value) > 300 or len(matches[0]):
            raise ValueError("TOURISM_FIELD_HOLD:" + tag)
        # Every required label must carry visible evidence; a visible street
        # cannot compensate for a blank city or town. Preserve source spelling.
        if tag in ("EventName", "City", "Town", "StreetAddress") and not _ce_has_visible_label(value):
            raise ValueError("TOURISM_FIELD_HOLD:" + tag)
        return value

    events = one(root, "Events", child=True)
    rows = [r for r in events.findall(ns + "Event")
            if any((v.text or "").strip() == event_id for v in r.findall(ns + "EventID"))]
    if len(rows) != 1 or one(rows[0], "EventID") != event_id:
        raise ValueError("TOURISM_LIST_IDENTITY_HOLD")
    row = rows[0]
    def clock(node, tag):
        value = one(node, tag)
        pattern = (r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?"
                   r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")
        if not re.fullmatch(pattern, value) or value.endswith("-00:00"):
            raise ValueError("TOURISM_CLOCK_HOLD:" + tag)
        try:
            return utc(value)
        except (ValueError, OverflowError) as exc:
            raise ValueError("TOURISM_CLOCK_HOLD:" + tag) from exc

    addr = one(row, "PostalAddress", child=True)
    return {"title": one(row, "EventName"),
            "start": clock(row, "StartDateTime"), "end": clock(row, "EndDateTime"),
            "status": one(row, "EventStatus"), "updated": clock(row, "UpdateTime"),
            "venue": one(addr, "City") + one(addr, "Town") + one(addr, "StreetAddress"),
            "list_updated": clock(root, "UpdateTime")}


class _TourismDetail(_RawPairHTML):
    def __init__(self):
        super().__init__()
        self.visible = []
        self.first_level = []
        self.address_values = []
        self.status_values = []
        self.period_values = {"活動起始日期時間": [], "活動結束日期時間": []}
        self.period_structure_invalid = False
        self.status_structure_invalid = False
        self.address_structure_invalid = False
        self._dl_fields = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if self.blocked_stack:
            return
        if (self._dl_fields and self._dl_fields[-1]["field"] is None
                and self._dl_fields[-1]["term"] == "郵政地址" and tag != "dd"):
            self.address_structure_invalid = True
        if (self._dl_fields and self._dl_fields[-1]["field"] is None
                and self._dl_fields[-1]["term"] == "活動狀態" and tag != "dd"):
            self.status_structure_invalid = True
        if (self._dl_fields and self._dl_fields[-1]["field"] is None
                and self._dl_fields[-1]["term"] in self.period_values and tag != "dd"):
            self.period_structure_invalid = True
        if tag == "dl":
            if self._dl_fields and (self._dl_fields[-1]["field"] is not None
                                    or self._dl_fields[-1]["term"] == "郵政地址"):
                self.address_structure_invalid = True
            if self._dl_fields and self._dl_fields[-1]["term"] == "活動狀態":
                self.status_structure_invalid = True
            if self._dl_fields and self._dl_fields[-1]["term"] in self.period_values:
                self.period_structure_invalid = True
            self._dl_fields.append({"field": None, "term": None, "chunks": []})
        elif tag in ("dt", "dd") and self._dl_fields:
            frame = self._dl_fields[-1]
            if frame["field"] is not None or (tag == "dt" and frame["term"] == "郵政地址"):
                self.address_structure_invalid = True
            if tag == "dd" and frame["term"] is None:
                self.address_structure_invalid = True
            frame.update(field=tag, chunks=[])

    def handle_data(self, data):
        super().handle_data(data)
        if not self.blocked_stack and data.strip():
            self.visible.append(data.strip())
            if self._dl_fields and self._dl_fields[-1]["field"] is not None:
                self._dl_fields[-1]["chunks"].append(data.strip())
            elif self._dl_fields and self._dl_fields[-1]["term"] == "郵政地址":
                self.address_structure_invalid = True
            elif self._dl_fields and self._dl_fields[-1]["term"] == "活動狀態":
                self.status_structure_invalid = True
            elif self._dl_fields and self._dl_fields[-1]["term"] in self.period_values:
                self.period_structure_invalid = True

    def handle_endtag(self, tag):
        if not self.blocked_stack:
            if tag == "h1":
                self.first_level.extend(" ".join("".join(i[2]).split()) for i in self.stack if i[0] == "h1")
            if self._dl_fields:
                frame = self._dl_fields[-1]
                if frame["field"] is None and frame["term"] == "郵政地址":
                    self.address_structure_invalid = True
                if frame["field"] is None and frame["term"] == "活動狀態":
                    self.status_structure_invalid = True
                if frame["field"] is None and frame["term"] in self.period_values:
                    self.period_structure_invalid = True
                if tag in ("dt", "dd"):
                    if frame["field"] != tag:
                        self.address_structure_invalid = True
                    else:
                        value = " ".join(" ".join(frame["chunks"]).split())
                        if tag == "dt":
                            frame["term"] = value.rstrip("：:").strip()
                            if frame["term"] == "郵政地址" and len(self._dl_fields) != 1:
                                self.address_structure_invalid = True
                            if frame["term"] == "活動狀態" and len(self._dl_fields) != 1:
                                self.status_structure_invalid = True
                            if frame["term"] in self.period_values and len(self._dl_fields) != 1:
                                self.period_structure_invalid = True
                        else:
                            if frame["term"] == "郵政地址":
                                self.address_values.append(value)
                            if frame["term"] == "活動狀態":
                                self.status_values.append(value)
                            if frame["term"] in self.period_values:
                                self.period_values[frame["term"]].append(value)
                            frame["term"] = None
                    frame.update(field=None, chunks=[])
                elif tag == "dl":
                    if frame["field"] is not None or frame["term"] == "郵政地址":
                        self.address_structure_invalid = True
                    self._dl_fields.pop()
        super().handle_endtag(tag)


def _tourism_detail_bound(raw, event_id, rec):
    page = _TourismDetail()
    page.feed(raw.decode("utf-8-sig", errors="strict"))
    page.close()
    visible = " ".join(" ".join(page.visible).split())
    id_rows = re.findall(r"\bID\s*[:：]\s*(Event_[A-Z0-9]{10}_[0-9]{6})(?![A-Za-z0-9_])", visible, flags=re.I)
    if not id_rows or {v.lower() for v in id_rows} != {event_id.lower()} or page.first_level != [rec["title"]]:
        raise ValueError("TOURISM_DETAIL_IDENTITY_HOLD")
    # The public portal displays local minute precision. Never infer seconds,
    # individual sessions, prices, or title from unrelated navigation text.
    for label, key in [("活動起始日期時間", "start"), ("活動結束日期時間", "end")]:
        value = rec[key].astimezone(_TOURISM_TZ).strftime("%Y-%m-%d %H:%M")
        seen = page.period_values[label]
        if page.period_structure_invalid or not seen or set(seen) != {value}:
            raise ValueError("TOURISM_DETAIL_PERIOD_MISMATCH_HOLD")
    # Only a complete visible value paired with the exact structural term
    # qualifies. Text that resembles another role inside the value is data.
    address_pattern = r"(?:\d{3,6}\s*)?" + re.escape(rec["venue"])
    address_values_match = (bool(page.address_values)
                            and all(re.fullmatch(address_pattern, v) for v in page.address_values))
    # An explicitly malformed status with a complete exact address is a status
    # HOLD even if the shared structural parser also reports a generic error.
    if page.status_structure_invalid and address_values_match:
        raise ValueError("TOURISM_STATUS_NOT_CONFIRMED_HOLD")
    if page.address_structure_invalid or page._dl_fields or not address_values_match:
        raise ValueError("TOURISM_DETAIL_ADDRESS_MISMATCH_HOLD")
    status = {"EventScheduled": "活動照期舉行", "EventRescheduled": "活動改期"}.get(rec["status"])
    if (status is None or page.status_structure_invalid or not page.status_values
            or set(page.status_values) != {status}):
        raise ValueError("TOURISM_STATUS_NOT_CONFIRMED_HOLD")


_OPEN_DATA_DETAIL_HOLDS = frozenset({"NOT_ATTEMPTED", "NOT_AVAILABLE", "NOT_AUTHORIZED", "ACCESS_DENIED"})


def _open_data_detail_is_held(detail, detail_url, detail_hash, detail_hold):
    if detail_hold is None:
        return False  # Pair mode never falls back on missing or failed DETAIL.
    if not isinstance(detail_hold, str) or detail_hold not in _OPEN_DATA_DETAIL_HOLDS:
        raise ValueError("OPEN_DATA_DETAIL_HOLD_REASON_INVALID")
    if any(value is not None for value in (detail, detail_url, detail_hash)):
        raise ValueError("OPEN_DATA_LIST_ONLY_AMBIGUOUS_DETAIL_HOLD")
    return True


def _mark_open_data_list_only(result, reason, precision):
    row, = result["review_rows"]
    candidate = row["_candidate"]
    result.update(evidence_mode="LIST_ONLY", detail_decision="HOLD", detail_hold_reason=reason,
                  detail_sha256=None)
    # No DETAIL-dependent claim survives this explicit evidence mode.
    result.pop("detail_license", None)
    candidate.update(evidence_mode="LIST_ONLY", detail_decision="HOLD", detail_hold_reason=reason,
                     period_precision=precision,
                     field_evidence={"SourceID": "LIST_ONLY", "Title": "LIST_ONLY",
                                     "Location": "LIST_ONLY", "Period": "LIST_ONLY",
                                     "Category": "LIST_ONLY" if candidate.get("source_category") else "UNKNOWN",
                                     "Price": "UNKNOWN", "Showtimes": "UNKNOWN", "Detail": "HOLD"})
    return result


def tourism_7778_review(*, listing, event_id, as_of, list_sha256, detail=None,
                        detail_url=None, detail_sha256=None, detail_hold=None):
    """File-only candidate; input SHA pins prove byte identity, not acquisition."""
    if not isinstance(event_id, str) or not _TOURISM_ID.fullmatch(event_id):
        raise ValueError("TOURISM_ID_FORMAT_HOLD")
    expected = "https://media.taiwan.net.tw/zh-tw/portal/travel/details/" + event_id.lower()
    list_only = _open_data_detail_is_held(detail, detail_url, detail_sha256, detail_hold)
    if not list_only and detail_url != expected:
        raise ValueError("TOURISM_DETAIL_ORIGIN_HOLD")
    if (not isinstance(listing, bytes) or not 0 < len(listing) <= _TOURISM_LIST_CAP
            or (not list_only and (not isinstance(detail, bytes)
                                   or not 0 < len(detail) <= _TOURISM_DETAIL_CAP))):
        raise ValueError("TOURISM_ORIGINAL_SIZE_HOLD")
    _tourism_match_hash(listing, list_sha256)
    rec = _tourism_list_record(listing, event_id)
    # UpdateTime is the source's version stamp, not a request timestamp.
    if (not isinstance(as_of, datetime) or as_of.utcoffset() is None
            or not rec["start"] < rec["end"] or rec["end"] <= as_of
            or not rec["updated"] <= rec["list_updated"] <= as_of
            or as_of - rec["list_updated"] > timedelta(hours=48)):
        raise ValueError("TOURISM_EVENT_INACTIVE_OR_SNAPSHOT_STALE_HOLD")
    if rec["status"] not in ("EventScheduled", "EventRescheduled"):
        raise ValueError("TOURISM_STATUS_NOT_CONFIRMED_HOLD")
    if not list_only:
        _tourism_match_hash(detail, detail_sha256)
        _tourism_detail_bound(detail, event_id, rec)
    result = {
        "kind": "EVENTRADAR_TOURISM_7778_ISOLATED_REVIEW_V1",
        "decision": "REVIEW_ONLY", "release_state": HOLD, "source_ready": False,
        "commit_permitted": False, "formal_data_mutated": False,
        "native_get": 0, "published_delta": 0, "independently_accepted_fields": 0,
        "catalogue": _TOURISM_7778, "license": _TOURISM_LICENSE,
        "attribution": "資料來源：交通部觀光署，活動－觀光資訊資料庫",
        "input_authority": "PRESERVED_FILES_UNATTESTED_ACQUISITION",
        "list_sha256": list_sha256, "detail_sha256": detail_sha256,
        "list_source_updated_at": rec["list_updated"].isoformat(),
        "review_rows": [{
            "title": rec["title"], "location": rec["venue"], "date": "未確認",
            "price": "未確認", "url": _TOURISM_7778 if list_only else expected,
            "platform": "交通部觀光署開放資料", "type": "活動",
            "_candidate": {
                "record_id": "TOURISM7778:" + event_id,
                "source_event_id": event_id, "platform_id": "TOURISM7778",
                "scope": "CANDIDATE_PREVIEW_ONLY", "decision": "REVIEW_WITH_HOLD",
                "formal_field_pass": False, "published": False,
                "period_start_at": rec["start"].isoformat(),
                "period_end_at": rec["end"].isoformat(),
                "period_precision": "LIST_SECONDS_DETAIL_MINUTES",
                "showtimes_verified": False, "field_evidence": {
                    "Title": "LIST_DETAIL_EXACT", "Location": "LIST_DETAIL_EXACT",
                    "Period": "LIST_DETAIL_MINUTE_MATCH", "Price": "HOLD",
                },
            },
        }],
    }

    return _mark_open_data_list_only(result, detail_hold, "LIST_TIMESTAMP_PERIOD_ONLY") if list_only else result


# Documented government CSV distribution + publisher's separately linked
# detail. This path cannot fetch; the preview catalogue is not a raw LIST.
_NTPC_LIST = "https://data.ntpc.gov.tw/api/datasets/029e3fc2-1927-4534-8702-da7323be969b/csv"
_NTPC_CATALOGUE = "https://data.gov.tw/dataset/123038"
_NTPC_DETAIL = "https://www.ntpc.gov.tw/ch/home.jsp?id=31&dataserno="
_NTPC_SITE_LICENSE = "https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7"
_NTPC_ID = re.compile(r"[0-9a-f]{32}")
_NTPC_HEADERS = frozenset({"id", "title", "activeDate", "activeEndDate", "className",
                           "author", "place", "address", "aboutUrl", "modifiedDate"})


def _ntpc_day(v):
    if isinstance(v, str):
        v = v.strip()
        for rx, fmt in [(r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
                        (r"\d{1,2}/\d{1,2}/\d{4}", "%m/%d/%Y")]:
            if re.fullmatch(rx, v):
                return datetime.strptime(v, fmt).date()
    raise ValueError("NTPC_DATE_HOLD")


def _ntpc_candidate_review(*, listing, list_url, event_id, list_sha256, as_of,
                           detail=None, detail_url=None, detail_sha256=None, detail_hold=None):
    import csv
    import io

    list_only = _open_data_detail_is_held(detail, detail_url, detail_sha256, detail_hold)
    if (not isinstance(listing, bytes) or not 0 < len(listing) <= _TOURISM_LIST_CAP
            or (not list_only and (not isinstance(detail, bytes)
                                   or not 0 < len(detail) <= _TOURISM_DETAIL_CAP))):
        raise ValueError("NTPC_ORIGINAL_SIZE_HOLD")
    if not isinstance(event_id, str) or not _NTPC_ID.fullmatch(event_id):
        raise ValueError("NTPC_ID_FORMAT_HOLD")
    # The OAS defaults are page 0, size 100. Only an explicitly qualified first
    # page is accepted; never claim this gives coverage of the entire dataset.
    if (list_url != _NTPC_LIST + "?page=0&size=100"
            or (not list_only and detail_url != _NTPC_DETAIL + event_id)):
        raise ValueError("NTPC_SOURCE_URL_HOLD")
    _tourism_match_hash(listing, list_sha256)
    try:
        csv_rows = csv.DictReader(io.StringIO(listing.decode("utf-8-sig", "strict")), strict=True)
        headers = csv_rows.fieldnames or []
        required_headers = _NTPC_HEADERS - {"address", "aboutUrl", "className"} if list_only else _NTPC_HEADERS
        if len(headers) != len(set(headers)) or not required_headers <= set(headers):
            raise ValueError("NTPC_CSV_SCHEMA_HOLD")
        rows = list(csv_rows)
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("NTPC_CSV_PARSE_HOLD") from exc
    if not 0 < len(rows) <= 100 or any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError("NTPC_CSV_ROWS_HOLD")
    matches = [row for row in rows if row["id"] == event_id]
    if len(matches) != 1 or (not list_only and matches[0]["aboutUrl"].strip() != detail_url):
        raise ValueError("NTPC_LIST_DETAIL_IDENTITY_HOLD")
    row = matches[0]
    title, address, venue, category, author = (
        " ".join(row.get(key, "").split()) for key in ("title","address","place","className","author"))
    required = (title, venue, author) if list_only else (title, address, venue, category, author)
    if (not all(0 < len(v) <= 300 and _ce_has_visible_label(v) for v in required)
            or len(category) > 300 or author == "測試機關"):
        raise ValueError("NTPC_REQUIRED_FIELDS_HOLD")
    # Contact columns are not forwarded; do not leak email-shaped contact
    # details embedded inside otherwise eligible display labels either.
    email_shape = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
    if any(email_shape.search(v) for v in (title, venue)
           + (() if list_only else (address, category))):
        raise ValueError("NTPC_REQUIRED_FIELDS_HOLD")
    if list_only and email_shape.search(category):
        category = ""
    start, end, modified = (_ntpc_day(row[key]) for key in ("activeDate","activeEndDate","modifiedDate"))
    if not isinstance(as_of, datetime) or as_of.utcoffset() is None:
        raise ValueError("NTPC_REVIEW_CLOCK_HOLD")
    today = as_of.astimezone(_TOURISM_TZ).date()
    if end < max(start, today) or modified > today:
        raise ValueError("NTPC_EVENT_DATE_RANGE_HOLD")
    matched_address = False
    if not list_only:
        _tourism_match_hash(detail, detail_sha256)
        class _NTPCDetail(_TourismDetail):
            """Collect complete NTPC paired-detail location roles only."""

            def __init__(self):
                super().__init__()
                self.location_values = {name: [] for name in
                    ("活動場地", "活動地點", "場地", "活動地址", "地址")}
                self.location_structure_invalid = False
                self._last_location_frame = None

            def handle_starttag(self, tag, attrs):
                frame = self._dl_fields[-1] if self._dl_fields else None
                pending = frame is not None and frame["term"] in self.location_values
                field = frame["field"] if frame is not None else None
                super().handle_starttag(tag, attrs)
                if not self.blocked_stack:
                    if tag == "dd" and frame is not None and frame is self._last_location_frame and not pending:
                        self.location_structure_invalid = True
                    elif tag in ("dt", "dl"):
                        self._last_location_frame = None
                if not self.blocked_stack and pending:
                    if (field is None and tag != "dd") or (field is not None and tag in ("dt", "dd", "dl")):
                        self.location_structure_invalid = True

            def handle_data(self, data):
                if not self.blocked_stack and data.strip() and self._dl_fields:
                    frame = self._dl_fields[-1]
                    if frame["field"] is None and frame["term"] in self.location_values:
                        self.location_structure_invalid = True
                super().handle_data(data)

            def handle_endtag(self, tag):
                if not self.blocked_stack and self._dl_fields:
                    frame = self._dl_fields[-1]
                    if frame["field"] is None and frame["term"] in self.location_values:
                        self.location_structure_invalid = True
                    if tag == "dt" and frame["field"] == "dt":
                        label = " ".join(" ".join(frame["chunks"]).split()).rstrip("：:").strip()
                        if label in self.location_values and len(self._dl_fields) != 1:
                            self.location_structure_invalid = True
                    if frame["term"] in self.location_values and frame["field"] is not None:
                        if tag == "dd" and frame["field"] == "dd":
                            if len(self._dl_fields) != 1:
                                self.location_structure_invalid = True
                            self.location_values[frame["term"]].append(
                                " ".join(" ".join(frame["chunks"]).split()))
                            self._last_location_frame = frame
                        elif tag in ("dt", "dd", "dl"):
                            self.location_structure_invalid = True
                super().handle_endtag(tag)

        p = _NTPCDetail()
        p.feed(detail.decode("utf-8-sig", "strict"))
        p.close()
        if title not in p.first_level:
            raise ValueError("NTPC_DETAIL_TITLE_HOLD")
        # Preserve the original whitespace-insensitive comparison, but require
        # the complete value of an eligible structural role, never a prefix.
        keys = {name: {"".join(v.split()) for v in values}
                for name, values in p.location_values.items()}
        venue_roles = keys["活動場地"] | keys["場地"]
        address_roles = keys["活動地址"] | keys["地址"]
        generic_role = keys["活動地點"]
        if (p.location_structure_invalid or p._dl_fields
                or any(len(values) > 1 for values in (venue_roles, address_roles, generic_role))):
            raise ValueError("NTPC_DETAIL_LOCATION_HOLD")
        venue_key, address_key = "".join(venue.split()), "".join(address.split())
        matched_place = venue_key in venue_roles or venue_key in generic_role
        matched_address = address_key in address_roles or address_key in generic_role
        if not (matched_place or matched_address):
            raise ValueError("NTPC_DETAIL_LOCATION_HOLD")

    # Date-only API fields are not event times and a missing price is not free.
    # Detail location confirms either venue or address, not both. Do not copy
    # contact details, images, descriptions, linked downloads or third-party material.
    result = {
        "kind":"EVENTRADAR_NTPC_123038_ISOLATED_REVIEW_V1", "decision":"REVIEW_ONLY",
        "release_state":HOLD, "source_ready":False, "commit_permitted":False,
        "formal_data_mutated":False, "native_get":0, "published_delta":0,
        "independently_accepted_fields":0, "input_authority":"PRESERVED_FILES_UNATTESTED_ACQUISITION",
        "catalogue":_NTPC_CATALOGUE, "license":_TOURISM_LICENSE, "detail_license":_NTPC_SITE_LICENSE,
        "attribution":"資料來源：新北市政府研究發展考核委員會，政府近期活動",
        "list_url":list_url, "list_sha256":list_sha256, "detail_sha256":detail_sha256,
        "list_page_rows":len(rows), "list_source_updated_at":
          datetime.combine(modified, datetime.min.time(), tzinfo=_TOURISM_TZ).isoformat(),
        "review_rows":[{
            "title":title, "location":address if matched_address else venue, "date":"未確認",
            "price":"未確認", "type":"活動", "url":_NTPC_CATALOGUE if list_only else detail_url, "platform":"新北市政府開放資料",
            "_candidate":{
                "record_id":"NTPC123038:"+event_id, "source_event_id":event_id,
                "platform_id":"NTPC123038", "scope":"CANDIDATE_PREVIEW_ONLY",
                "decision":"REVIEW_WITH_HOLD","formal_field_pass":False,"published":False,
                "period_start_date":start.isoformat(), "period_end_date":end.isoformat(),
                "period_precision":"LIST_CALENDAR_DAYS_ONLY", "showtimes_verified":False,
                "source_category":category or None,
                "field_evidence":{"Title":"LIST_DETAIL_TITLE_MATCH",
                    "Location":"LIST_DETAIL_ADDRESS_MATCH" if matched_address else "LIST_DETAIL_VENUE_MATCH",
                    "Period":"LIST_ONLY","Price":"HOLD","Category":"LIST_ONLY"},
            },
        }],
    }

    return _mark_open_data_list_only(result, detail_hold, "LIST_CALENDAR_DAYS_ONLY") if list_only else result


def _open_data_file_review(source, manifest_path, *, municipal=False, list_only=False, output=None):
    detail_keys = ("detail_file", "detail_url", "detail_sha256")
    if list_only and any(k in source for k in detail_keys):
        raise ValueError("OPEN_DATA_LIST_ONLY_AMBIGUOUS_DETAIL_HOLD")
    if not list_only and "detail_hold_reason" in source:
        raise ValueError("OPEN_DATA_DETAIL_HOLD_REQUIRES_LIST_ONLY")
    names = ("list_file",) if list_only else ("list_file", "detail_file")
    if not all(isinstance(source.get(name), str) and source[name] for name in names):
        raise ValueError("TOURISM_ORIGINAL_FILE_REQUIRED")
    directory = manifest_path.resolve().parent
    inputs = []
    for name in names:
        requested = Path(source[name])
        if requested.name != source[name] or source[name] in (".", ".."):
            raise ValueError("TOURISM_ORIGINAL_MUST_BE_ADJACENT_HOLD")
        actual = directory / requested
        if actual.is_symlink() or not actual.is_file():
            raise ValueError("TOURISM_ORIGINAL_NOT_REGULAR_HOLD")
        inputs.append(actual)
    if output is not None:
        target = Path(output).resolve()
        if {manifest_path.resolve(), *inputs} & {target}:
            raise ValueError("OPEN_DATA_ORIGINAL_OUTPUT_COLLISION_HOLD")
    listing = _tourism_read(inputs[0], _TOURISM_LIST_CAP)
    extra = {"list_url": source["list_url"]} if municipal else {}
    if list_only:
        reason = source.get("detail_hold_reason", "NOT_ATTEMPTED")
        if not isinstance(reason, str) or reason not in _OPEN_DATA_DETAIL_HOLDS:
            raise ValueError("OPEN_DATA_DETAIL_HOLD_REASON_INVALID")
        extra["detail_hold"] = reason
    else:
        extra.update(detail=_tourism_read(inputs[1], _TOURISM_DETAIL_CAP),
                     detail_url=source["detail_url"], detail_sha256=source["detail_sha256"])
    collector = _ntpc_candidate_review if municipal else tourism_7778_review
    return collector(listing=listing, event_id=source["event_id"],
                     as_of=utc(source["as_of"]), list_sha256=source["list_sha256"], **extra)


def _write_tourism_lkg(result, output, root, expected_sha256):
    # Operates under the existing single local writer contract. No remote CAS.
    target = _isolated_snapshot_path(output, root, boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    if not target.exists():
        if expected_sha256 is not None:
            raise ValueError("TOURISM_PRIOR_SNAPSHOT_MISSING_HOLD")
        return write_isolated(result, output, root)
    raw = _tourism_read(target, _ISOLATED_SNAPSHOT_MAX_BYTES)
    _tourism_match_hash(raw, expected_sha256)
    try:
        prior = json.loads(raw)
        prior_row, = prior["review_rows"]
        new_row, = result["review_rows"]
        if (prior["kind"] != result["kind"] or prior["commit_permitted"] is not False
                or prior["native_get"] != 0 or prior["published_delta"] != 0
                or prior_row["_candidate"]["record_id"] != new_row["_candidate"]["record_id"]):
            raise ValueError
        old_seen = utc(prior["list_source_updated_at"])
        new_seen = utc(result["list_source_updated_at"])
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise ValueError("TOURISM_PRIOR_SNAPSHOT_BINDING_HOLD") from exc
    if result == prior:
        return expected_sha256
    old_list_only = prior.get("evidence_mode") == "LIST_ONLY"
    new_list_only = result.get("evidence_mode") == "LIST_ONLY"
    if new_list_only and not old_list_only:
        raise ValueError("OPEN_DATA_LKG_EVIDENCE_DOWNGRADE_HOLD")
    same_list_promotion = (old_list_only and not new_list_only and new_seen == old_seen
                           and result["list_sha256"] == prior.get("list_sha256"))
    if new_seen <= old_seen and not same_list_promotion:
        raise ValueError("TOURISM_NON_ADVANCING_REVISION_HOLD")
    return write_isolated(result, output, root)


_CE_CATALOGUE = "https://data.gov.tw/dataset/151940"
_CE_KIND = "EVENTRADAR_TAIPEI_151940_FILE_LIST_ONLY_V1"
_CE_CAP = 4 * 1024**2
_CE_MAX_ROWS = 5000
_CE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}", re.ASCII)
_CE_CONTACT = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+|(?:\+?886[- .]?)?0\d[() .-]*\d(?:[() .-]*\d){6,9}")


def _ce_safe_text(value, cap):
    if (not isinstance(value, str) or len(value) > cap * 2
            or any(ord(c) < 32 and c not in "\t\n\r" or 127 <= ord(c) <= 159
                   or 0xd800 <= ord(c) <= 0xdfff or 0x202a <= ord(c) <= 0x202e
                   or 0x2066 <= ord(c) <= 0x2069 for c in value)):
        return None
    v = " ".join(value.split())
    if not v or len(v) > cap or any(c in v for c in "<>") or _CE_CONTACT.search(v):
        return None
    return v


def _ce_has_visible_label(text):
    from unicodedata import category

    # Keep the original spelling, joiners and combining marks in valid labels.
    blank_glyphs = "\u115f\u1160\u2800\u3164\uffa0"
    return text is not None and any(
        category(char)[0] in "LNPS" and char not in blank_glyphs for char in text)


def _ce_day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}([-\/])\d{2}\1\d{2}", value):
        raise ValueError("CE_PERIOD_HOLD")
    return datetime.strptime(value.replace("/","-"), "%Y-%m-%d").date()


def _ce_json(raw):
    def unique_pairs(pairs):
        node = {}
        for key, value in pairs:
            if key in node:
                raise ValueError("CE_DUPLICATE_JSON_KEY_HOLD")
            node[key] = value
        return node
    def reject_constant(_):
        raise ValueError("CE_NON_JSON_NUMBER_HOLD")
    try:
        return json.loads(raw.decode("utf-8-sig", "strict"), object_pairs_hook=unique_pairs,
                          parse_constant=reject_constant)
    except (UnicodeError, RecursionError) as e:
        raise ValueError("CE_JSON_FORMAT_HOLD") from e


def cultureexpress_151940_list_review(*, raw, list_sha256, catalogue, observed_at, as_of,
                                     _unusable_list_ids=None):
    """File-only mapper for catalogue-declared fields, not an acquisition receipt."""
    if (catalogue != _CE_CATALOGUE or not isinstance(raw, bytes) or not 0 < len(raw) <= _CE_CAP
            or not isinstance(observed_at, datetime) or observed_at.utcoffset() is None
            or not isinstance(as_of, datetime) or as_of.utcoffset() is None
            or observed_at > as_of or as_of-observed_at > timedelta(days=2)):
        raise ValueError("CE_MANIFEST_CLOCK_OR_SIZE_HOLD")
    _tourism_match_hash(raw, list_sha256)
    rows = _ce_json(raw)
    if not isinstance(rows, list) or not 0 < len(rows) <= _CE_MAX_ROWS:
        raise ValueError("CE_UNVERIFIED_JSON_ENVELOPE_HOLD")
    today=as_of.astimezone(_TOURISM_TZ).date()
    parsed, seen, blocked = {}, set(), set()
    counts = {"input_rows":len(rows),"invalid_rows":0,"expired_rows":0,
              "duplicate_identical_rows":0,"ambiguous_ids":0,"candidate_rows":0,
              "category_present":0,"price_verified":0,"showtimes_verified":0}
    for row in rows:
        if not isinstance(row, dict):
            counts["invalid_rows"] += 1
            continue
        key = row.get("ID")
        # Do not silently coerce floats, booleans, case, padding or legacy IDs.
        if type(key) is int and 0 < key < 10**30:
            key = str(key)
        if (not isinstance(key,str) or not _CE_ID.fullmatch(key)
                or _ce_safe_text(key,96)!=key):
            counts["invalid_rows"] += 1
            continue
        duplicate = key in seen
        seen.add(key)
        try:
            title=_ce_safe_text(row.get("Caption"),160)
            venue=_ce_safe_text(row.get("Venue"),160)
            category=_ce_safe_text(row.get("Category"),80)
            if not _ce_has_visible_label(category):
                category=None
            begin,end=(_ce_day(row.get(k)) for k in ("StartDate","EndDate"))
            if not _ce_has_visible_label(title) or not _ce_has_visible_label(venue) or end<begin:
                raise ValueError("CE_REQUIRED_FIELD_HOLD")
        except ValueError:
            counts["invalid_rows"] += 1
            if _unusable_list_ids is not None:
                _unusable_list_ids.add(key)
            if duplicate:
                blocked.add(key)
            continue
        # Compare required evidence before filtering expired rows. Optional
        # Category cannot hide an otherwise identical LIST activity, and only
        # unanimous category evidence may be displayed.
        evidence=(title,venue,begin,end)
        if duplicate:
            prior=parsed.get(key)
            if not prior or prior[0]!=evidence or key in blocked:
                blocked.add(key)
            else:
                categories=prior[1]
                if category in categories:
                    counts["duplicate_identical_rows"]+=1
                categories.add(category)
        else:
            parsed[key]=(evidence,{category})
        if end<today:
            counts["expired_rows"] += 1
    candidates=[]
    for key, ((title,venue,begin,end),categories) in sorted(parsed.items()):
        if key in blocked or end<today:
            continue
        category=next(iter(categories)) if len(categories)==1 else None
        counts["category_present"] += category is not None
        row={"title":title,"location":venue,"date":"未確認","price":"未確認","type":"活動",
             "platform":"臺北市文化快遞","url":_CE_CATALOGUE,
             "_candidate":{"record_id":"TAIPEI151940:"+key,"source_event_id":key,
                 "platform_id":"TAIPEI151940","scope":"CANDIDATE_PREVIEW_ONLY",
                 "decision":"REVIEW_WITH_HOLD","formal_field_pass":False,"published":False,
                 "period_start_date":begin.isoformat(),"period_end_date":end.isoformat(),
                 "period_precision":"LIST_CALENDAR_DAYS_ONLY","source_category":category}}
        envelope={"review_rows":[row]}
        _mark_open_data_list_only(envelope,"NOT_ATTEMPTED","LIST_CALENDAR_DAYS_ONLY")
        row["_candidate"]["showtimes_verified"]=False
        candidates.append(row)
    if _unusable_list_ids is not None:
        _unusable_list_ids.update(blocked)
    counts["ambiguous_ids"]=len(blocked)
    counts["candidate_rows"]=len(candidates)
    if not candidates:
        raise ValueError("CE_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD")
    return {"kind":_CE_KIND,"catalogue":_CE_CATALOGUE,"license":_TOURISM_LICENSE,
            "attribution":"資料來源：臺北市政府文化局，臺北市政府文化局文化快遞資訊（政府資料開放授權條款第1版）",
            "decision":"REVIEW_ONLY","evidence_mode":"LIST_ONLY","detail_decision":"HOLD",
            "detail_hold_reason":"NOT_ATTEMPTED","detail_sha256":None,
            "input_authority":"PRESERVED_FILES_UNATTESTED_ACQUISITION",
            "list_sha256":list_sha256,"observed_at":observed_at.isoformat(),"as_of":as_of.isoformat(),
            "review_rows":candidates,"coverage":counts,"source_ready":False,"release_state":HOLD,
            "commit_permitted":False,"formal_data_mutated":False,"published_delta":0,"native_get":0,
            "independently_accepted_fields":0}


_MOC6478_CATALOGUE = "https://data.gov.tw/dataset/6478"
_MOC6478_KIND = "EVENTRADAR_MOC_6478_FILE_LIST_ONLY_V1"
_MOC6478_UID = re.compile(r"[A-Za-z0-9_-]{1,128}", re.ASCII)
_MOC6478_CAP = 20_000_000  # existing #243 MOC offline replay bound
_MOC6478_MAX_ROWS = 100_000
_MOC6478_CATEGORIES = frozenset(("1", "2", "3", "4", "5", "6", "7", "8",
                                 "11", "13", "14", "15", "17", "19", "200"))


def moc_6478_list_review(*, raw, list_sha256, catalogue, observed_at, as_of):
    """Generic file-only MOC LIST projection; not acquisition or DETAIL evidence.

    Keep a single unambiguous venue per UID. Separate UIDs at every venue may
    coexist; multi-venue UIDs need a later session-identity contract. No Board
    registration, native admission, write, or independently accepted FIELD.
    """
    if (catalogue != _MOC6478_CATALOGUE or type(raw) is not bytes
            or not 0 < len(raw) <= _MOC6478_CAP
            or not isinstance(observed_at, datetime) or observed_at.utcoffset() is None
            or not isinstance(as_of, datetime) or as_of.utcoffset() is None
            or not timedelta(0) <= as_of-observed_at <= timedelta(days=2)):
        raise ValueError("MOC6478_MANIFEST_CLOCK_OR_SIZE_HOLD")
    _tourism_match_hash(raw, list_sha256)
    rows = _ce_json(raw)
    if type(rows) is not list or not 0 < len(rows) <= _MOC6478_MAX_ROWS:
        raise ValueError("MOC6478_UNVERIFIED_JSON_ENVELOPE_HOLD")
    today = as_of.astimezone(_TOURISM_TZ).date()
    seen, blocked, parsed = set(), set(), {}
    counts = {"input_rows": len(rows), "invalid_rows": 0, "expired_rows": 0,
              "ambiguous_ids": 0, "candidate_rows": 0,
              "price_verified": 0, "showtimes_verified": 0}

    def title_of(row):
        aliases = [_ce_safe_text(row[k], 160) for k in ("title", "titile") if k in row]
        if (not aliases or any(not _ce_has_visible_label(v) for v in aliases)
                or len(set(aliases)) != 1):
            raise ValueError("MOC6478_TITLE_HOLD")
        return aliases[0]

    def session_clock(value):
        # Source-local literal only. Never turn the session into verified UTC.
        if value is None or value == "":
            return None
        if type(value) is not str or not re.fullmatch(
                r"[0-9]{4}([-\/])[0-9]{2}\1[0-9]{2} [0-9]{2}:[0-9]{2}(?::[0-9]{2})?", value):
            raise ValueError("MOC6478_SESSION_CLOCK_HOLD")
        fmt = "%Y-%m-%d %H:%M:%S" if len(value) == 19 else "%Y-%m-%d %H:%M"
        return datetime.strptime(value.replace("/", "-"), fmt)

    for item in rows:
        uid = item.get("UID") if type(item) is dict else None
        if (type(uid) is not str or not _MOC6478_UID.fullmatch(uid)
                or _CE_CONTACT.fullmatch(uid)):
            counts["invalid_rows"] += 1
            continue
        if uid in seen:
            # Same UID records cannot supersede each other even if identical.
            blocked.add(uid)
            continue
        seen.add(uid)
        try:
            title = title_of(item)
            begin, end = (_ce_day(item.get(k)) for k in ("startDate", "endDate"))
            if end < begin:
                raise ValueError("MOC6478_PERIOD_HOLD")
            if ("showInfo" in item and "showinfo" in item
                    and item["showInfo"] != item["showinfo"]):
                raise ValueError("MOC6478_SESSION_ALIAS_HOLD")
            sessions = item.get("showinfo", item.get("showInfo"))
            if type(sessions) is not list or not 0 < len(sessions) <= 500:
                raise ValueError("MOC6478_SESSION_SCHEMA_HOLD")
            venues = set()
            for session in sessions:
                if type(session) is not dict:
                    raise ValueError("MOC6478_SESSION_SCHEMA_HOLD")
                venue = _ce_safe_text(session.get("locationName"), 160)
                if not _ce_has_visible_label(venue):
                    raise ValueError("MOC6478_VENUE_HOLD")
                venues.add(venue)
                start, finish = (session_clock(session.get(k)) for k in ("time", "endTime"))
                if ((start is not None and not begin <= start.date() <= end)
                        or (finish is not None and not begin <= finish.date() <= end)
                        or (start is not None and finish is not None and finish < start)):
                    raise ValueError("MOC6478_SESSION_PERIOD_CONFLICT_HOLD")
            if len(venues) != 1:
                raise ValueError("MOC6478_MULTI_VENUE_UID_HOLD")
            category = item.get("category")
            category = category if type(category) is str and category in _MOC6478_CATEGORIES else None
            parsed[uid] = (title, next(iter(venues)), begin, end, category)
            if end < today:
                counts["expired_rows"] += 1
        except ValueError:
            counts["invalid_rows"] += 1
    candidates = []
    for uid, (title, venue, begin, end, category) in sorted(parsed.items()):
        if uid in blocked or end < today:
            continue
        row = {"title": title, "location": venue, "date": "未確認", "price": "未確認",
               "type": "活動", "platform": "文化部藝文活動", "url": _MOC6478_CATALOGUE,
               "_candidate": {"record_id": "MOC6478:" + uid, "source_event_id": uid,
                   "platform_id": "MOC6478", "scope": "CANDIDATE_PREVIEW_ONLY",
                   "decision": "REVIEW_WITH_HOLD", "formal_field_pass": False,
                   "published": False, "period_start_date": begin.isoformat(),
                   "period_end_date": end.isoformat(), "period_precision": "LIST_CALENDAR_DAYS_ONLY",
                   "source_category": category, "showtimes_verified": False}}
        _mark_open_data_list_only({"review_rows": [row]}, "NOT_ATTEMPTED", "LIST_CALENDAR_DAYS_ONLY")
        candidates.append(row)
    counts["ambiguous_ids"] = len(blocked)
    counts["candidate_rows"] = len(candidates)
    if not candidates:
        raise ValueError("MOC6478_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD")
    return {"kind": _MOC6478_KIND, "catalogue": _MOC6478_CATALOGUE, "license": _TOURISM_LICENSE,
            "attribution": "資料來源：文化部，藝文活動-所有類別（政府資料開放授權條款第1版）",
            "decision": "REVIEW_ONLY", "evidence_mode": "LIST_ONLY", "detail_decision": "HOLD",
            "detail_hold_reason": "NOT_ATTEMPTED", "detail_sha256": None,
            "input_authority": "PRESERVED_FILES_UNATTESTED_ACQUISITION",
            "list_sha256": list_sha256, "observed_at": observed_at.isoformat(),
            "as_of": as_of.isoformat(), "review_rows": candidates, "coverage": counts,
            "source_ready": False, "release_state": HOLD, "commit_permitted": False,
            "formal_data_mutated": False, "published_delta": 0, "native_get": 0,
            "independently_accepted_fields": 0}


_CITY121340_CATALOGUE="https://data.gov.tw/dataset/121340"
_CITY121340_KIND="EVENTRADAR_TAIPEI_121340_FILE_LIST_ONLY_V1"


def _city121340_period(start,end):
    # Catalogue gives field names, not a timezone or exact serialization.
    # Accept only unambiguous date-only pairs or timestamps with offsets.
    if all(isinstance(v,str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",v) for v in (start,end)):
        return "LIST_CALENDAR_DAYS_ONLY",_ce_day(start),_ce_day(end)
    # datetime.fromisoformat normalizes offset-minute overflow (e.g.
    # +08:60 becomes +09:00). Reject invalid literals before normalization.
    pattern=(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?"
             r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")
    if not all(isinstance(v,str) and re.fullmatch(pattern,v,re.ASCII) and not v.endswith("-00:00")
               for v in (start,end)):
        raise ValueError("CITY121340_PERIOD_SEMANTICS_HOLD")
    return "LIST_TIMESTAMP_PERIOD_ONLY",utc(start),utc(end)


def _city121340_required_text(value, cap):
    # Canonical Unicode spellings of the same source title/venue identify
    # the same event. Do not compatibility-fold, casefold or change IDs.
    from unicodedata import normalize
    safe = _ce_safe_text(value, cap)
    if safe is None:
        return None
    normalized = _ce_safe_text(normalize("NFC", safe), cap)
    return normalized if _ce_has_visible_label(normalized) else None


_CITY121340_COUNT_FIELDS = (
    "input_rows","id_present","title_present","location_present","period_present",
    "required_fields_complete","invalid_rows","expired_rows","ambiguous_ids",
    "duplicate_identical_rows","candidate_rows","price_verified","showtimes_verified",
)


def taipei_city_121340_list_review(*,raw,list_sha256,catalogue,observed_at,as_of,
                                  _retain_expired_evidence=False):
    """Map catalogue fields from a SHA-pinned local file; no native authority."""
    if (catalogue!=_CITY121340_CATALOGUE or not isinstance(raw,bytes) or not 0<len(raw)<=_CE_CAP
            or not isinstance(observed_at,datetime) or observed_at.utcoffset() is None
            or not isinstance(as_of,datetime) or as_of.utcoffset() is None
            or observed_at>as_of or as_of-observed_at>timedelta(days=2)):
        raise ValueError("CITY121340_MANIFEST_CLOCK_OR_SIZE_HOLD")
    _tourism_match_hash(raw,list_sha256)
    rows=_ce_json(raw)
    if not isinstance(rows,list) or not 1<=len(rows)<=50:
        raise ValueError("CITY121340_UNVERIFIED_JSON_ENVELOPE_OR_ROW_CAP_HOLD")
    today=as_of.astimezone(_TOURISM_TZ).date()
    accepted,invalid_ids,blocked={},set(),set()
    counts=dict.fromkeys(_CITY121340_COUNT_FIELDS,0)
    counts["input_rows"]=len(rows)
    for row in rows:
        if not isinstance(row,dict):
            counts["invalid_rows"]+=1
            continue
        key=row.get("DataSN")
        if type(key) is int and 0<key<10**30:
            key=str(key)
        valid=isinstance(key,str) and _CE_ID.fullmatch(key) is not None and _ce_safe_text(key,96)==key
        title=_city121340_required_text(row.get("title"),160)
        location=_city121340_required_text(row.get("地點"),160)
        try:
            precision,start,end=_city121340_period(row.get("活動開始時間"),row.get("活動結束時間"))
            if end<start:
                raise ValueError("CITY121340_INVERTED_PERIOD_HOLD")
            expired=(end<today if precision=="LIST_CALENDAR_DAYS_ONLY" else end<=as_of)
            period=True
        except (ValueError,OverflowError):
            period=False
        for label,present in (("id",valid),("title",bool(title)),("location",bool(location)),("period",period)):
            counts[label+"_present"]+=present
        if not (valid and title and location and period):
            counts["invalid_rows"]+=1
            if valid:
                invalid_ids.add(key)
            continue
        counts["required_fields_complete"]+=1
        evidence=(title,location,precision,start,end)
        if key in accepted:
            if accepted[key]==evidence:
                counts["duplicate_identical_rows"]+=1
            else:
                blocked.add(key)
        else:
            accepted[key]=evidence
        if expired:
            counts["expired_rows"]+=1
    blocked.update(set(accepted)&invalid_ids)
    # Only existing single-source catalog refreshes may carry an all-ended
    # evidence set into the board. No empty, invalid, repeated or ambiguous
    # row can be classified as expiry. The board will drop these from display
    # and the catalog diff still requires each missing prior period to be over.
    carry_expired=(_retain_expired_evidence and not blocked and not counts["invalid_rows"]
                   and len(accepted)==counts["expired_rows"]==len(rows))
    out=[]
    for key,(title,location,precision,start,end) in sorted(accepted.items()):
        is_day=precision=="LIST_CALENDAR_DAYS_ONLY"
        if key in blocked or (not carry_expired and (end<today if is_day else end<=as_of)):
            continue
        suffix="date" if is_day else "at"
        row={"title":title,"location":location,"date":"未確認","price":"未確認","type":"活動",
             "platform":"臺北市市政網站｜熱門活動","url":_CITY121340_CATALOGUE,
             "_candidate":{"record_id":"TAIPEI121340:"+key,"source_event_id":key,"platform_id":"TAIPEI121340",
                           "scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW_WITH_HOLD",
                           "formal_field_pass":False,"published":False,"showtimes_verified":False,
                           "period_start_"+suffix:start.isoformat(),"period_end_"+suffix:end.isoformat(),
                           "period_precision":precision}}
        _mark_open_data_list_only({"review_rows":[row]},"NOT_ATTEMPTED",precision)
        out.append(row)
    counts["ambiguous_ids"]=len(blocked)
    counts["candidate_rows"]=0 if carry_expired else len(out)
    if not out:
        raise ValueError("CITY121340_NO_ACTIVE_CANDIDATES_RETAIN_LKG_HOLD")
    return {"kind":_CITY121340_KIND,"catalogue":_CITY121340_CATALOGUE,"license":_TOURISM_LICENSE,
            "attribution":"資料來源：臺北市政府資訊局，臺北市市政網站整合平台之熱門活動（政府資料開放授權條款第1版）",
            "decision":"REVIEW_ONLY","evidence_mode":"LIST_ONLY","detail_decision":"HOLD",
            "detail_hold_reason":"NOT_ATTEMPTED","detail_sha256":None,
            "input_authority":"PRESERVED_FILES_UNATTESTED_ACQUISITION",
            "list_sha256":list_sha256,"observed_at":observed_at.isoformat(),"as_of":as_of.isoformat(),
            "review_rows":out,"coverage":counts,"source_ready":False,"release_state":HOLD,
            "commit_permitted":False,"formal_data_mutated":False,"published_delta":0,"native_get":0,
            "independently_accepted_fields":0}


_OD_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                       r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")


def _od_review_clock(value):
    # A caller-supplied evaluation/observation claim, not trusted acquisition time.
    if not isinstance(value,str) or not _OD_CLOCK.fullmatch(value) or value.endswith("-00:00"):
        raise ValueError("OD_REVIEW_CLOCK_HOLD")
    try:
        return utc(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError("OD_REVIEW_CLOCK_HOLD") from exc


def _cultureexpress_file_candidate(manifest, manifest_path, output, previous_sha256, *, city_portal=False):
    parser,kind,catalogue=(taipei_city_121340_list_review,_CITY121340_KIND,_CITY121340_CATALOGUE
                           ) if city_portal else (cultureexpress_151940_list_review,_CE_KIND,_CE_CATALOGUE)
    if not isinstance(manifest,dict):
        raise ValueError("CE_MANIFEST_SCHEMA_HOLD")
    name=manifest.get("list_file")
    if (not isinstance(name,str) or name in ("",".","..") or Path(name).name!=name
            or any(k in manifest for k in ("detail","detail_file","detail_url","detail_sha256"))):
        raise ValueError("CE_FILE_OR_DETAIL_HOLD")
    raw_path=manifest_path.resolve().parent / name
    target=_isolated_snapshot_path(output,Path.cwd(),boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    if (raw_path.is_symlink() or not raw_path.is_file() or target in (raw_path,manifest_path.resolve())
            or (target.exists() and target.samefile(raw_path))):
        raise ValueError("CE_ORIGINAL_FILE_HOLD")
    unusable_list_ids=set()
    options={} if city_portal else {"_unusable_list_ids":unusable_list_ids}
    candidate=parser(raw=_tourism_read(raw_path,_CE_CAP),
              catalogue=manifest.get("catalogue"),list_sha256=manifest.get("list_sha256"),
              observed_at=_od_review_clock(manifest.get("observed_at")),
              as_of=_od_review_clock(manifest.get("as_of")), **options)
    if target.exists():
        old=_tourism_read(target,_ISOLATED_SNAPSHOT_MAX_BYTES)
        _tourism_match_hash(old,previous_sha256)
        prior=_ce_json(old)
        if (not isinstance(prior,dict) or prior.get("kind")!=kind
                or prior.get("catalogue")!=catalogue or prior.get("commit_permitted") is not False
                or prior.get("published_delta")!=0 or prior.get("evidence_mode")!="LIST_ONLY"):
            raise ValueError("CE_PRIOR_SNAPSHOT_BINDING_HOLD")
        try:
            prior_observed = _od_review_clock(prior.get("observed_at"))
            prior_as_of = _od_review_clock(prior.get("as_of"))
            if not timedelta(0) <= prior_as_of - prior_observed <= timedelta(days=2):
                raise ValueError
        except (ValueError, OverflowError) as exc:
            raise ValueError("CE_PRIOR_SNAPSHOT_BINDING_HOLD") from exc
        if candidate == prior:
            return candidate, previous_sha256
        if utc(candidate["observed_at"]) <= prior_observed:
            raise ValueError("CE_NON_ADVANCING_SNAPSHOT_RETAIN_LKG_HOLD")
        # Evaluation time determines whether an activity is still on the list.
        # Advancing the observation alone must not reintroduce expired rows.
        if utc(candidate["as_of"]) < prior_as_of:
            raise ValueError("CE_EVALUATION_TIME_ROLLBACK_RETAIN_LKG_HOLD")
        if unusable_list_ids:
            as_of=utc(candidate["as_of"])
            # A partial read can retain valid siblings, but unusable evidence
            # for an explicitly seen active identity is not its cancellation.
            retained={r["_candidate"]["source_event_id"] for r in candidate["review_rows"]}
            prior_rows=prior.get("review_rows")
            if not isinstance(prior_rows,list):
                raise ValueError("CE_PRIOR_SNAPSHOT_BINDING_HOLD")
            for row in prior_rows:
                meta=row.get("_candidate") if isinstance(row,dict) else None
                sid=meta.get("source_event_id") if isinstance(meta,dict) else None
                if not isinstance(sid,str):
                    raise ValueError("CE_PRIOR_SNAPSHOT_BINDING_HOLD")
                if sid in unusable_list_ids and sid not in retained:
                    _,active,_=_od_board_row(row,_od_board_catalogues()[_CE_KIND],as_of)
                    if active is not None:
                        raise ValueError("CE_UNUSABLE_ACTIVE_ID_RETAIN_LKG_HOLD")
    elif previous_sha256 is not None:
        raise ValueError("CE_PINNED_SNAPSHOT_MISSING_HOLD")
    return candidate,write_isolated(candidate,output,Path.cwd())


_OD_BOARD_KIND = "EVENTRADAR_OPEN_DATA_REVIEW_BOARD_V1"


def _od_board_catalogues():
    # File-only REVIEW sources, never a live acquisition or admission registry.
    return {
        _MOC6478_KIND: ("MOC6478", _MOC6478_CATALOGUE, _MOC6478_UID, "文化部｜藝文活動-所有類別"),
        _CITY121340_KIND: ("TAIPEI121340",_CITY121340_CATALOGUE,_CE_ID,"臺北市政府資訊局｜市政網站熱門活動"),
        _CE_KIND: ("TAIPEI151940", _CE_CATALOGUE, _CE_ID, "臺北市政府文化局｜文化快遞"),
        "EVENTRADAR_NTPC_123038_ISOLATED_REVIEW_V1":
            ("NTPC123038",_NTPC_CATALOGUE,_NTPC_ID,"新北市政府研究發展考核委員會｜近期活動"),
        "EVENTRADAR_TOURISM_7778_ISOLATED_REVIEW_V1":
            ("TOURISM7778",_TOURISM_7778,_TOURISM_ID,"交通部觀光署｜活動觀光資訊資料庫"),
    }


def _od_period_has_ended(end, precision, as_of):
    if precision == "LIST_CALENDAR_DAYS_ONLY":
        return end < as_of.astimezone(_TOURISM_TZ).date()
    if precision == "LIST_TIMESTAMP_PERIOD_ONLY":
        return end <= as_of
    raise ValueError("OD_BOARD_PERIOD_PRECISION_HOLD")


def _od_label_key(value):
    from unicodedata import normalize
    return " ".join(normalize("NFC", value).split()).casefold()


def _od_board_row(row, source, as_of):
    code,catalogue,identity,attribution=source
    if not isinstance(row,dict) or not isinstance(row.get("_candidate"),dict):
        raise ValueError("OD_BOARD_ROW_SCHEMA_HOLD")
    rc=row["_candidate"]
    source_id=rc.get("source_event_id")
    title=_ce_safe_text(row.get("title"), 240)
    place=_ce_safe_text(row.get("location"), 240)
    if (not isinstance(source_id,str) or not identity.fullmatch(source_id)
            or not _ce_has_visible_label(title) or not _ce_has_visible_label(place)
            or rc.get("record_id")!=code+":"+source_id or rc.get("platform_id")!=code
            or rc.get("scope")!="CANDIDATE_PREVIEW_ONLY" or rc.get("decision")!="REVIEW_WITH_HOLD"
            or rc.get("evidence_mode")!="LIST_ONLY" or rc.get("detail_decision")!="HOLD"
            or rc.get("formal_field_pass") is not False or rc.get("published") is not False
            or rc.get("showtimes_verified") is not False
            or row.get("url")!=catalogue or not isinstance(rc.get("field_evidence"),dict)
            or any(rc["field_evidence"].get(x)!="LIST_ONLY" for x in ("SourceID","Title","Location","Period"))
            or any(rc["field_evidence"].get(x)!="UNKNOWN" for x in ("Price","Showtimes"))):
        raise ValueError("OD_BOARD_ROW_BINDING_HOLD")
    precision=rc.get("period_precision")
    if precision=="LIST_CALENDAR_DAYS_ONLY" and code!="TOURISM7778":
        start,end=(_ce_day(rc.get(k)) for k in ("period_start_date","period_end_date"))
    elif precision=="LIST_TIMESTAMP_PERIOD_ONLY" and code in {"TOURISM7778","TAIPEI121340"}:
        start,end=(_od_review_clock(rc.get(k)) for k in ("period_start_at","period_end_at"))
    else:
        raise ValueError("OD_BOARD_PERIOD_PRECISION_HOLD")
    if end<start:
        raise ValueError("OD_BOARD_PERIOD_ORDER_HOLD")
    member={"record_id":rc["record_id"],"source_event_id":source_id,"source_id":code,
            "catalogue":catalogue,"attribution":attribution,"license":_TOURISM_LICENSE}
    if _od_period_has_ended(end,precision,as_of):
        return member,None,None
    # Normalize only Unicode composition, case and whitespace; don't drop symbols
    # or words, fuzzy-match, or equate date-only periods with exact timestamps.
    member["observed_labels"]={"title":title,"location":place}
    # Preserve the parser's bounded source category as REVIEW metadata only.
    # Legacy boards have no category; do not infer one or promote a FIELD.
    category=rc.get("source_category")
    if code=="MOC6478" and category is not None:
        if type(category) is not str or category not in _MOC6478_CATEGORIES:
            raise ValueError("OD_BOARD_SOURCE_CATEGORY_HOLD")
        member["source_category"]=category
    key=(_od_label_key(title),_od_label_key(place),precision,start.isoformat(),end.isoformat())
    return member,key,{"title":title,"location":place,"period_start":key[3],"period_end":key[4],
                       "period_precision":precision,"price":"UNKNOWN","showtimes":"UNKNOWN",
                       "detail":"HOLD","release_state":HOLD}


def _build_open_data_review_board(inputs, as_of, *, candidate_clocks=None):
    sources=_od_board_catalogues()
    if not isinstance(as_of,datetime) or as_of.utcoffset() is None or not 1<=len(inputs)<=len(sources):
        raise ValueError("OD_BOARD_INPUT_BOUNDS_HOLD")
    groups,seen,source_ids,digests={},set(),set(),[]
    expired=0
    for raw,digest in inputs:
        _tourism_match_hash(raw,digest)
        document=_ce_json(raw)
        if not isinstance(document,dict):
            raise ValueError("OD_BOARD_SNAPSHOT_SCHEMA_HOLD")
        kind=document.get("kind")
        source=sources.get(kind) if isinstance(kind,str) else None
        if (source is None or source[0] in source_ids or document.get("catalogue")!=source[1]
                or document.get("evidence_mode")!="LIST_ONLY" or document.get("detail_decision")!="HOLD"
                or document.get("detail_sha256") is not None or document.get("release_state")!=HOLD
                or document.get("commit_permitted") is not False or document.get("source_ready") is not False
                or document.get("formal_data_mutated") is not False or document.get("decision")!="REVIEW_ONLY"
                or any(type(document.get(k)) is not int or document[k]!=0
                       for k in ("native_get","published_delta","independently_accepted_fields"))
                or document.get("input_authority")!="PRESERVED_FILES_UNATTESTED_ACQUISITION"
                or not re.fullmatch(r"[0-9a-f]{64}",str(document.get("list_sha256")))):
            raise ValueError("OD_BOARD_SNAPSHOT_BINDING_HOLD")
        # These producers already filtered rows at their own evaluation time.
        # A board cannot project that subset backwards. Legacy Tourism/NTPC
        # expose source modified dates, not equivalent observation/evaluation claims.
        clock_pair=None
        if kind in (_CE_KIND,_CITY121340_KIND,_MOC6478_KIND):
            observed=_od_review_clock(document.get("observed_at"))
            evaluated=_od_review_clock(document.get("as_of"))
            if not timedelta(0)<=evaluated-observed<=timedelta(days=2):
                raise ValueError("OD_BOARD_SNAPSHOT_CLOCK_ORDER_HOLD")
            if evaluated>as_of:
                raise ValueError("OD_BOARD_FUTURE_SNAPSHOT_RETAIN_LKG_HOLD")
            clock_pair=[observed.isoformat(),evaluated.isoformat()]
        if candidate_clocks is not None:
            candidate_clocks[source[0]]=clock_pair
        rows=document.get("review_rows")
        if not isinstance(rows,list) or not 1<=len(rows)<=_CE_MAX_ROWS or len(seen)+len(rows)>_CE_MAX_ROWS:
            raise ValueError("OD_BOARD_ROW_CAP_HOLD")
        source_ids.add(source[0])
        digests.append({"source_id":source[0],"snapshot_sha256":digest,"list_sha256":document["list_sha256"]})
        for row in rows:
            member,key,card=_od_board_row(row,source,as_of)
            if member["record_id"] in seen:
                raise ValueError("OD_BOARD_DUPLICATE_RECORD_ID_HOLD")
            seen.add(member["record_id"])
            if key is None:
                expired+=1
            else:
                groups.setdefault(key,[]).append((member,card))
    cards=[]
    for key, observations in sorted(groups.items()):
        obs=sorted(observations,key=lambda v:v[0]["record_id"])
        nsrc=len({m["source_id"] for m,_ in obs})
        if nsrc==len(obs) and nsrc>1:
            # A display cluster, not formal identity, not FIELD promotion.
            cards.append({**obs[0][1],"group_decision":"POSSIBLE_DUPLICATE_REVIEW",
                          "group_id":_gov_od_hash(key),"members":[m for m,_ in obs]})
        else:
            # Repeated IDs from one publisher can represent simultaneous events.
            for member,card in obs:
                cards.append({**card,"group_decision":"AMBIGUOUS_RETAIN_SEPARATE" if len(obs)>1 else "SINGLE",
                              "group_id":_gov_od_hash([key,member["record_id"]]),"members":[member]})
    return {"kind":_OD_BOARD_KIND,"decision":"REVIEW_ONLY","evidence_scope":"FILE_ONLY_UNATTESTED",
            "as_of":as_of.astimezone(timezone.utc).isoformat(),"inputs":sorted(digests,key=lambda d:d["source_id"]),
            "cards":cards,"coverage":{"sources":len(source_ids),"input_rows":len(seen),"expired_rows":expired,
             "display_cards":len(cards),"possible_duplicate_groups":sum(c["group_decision"]=="POSSIBLE_DUPLICATE_REVIEW" for c in cards),
             "retained_source_rows":sum(len(c["members"]) for c in cards)},
            "commit_permitted":False,"release_state":HOLD,"native_get":0,"published_delta":0,
            "identity_merges":0,"independently_accepted_fields":0}


def _read_open_data_review_board_inputs(manifest, target, root, *, candidate_clocks=None):
    if not isinstance(manifest,dict) or set(manifest)!={"as_of","snapshots"}:
        raise ValueError("OD_BOARD_MANIFEST_SCHEMA_HOLD")
    pairs=manifest["snapshots"]
    if not isinstance(pairs,list) or not 1<=len(pairs)<=len(_od_board_catalogues()):
        raise ValueError("OD_BOARD_INPUT_BOUNDS_HOLD")
    inputs=[]
    for pair in pairs:
        if not isinstance(pair,dict) or set(pair)!={"file","sha256"}:
            raise ValueError("OD_BOARD_MANIFEST_SCHEMA_HOLD")
        name=pair["file"]
        if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\.json",name):
            raise ValueError("OD_BOARD_INPUT_PATH_HOLD")
        path=root / "_isolated_review" / name
        if path.is_symlink() or path==target or (target.exists() and path.is_file() and target.samefile(path)):
            raise ValueError("OD_BOARD_INPUT_OUTPUT_COLLISION_HOLD")
        inputs.append((_tourism_read(path,_ISOLATED_SNAPSHOT_MAX_BYTES),pair["sha256"]))
        if sum(len(raw) for raw,_ in inputs)>_ISOLATED_SNAPSHOT_MAX_BYTES:
            raise ValueError("OD_BOARD_TOTAL_BYTES_HOLD")
    return _build_open_data_review_board(inputs,_od_review_clock(manifest["as_of"]),
                                         candidate_clocks=candidate_clocks)


def _open_data_review_board_file(manifest, output, previous_sha256):
    root=Path.cwd()
    target=_isolated_snapshot_path(output,root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    result=_read_open_data_review_board_inputs(manifest,target,root)
    if target.exists():
        old=_tourism_read(target,_ISOLATED_SNAPSHOT_MAX_BYTES)
        _tourism_match_hash(old,previous_sha256)
        prior=_ce_json(old)
        if (not isinstance(prior,dict) or prior.get("kind")!=_OD_BOARD_KIND
                or prior.get("commit_permitted") is not False or prior.get("release_state")!=HOLD
                or prior.get("identity_merges")!=0):
            raise ValueError("OD_BOARD_PRIOR_BINDING_HOLD")
        if result==prior:
            return result,previous_sha256
        # Read the original pinned board on an identical V1 replay. New member
        # labels appear only on a genuinely advancing snapshot, never retroactively.
        legacy={**result,"cards":[{**card,"members":[
            {k:v for k,v in member.items() if k!="observed_labels"} for member in card["members"]]}
            for card in result["cards"]]}
        if legacy==prior:
            return prior,previous_sha256
        prior_source_ids={row["source_id"] for row in prior["inputs"]}
        new_source_ids={row["source_id"] for row in result["inputs"]}
        # Don't erase a missing source on refresh or accept a stale replay.
        if not prior_source_ids<=new_source_ids or _od_review_clock(result["as_of"])<=_od_review_clock(prior["as_of"]):
            raise ValueError("OD_BOARD_NON_ADVANCING_OR_MISSING_SOURCE_RETAIN_LKG_HOLD")
        if not result["cards"]:
            # A zero-card evaluation is valid, but cannot erase a prior still-
            # current record just because its source no longer observed it.
            _open_data_review_preview_components(old,previous_sha256)
            now=utc(result["as_of"])
            for card in prior["cards"]:
                precision=card["period_precision"]
                end=(_ce_day(card["period_end"]) if precision=="LIST_CALENDAR_DAYS_ONLY"
                     else utc(card["period_end"]))
                if not _od_period_has_ended(end,precision,now):
                    raise ValueError("OD_BOARD_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD")
    elif previous_sha256 is not None:
        raise ValueError("OD_BOARD_PINNED_SNAPSHOT_MISSING_HOLD")
    return result,write_isolated(result,output,root)


_OD_BOARD_PREVIEW_STYLE = """
:root{color-scheme:light dark;font-family:system-ui,sans-serif;color:#172840;background:#f2f6fb}
body{margin:0}main{max-width:58rem;margin:auto;padding:clamp(1rem,4vw,2.25rem)}
h1{font-size:clamp(1.7rem,6vw,2.9rem);margin:.2rem 0}.eyebrow{font-weight:750;color:#235597}
.notice{padding:1rem;border:1px solid #d0ac58;background:#fff3d8;color:#543b00;border-radius:.75rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:1rem}
.delta{margin:1rem 0;padding:.8rem 1rem;border:1px solid #95aaca;border-radius:.75rem}
.delta h2{font-size:1.1rem;margin:.2rem 0}.delta p{margin:.4rem 0}.delta li{overflow-wrap:anywhere}
article{min-width:0;background:#fff;padding:1rem;border:1px solid #cdd9eb;border-radius:.85rem}
article h2{font-size:1.2rem;margin:.4rem 0;overflow-wrap:anywhere}
.tag{display:inline-block;font-size:.85rem;background:#e6f0ff;color:#1c4e8c;padding:.28rem .55rem;border-radius:1rem}
dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.45rem .8rem}
dt{font-weight:650}dd{margin:0;overflow-wrap:anywhere}summary{cursor:pointer;min-height:2.75rem;line-height:2.75rem}
summary:focus-visible{outline:2px solid #235597;outline-offset:3px}li{margin-bottom:.65rem}
small{overflow-wrap:anywhere;color:#4a5c75}
@media(prefers-color-scheme:dark){
:root{color:#e8f0fc;background:#0e1624}article{background:#17243a;border-color:#374b67}
.eyebrow,small{color:#b2ceef}.notice{background:#3c3018;color:#fff0ba;border-color:#876b2a}
}
"""


def _od_validate_all_expired_board(board):
    """Empty is admissible only with positively evaluated, declared inputs."""
    known={source[0] for source in _od_board_catalogues().values()}
    inputs,coverage=board.get("inputs"),board.get("coverage")
    if not isinstance(inputs,list) or not 1<=len(inputs)<=len(known):
        raise ValueError("OD_PREVIEW_EMPTY_EVIDENCE_HOLD")
    declared=set()
    for item in inputs:
        if (not isinstance(item,dict) or set(item)!={"source_id","snapshot_sha256","list_sha256"}
                or not isinstance(item["source_id"],str) or item["source_id"] not in known
                or item["source_id"] in declared
                or not all(_gov_od_digest(item[key]) for key in ("snapshot_sha256","list_sha256"))):
            raise ValueError("OD_PREVIEW_EMPTY_EVIDENCE_HOLD")
        declared.add(item["source_id"])
    n=coverage.get("input_rows") if isinstance(coverage,dict) else None
    if type(n) is not int or not len(declared)<=n<=_CE_MAX_ROWS:
        raise ValueError("OD_PREVIEW_EMPTY_EVIDENCE_HOLD")
    expected={"sources":len(declared),"input_rows":n,"expired_rows":n,"display_cards":0,
              "possible_duplicate_groups":0,"retained_source_rows":0}
    if coverage!=expected or any(type(coverage[key]) is not int for key in expected):
        raise ValueError("OD_PREVIEW_EMPTY_EVIDENCE_HOLD")


def _od_preview_period_endpoint(value):
    # The canonical period retains its instant, not the input's lexical
    # precision. Keep minute-aligned labels compact without hiding a
    # nonzero second or fractional second that affects the activity period.
    label=f"{value:%Y-%m-%d %H:%M}"
    if value.second or value.microsecond:
        label+=f":{value.second:02d}"
    if value.microsecond:
        label+="."+f"{value.microsecond:06d}".rstrip("0")
    return label


def _open_data_review_preview_components(raw, board_sha256):
    """One display validation contract shared by the preview and candidate diff."""
    from html import escape
    if not isinstance(raw,bytes) or not 0<len(raw)<=_ISOLATED_SNAPSHOT_MAX_BYTES:
        raise ValueError("OD_PREVIEW_FILE_BOUNDS_HOLD")
    _tourism_match_hash(raw,board_sha256)
    board=_ce_json(raw)
    if (not isinstance(board,dict) or board.get("kind")!=_OD_BOARD_KIND
            or board.get("decision")!="REVIEW_ONLY" or board.get("evidence_scope")!="FILE_ONLY_UNATTESTED"
            or board.get("release_state")!=HOLD or board.get("commit_permitted") is not False
            or any(type(board.get(k)) is not int or board[k]!=0 for k in
                   ("published_delta","native_get","identity_merges","independently_accepted_fields"))):
        raise ValueError("OD_PREVIEW_BOARD_AUTHORITY_HOLD")
    timestamp=_od_review_clock(board.get("as_of")).astimezone(_TOURISM_TZ).strftime("%Y-%m-%d %H:%M")
    rows=board.get("cards")
    if not isinstance(rows,list) or len(rows)>_CE_MAX_ROWS:
        raise ValueError("OD_PREVIEW_CARD_BOUNDS_HOLD")
    if not rows:
        _od_validate_all_expired_board(board)
    codes={info[0]:info for info in _od_board_catalogues().values()}
    labels={"SINGLE":"單一來源","POSSIBLE_DUPLICATE_REVIEW":"可能重複・待審閱",
            "AMBIGUOUS_RETAIN_SEPARATE":"身分有歧義・各自保留"}
    parts=[]
    global_members=set()
    for card in rows:
        if not isinstance(card,dict) or (card.get("price"),card.get("showtimes"),card.get("detail"),
                                         card.get("release_state"))!=("UNKNOWN","UNKNOWN","HOLD",HOLD):
            raise ValueError("OD_PREVIEW_CARD_BOUNDARY_HOLD")
        decision=card.get("group_decision")
        title=_ce_safe_text(card.get("title"),240)
        location=_ce_safe_text(card.get("location"),240)
        members=card.get("members")
        if (not _ce_has_visible_label(title) or not _ce_has_visible_label(location)
                or not isinstance(decision,str) or decision not in labels
                or not isinstance(members,list)
                or not ((2<=len(members)<=len(codes)) if decision=="POSSIBLE_DUPLICATE_REVIEW" else len(members)==1)):
            raise ValueError("OD_PREVIEW_CARD_SCHEMA_HOLD")
        rendered_sources=[]
        member_sources=set()
        label_presence={"observed_labels" in val for val in members if isinstance(val,dict)}
        if len(label_presence)>1:
            raise ValueError("OD_PREVIEW_SOURCE_LABEL_BINDING_HOLD")
        for val in members:
            if not isinstance(val,dict) or not isinstance(val.get("source_id"),str):
                raise ValueError("OD_PREVIEW_SOURCE_SCHEMA_HOLD")
            code=val["source_id"]
            if code not in codes or code in member_sources:
                raise ValueError("OD_PREVIEW_SOURCE_BOUNDARY_HOLD")
            _,catalogue,pattern,attribution=codes[code]
            source_id=val.get("source_event_id")
            if (not isinstance(source_id,str) or not pattern.fullmatch(source_id)
                    or val.get("record_id")!=code+":"+source_id or val["record_id"] in global_members
                    or val.get("catalogue")!=catalogue or val.get("attribution")!=attribution
                    or val.get("license")!=_TOURISM_LICENSE):
                raise ValueError("OD_PREVIEW_SOURCE_BINDING_HOLD")
            # A retained category is source-scoped, optional for legacy boards,
            # and cannot introduce arbitrary content or another source's field.
            if "source_category" in val and (code!="MOC6478"
                    or type(val["source_category"]) is not str
                    or val["source_category"] not in _MOC6478_CATEGORIES):
                raise ValueError("OD_PREVIEW_SOURCE_CATEGORY_HOLD")
            member_sources.add(code)
            global_members.add(val["record_id"])
            observed=""
            if "observed_labels" in val:
                fields=val["observed_labels"]
                if (not isinstance(fields,dict) or set(fields)!={"title","location"}
                        or any(not isinstance(fields[k],str) or _ce_safe_text(fields[k],240)!=fields[k]
                               or not _ce_has_visible_label(fields[k]) or _od_label_key(fields[k])!=_od_label_key(expected)
                               for k,expected in (("title",title),("location",location)))):
                    raise ValueError("OD_PREVIEW_SOURCE_LABEL_BINDING_HOLD")
                if decision=="POSSIBLE_DUPLICATE_REVIEW":
                    observed=(f"<br>來源名稱：{escape(fields['title'])}"
                              f"<br>來源場地：{escape(fields['location'])}")
            elif decision=="POSSIBLE_DUPLICATE_REVIEW":
                observed="<br>此舊版未保留各來源的原始名稱與場地寫法"
            rendered_sources.append(f"<li>{escape(attribution)}<br><small>{escape(catalogue)} · "
                                    f"{escape(source_id)}</small>{observed}</li>")
        precision=card.get("period_precision")
        if precision=="LIST_CALENDAR_DAYS_ONLY":
            start,end=(_ce_day(card.get(k)) for k in ("period_start","period_end"))
            period=f"{start.isoformat()} 至 {end.isoformat()}（日期範圍）"
        elif precision=="LIST_TIMESTAMP_PERIOD_ONLY":
            start,end=(utc(card.get(k)).astimezone(_TOURISM_TZ) for k in ("period_start","period_end"))
            period=(f"{_od_preview_period_endpoint(start)} 至 {_od_preview_period_endpoint(end)}"
                    "（活動區間，非場次）")
        else:
            raise ValueError("OD_PREVIEW_PERIOD_PRECISION_HOLD")
        if end<start:
            raise ValueError("OD_PREVIEW_PERIOD_ORDER_HOLD")
        caption=labels[decision]
        parts.append(f'<article><span class="tag">{caption}</span><h2>{escape(title)}</h2>'
                     f'<dl><dt>場地</dt><dd>{escape(location)}</dd>'
                     f'<dt>活動期間</dt><dd>{escape(period)}</dd>'
                     '<dt>場次／票價</dt><dd>未知／未知</dd><dt>詳情</dt><dd>待驗（HOLD）</dd></dl>'
                     f'<details><summary>來源與顯名（{len(rendered_sources)}）</summary>'
                     f'<ul>{"".join(rendered_sources)}</ul>'
                     '<small>政府資料開放授權條款第 1 版 · https://data.gov.tw/license</small></details></article>')
    if len(global_members)>_CE_MAX_ROWS:
        raise ValueError("OD_PREVIEW_MEMBER_BOUNDS_HOLD")
    return board,timestamp,parts,len(global_members)


def render_open_data_review_preview(raw, board_sha256, *, prior_raw=None, prior_sha256=None):
    """Static offline rendering only. It confers no publication or field authority."""
    _,timestamp,parts,member_count=_open_data_review_preview_components(raw,board_sha256)
    delta=""
    if prior_raw is not None or prior_sha256 is not None:
        result=diff_open_data_review_boards(prior_raw=prior_raw,prior_sha256=prior_sha256,
                                           candidate_raw=raw,candidate_sha256=board_sha256)
        delta=_render_open_data_candidate_delta(result)
    policy="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'"
    empty=('<p>此快照中可核對的候選活動期間皆已結束，沒有目前可顯示的候選活動。</p>' if not parts else "")
    html=('<!doctype html><html lang="zh-Hant"><meta charset="utf-8">'
          '<meta name="viewport" content="width=device-width, initial-scale=1">'
          f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
          '<title>EventRadar｜開放資料候選</title>'
          f'<style>{_OD_BOARD_PREVIEW_STYLE}</style><main><p class="eyebrow">EventRadar · 隔離預覽</p>'
          '<h1>開放資料候選</h1><p class="notice"><strong>未發布・原件取得未驗證。</strong>'
          '可能重複只供審閱，不代表已合併；這不是正式活動或購票資訊。</p>'
          f'<p>候選快照：{timestamp}（台灣時間）｜{len(parts)} 張卡片、{member_count} 筆來源紀錄</p>'
          f'{delta}<section class="cards" aria-label="候選活動">{empty}{"".join(parts)}</section></main></html>\n')
    return html.encode("utf-8")


_OD_DIFF_FIELDS=("title","location","period_start","period_end","period_precision")


def diff_open_data_review_boards(*, prior_raw, prior_sha256, candidate_raw, candidate_sha256):
    """Describe two pinned snapshots by source ID; never replace either input."""
    known={value[0] for value in _od_board_catalogues().values()}
    def snapshot(raw,digest):
        b,_,_,_=_open_data_review_preview_components(raw,digest)
        by_source={}
        inputs=b.get("inputs")
        if not isinstance(inputs,list) or not 1<=len(inputs)<=len(known):
            raise ValueError("OD_DIFF_INPUT_SCHEMA_HOLD")
        for row in inputs:
            if (not isinstance(row,dict) or set(row)!={"source_id","snapshot_sha256","list_sha256"}
                    or not isinstance(row["source_id"],str) or row["source_id"] not in known
                    or row["source_id"] in by_source or not all(_gov_od_digest(row[k])
                        for k in ("snapshot_sha256","list_sha256"))):
                raise ValueError("OD_DIFF_INPUT_SCHEMA_HOLD")
            by_source[row["source_id"]]=row["list_sha256"]
        active={}
        for card in b["cards"]:
            group=(card["group_decision"],tuple(sorted(m["record_id"] for m in card["members"])))
            fields=tuple(_ce_safe_text(card[k],240) if k in ("title","location") else card[k]
                         for k in _OD_DIFF_FIELDS)
            for member in card["members"]:
                source=member["source_id"]
                if source not in by_source:
                    raise ValueError("OD_DIFF_UNDECLARED_SOURCE_HOLD")
                labels=member.get("observed_labels")
                exact_labels=labels is not None or len(card["members"])==1
                member_fields=((labels["title"],labels["location"],*fields[2:])
                               if labels is not None else fields)
                active[member["record_id"]]=(source, member_fields, group, exact_labels,
                                             member.get("source_category"))
        return b,by_source,active
    old,old_sources,before=snapshot(prior_raw,prior_sha256)
    new,new_sources,after=snapshot(candidate_raw,candidate_sha256)
    now=utc(new["as_of"])
    if (not set(old_sources)<=set(new_sources)
            or now<utc(old["as_of"])
            or (now==utc(old["as_of"]) and prior_sha256!=candidate_sha256)):
        raise ValueError("OD_DIFF_STALE_OR_MISSING_SOURCE_RETAIN_LKG_HOLD")
    counts={k:0 for k in ("added","expired","not_observed","fields_changed","group_only_changed","unchanged")}
    changes=[]
    normalized_legacy_label_comparisons=0
    for key in sorted(set(before)|set(after)):
        a,b=before.get(key),after.get(key)
        if a is None:
            state="added"
            row={"record_id":key,"source_id":b[0],"state":"ADDED_REVIEW_ONLY"}
        elif b is None:
            precision=a[1][-1]
            period_end=(_ce_day(a[1][3]) if precision=="LIST_CALENDAR_DAYS_ONLY" else utc(a[1][3]))
            expired=_od_period_has_ended(period_end,precision,now)
            if not after and not expired:
                raise ValueError("OD_DIFF_EMPTY_UNEXPIRED_PRIOR_RETAIN_LKG_HOLD")
            state="expired" if expired else "not_observed"
            row={"record_id":key,"source_id":a[0],"state":
                 "EXPIRED_BY_PRIOR_PERIOD" if expired else "NOT_OBSERVED_RETAIN_LKG_REVIEW"}
        else:
            left,right=a[1],b[1]
            # Compare equivalent representations only within the same precision.
            # Preserve raw invalid/legacy timestamp spellings and validation
            # behavior; never normalize an overflowing offset into equality.
            if left[-1]==right[-1]:
                def semantic_period(values):
                    precision=values[-1]
                    endpoints=values[2:4]
                    if precision=="LIST_CALENDAR_DAYS_ONLY":
                        endpoints=tuple(_ce_day(v).isoformat() for v in endpoints)
                    elif precision=="LIST_TIMESTAMP_PERIOD_ONLY":
                        pattern=(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?"
                                 r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")
                        endpoints=tuple(utc(v).isoformat() if isinstance(v,str)
                                        and re.fullmatch(pattern,v) and not v.endswith("-00:00")
                                        else v for v in endpoints)
                    return (*values[:2],*endpoints,precision)
                left,right=semantic_period(left),semantic_period(right)
            if not (a[3] and b[3]):
                # A V1 clustered card preserves the shared normalized labels, not
                # each member's formatting. Compare only what both frames know.
                left=(_od_label_key(left[0]),_od_label_key(left[1]),*left[2:])
                right=(_od_label_key(right[0]),_od_label_key(right[1]),*right[2:])
                normalized_legacy_label_comparisons+=1
            fields=[k for k,x,y in zip(_OD_DIFF_FIELDS,left,right) if x!=y]
            # Missing legacy metadata stays unknown, never guessed. A newly
            # observed, changed or absent category is a REVIEW-only difference.
            if a[4]!=b[4]:
                fields.append("source_category")
            group=a[2]!=b[2]
            if fields or group:
                row={"record_id":key,"source_id":b[0],
                     "state":"FIELD_CHANGE_REVIEW_ONLY" if fields else "DISPLAY_GROUP_CHANGE_ONLY",
                     "changed_fields":fields,"display_group_changed":group,
                     "list_receipt_changed":old_sources[a[0]]!=new_sources[b[0]]}
                state="fields_changed" if fields else "group_only_changed"
            else:
                row=None
                state="unchanged"
        counts[state]+=1
        if row is not None:
            changes.append(row)
    return {"kind":"EVENTRADAR_GOV_OD_ISOLATED_BOARD_DIFF_V1","decision":"REVIEW_ONLY_NO_LKG_MUTATION",
            "lkg_action":"RETAIN_PINNED_PRIOR","prior_sha256":prior_sha256,
            "candidate_sha256":candidate_sha256,"prior_as_of":old["as_of"],"candidate_as_of":new["as_of"],
            "counts":counts,"changes":changes,
            "normalized_legacy_label_comparisons":normalized_legacy_label_comparisons,
            "sources_with_changed_list_sha256":sorted(k for k,v in new_sources.items() if old_sources.get(k)!=v),
            "native_get":0,"published_delta":0,"identity_merges":0,
            "commit_permitted":False,"release_state":HOLD}


def _open_data_board_diff_file(manifest_path,output):
    root=Path.cwd()
    manifest=_ce_json(_tourism_read(manifest_path,16384))
    if not isinstance(manifest,dict) or set(manifest)!={"prior","candidate"}:
        raise ValueError("OD_DIFF_MANIFEST_SCHEMA_HOLD")
    target=_isolated_snapshot_path(output,root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    snapshots={}
    if target==manifest_path.resolve() or (target.exists() and target.samefile(manifest_path)):
        raise ValueError("OD_DIFF_INPUT_OUTPUT_COLLISION_HOLD")
    for label,row in manifest.items():
        if (not isinstance(row,dict) or set(row)!={"file","sha256"} or not isinstance(row["file"],str)
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\.json",row["file"])
                or not _gov_od_digest(row["sha256"])):
            raise ValueError("OD_DIFF_MANIFEST_SCHEMA_HOLD")
        path=root/"_isolated_review"/row["file"]
        if path.is_symlink() or path==target or (target.exists() and path.is_file() and target.samefile(path)):
            raise ValueError("OD_DIFF_INPUT_OUTPUT_COLLISION_HOLD")
        snapshots[label+"_raw"]=_tourism_read(path,_ISOLATED_SNAPSHOT_MAX_BYTES)
        snapshots[label+"_sha256"]=row["sha256"]
    result=diff_open_data_review_boards(**snapshots)
    return result,write_isolated(result,target,root)


def _render_open_data_candidate_delta(result):
    from html import escape
    labels={"ADDED_REVIEW_ONLY":"候選新增","EXPIRED_BY_PRIOR_PERIOD":"依前版日期已過期",
            "NOT_OBSERVED_RETAIN_LKG_REVIEW":"本次未見，保留前版複查",
            "FIELD_CHANGE_REVIEW_ONLY":"欄位變更，待審閱","DISPLAY_GROUP_CHANGE_ONLY":"僅調整展示分組"}
    fields={"title":"名稱","location":"場地","period_start":"起始日期／時間",
            "period_end":"結束日期／時間","period_precision":"期間精度",
            "source_category":"來源類別"}
    counts=result["counts"]
    totals="｜".join(f"{label} {counts[key]}" for key,label in (
          ("added","新增"),("fields_changed","欄位變動"),("group_only_changed","僅分組變動"),
          ("expired","已過期"),("not_observed","本次未見")))
    # Keep phone preview bounded; the separate JSON report keeps every change.
    rows=[]
    for change in result["changes"][:25]:
        why="、".join(fields[k] for k in change.get("changed_fields",[]))
        name=escape(change["record_id"])
        rows.append(f'<li>{name}：{labels[change["state"]]}' + (f'（{why}）' if why else '') + '</li>')
    more=len(result["changes"])-len(rows)
    details=(f'<details><summary>查看候選變動（{len(result["changes"])}）</summary>'
             f'<ul>{"".join(rows)}</ul>'+(f'<p>另有 {more} 筆，詳見離線差異報告。</p>' if more else '')
             +'</details>') if rows else '<p>沒有候選欄位或展示分組變動。</p>'
    legacy=result.get("normalized_legacy_label_comparisons",0)
    caveat=(f"<p>有 {legacy} 筆舊版來源只保留分組名稱與場地；僅比較標準化後的值。</p>"
            if legacy else "")
    return ('<section class="delta" aria-labelledby="candidate-delta"><h2 id="candidate-delta">與前版比較</h2>'
            f'<p>{totals}</p><p>保留上一個可用版本；本次未見不等於活動刪除。</p>{caveat}{details}</section>')


def _open_data_preview_file(manifest, manifest_path, output):
    import tempfile
    if not isinstance(manifest,dict) or set(manifest) not in ({"file","sha256"},{"file","sha256","prior"}):
        raise ValueError("OD_PREVIEW_MANIFEST_HOLD")
    root=Path.cwd()
    target=_isolated_snapshot_path(output,root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    if target.suffix!=".html" or target==manifest_path.resolve() or (
            target.exists() and target.samefile(manifest_path)):
        raise ValueError("OD_PREVIEW_PATH_BOUNDARY_HOLD")
    def load(entry):
        if not isinstance(entry,dict) or set(entry)!={"file","sha256"}:
            raise ValueError("OD_PREVIEW_MANIFEST_HOLD")
        name=entry["file"]
        if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\.json",name):
            raise ValueError("OD_PREVIEW_INPUT_PATH_HOLD")
        board=root/"_isolated_review"/name
        if (board.is_symlink() or not board.is_file() or (target.exists() and target.samefile(board))):
            raise ValueError("OD_PREVIEW_PATH_BOUNDARY_HOLD")
        return _tourism_read(board,_ISOLATED_SNAPSHOT_MAX_BYTES),entry["sha256"]
    raw,digest=load({k:manifest[k] for k in ("file","sha256")})
    if "prior" in manifest:
        prior_raw,prior_sha=load(manifest["prior"])
        body=render_open_data_review_preview(raw,digest,prior_raw=prior_raw,prior_sha256=prior_sha)
    else:
        body=render_open_data_review_preview(raw,digest)
    if len(body)>_ISOLATED_SNAPSHOT_MAX_BYTES:
        raise ValueError("OD_PREVIEW_OUTPUT_BOUNDS_HOLD")
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".preview-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return hashlib.sha256(body).hexdigest()


_QUALITY_CARRIER_SHA256 = "003a4824429e162d0cd03d7e15bf42ffb970327195d4263949ddbb4c3afcbbca"
_QUALITY_SNAPSHOT = "shared_candidate_tpac_import/_isolated_multi_source_candidates/candidate_lkg.json"
_QUALITY_RECEIPT = "tpac_real_archive_shared_candidate_cas.json"
_QUALITY_FIELDS = ("title", "activity_period", "date", "venue", "price", "show_start", "show_count")
_QUALITY_NAMES = {"accupass", "kktix", "event", "program"}
_QUALITY_ROLES = {"EVENT_TITLE", "EXHIBITION_PERIOD", "ACTIVITY_PERIOD", "EVENT_SHOW_START",
                  "SOURCE_SHOW_COUNT", "UNKNOWN"}
_QUALITY_REASONS = {"ARCHIVED_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE",
                    "ARCHIVED_FIELD_SEMANTICS_NOT_VERIFIED", "ARCHIVED_FIELD_ROLE_NOT_VERIFIED_HOLD",
                    "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE", "SOURCE_FIELD_ROLE_NOT_VERIFIED"}


def _quality_report_from_archive(raw, expected):
    """Read only the exact retained derived carrier. No row/title/URL becomes authority."""
    import io
    import zipfile

    if (expected != _QUALITY_CARRIER_SHA256 or len(raw) > 250_000
            or hashlib.sha256(raw).hexdigest() != expected):
        raise ValueError("QUALITY_ARCHIVE_SHA_HOLD")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            def member(name, maximum):
                matches = [x for x in archive.infolist() if x.filename == name]
                if len(matches) != 1 or not 0 < matches[0].file_size <= maximum:
                    raise ValueError("QUALITY_ARCHIVE_MEMBER_HOLD")
                return archive.read(matches[0])
            sums = member("SHA256SUMS.txt", 20_000).decode("ascii")
            def bound(name, maximum):
                body = member(name, maximum)
                digest = hashlib.sha256(body).hexdigest()
                lines = [line for line in sums.splitlines() if line.endswith("  ./" + name)]
                if lines != [digest + "  ./" + name]:
                    raise ValueError("QUALITY_MEMBER_DIGEST_HOLD")
                return _ce_json(body), digest
            receipt, receipt_hash = bound(_QUALITY_RECEIPT, 4000)
            snapshot, snapshot_hash = bound(_QUALITY_SNAPSHOT, 200_000)
    except (UnicodeError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ValueError("QUALITY_ARCHIVE_FORMAT_HOLD") from exc
    if (not isinstance(receipt, dict) or receipt.get("kind") != "TPAC_REAL_ARCHIVE_SHARED_CANDIDATE_CAS_V1"
            or receipt.get("shared_candidate_sha256") != snapshot_hash
            or receipt.get("release_state") != HOLD
            or any(type(receipt.get(k)) is not int or receipt[k] != 0
                   for k in ("new_official_http", "accepted_fields", "published"))
            or not isinstance(snapshot, dict)
            or set(snapshot) != {"kind", "release_state", "accepted_fields", "published", "candidates"}
            or snapshot["kind"] != "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1"
            or snapshot["release_state"] != HOLD
            or any(type(snapshot[k]) is not int or snapshot[k] != 0 for k in ("accepted_fields", "published"))
            or not isinstance(snapshot["candidates"], dict)):
        raise ValueError("QUALITY_ARCHIVE_RECEIPT_HOLD")
    from collections import Counter, defaultdict
    namespaces = Counter()
    scope = defaultdict(list)
    collisions = defaultdict(set)
    for key, row in sorted(snapshot["candidates"].items()):
        if not isinstance(row, dict):
            raise ValueError("QUALITY_ARCHIVE_ROW_HOLD")
        namespace, opaque = row.get("source_namespace"), row.get("event_id")
        if (not isinstance(namespace, str) or namespace not in _QUALITY_NAMES
                or not isinstance(opaque, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", opaque)
                or row.get("decision") != "ISOLATED_REVIEW_CANDIDATE_ONLY"
                or row.get("source_current") is not False):
            raise ValueError("QUALITY_ARCHIVE_ROW_HOLD")
        historical = namespace in ("event", "program")
        identity = ("tpac:" if historical else "") + namespace + ":" + opaque
        if key != identity or row.get("identity") != identity:
            raise ValueError("QUALITY_ARCHIVE_IDENTITY_HOLD")
        namespaces[namespace] += 1
        evidence = row.get("tpac_archive_evidence") if historical else row.get("source_evidence")
        archive_detail = evidence.get("archive_detail_current") if isinstance(evidence, dict) else None
        if (not isinstance(evidence, dict) or (historical and (
                not opaque.isascii() or not opaque.isdecimal() or type(archive_detail) is not bool
                or evidence.get("inventory_sha256") != receipt.get("source_archive_inventory_sha256")))):
            raise ValueError("QUALITY_ARCHIVE_LINEAGE_HOLD")
        fields, held = row.get("fields"), row.get("held_fields")
        if not isinstance(fields, dict) or not isinstance(held, dict) or (set(fields) & set(held)):
            raise ValueError("QUALITY_ARCHIVE_FIELD_HOLD")
        report_fields = {}
        for name in _QUALITY_FIELDS:
            observation = fields.get(name, held.get(name))
            if observation is None:
                report_fields[name] = {"state": "NOT_RECORDED", "role": "UNKNOWN"}
                continue
            if not isinstance(observation, dict) or observation.get("event_id") != opaque:
                raise ValueError("QUALITY_ARCHIVE_FIELD_IDENTITY_HOLD")
            state = "REVIEW_ONLY_NOT_ACCEPTED" if name in fields else "HOLD"
            role, reason = observation.get("role"), observation.get("hold_reason")
            if (observation.get("decision") != state or role not in _QUALITY_ROLES
                    or reason not in _QUALITY_REASONS or (state == "HOLD" and (
                        role != "UNKNOWN" or observation.get("value") is not None))):
                raise ValueError("QUALITY_ARCHIVE_FIELD_ROLE_HOLD")
            report_fields[name] = {"state": state, "role": role, "reason": reason}
        collisions[opaque].add(identity)
        if not historical:
            category, action = "synthetic_controls", "DO_NOT_USE_SYNTHETIC_CONTROL"
        elif not archive_detail:
            category, action = "historical_tpac", "ARCHIVED_SAME_ID_DETAIL_OR_ROLE_EVIDENCE_MISSING"
        else:
            category, action = "historical_tpac", "INDEPENDENT_FIELD_EVIDENCE_REQUIRED"
        scope[category].append({"identity": identity, "namespace": namespace,
                                "archive_detail_review": bool(archive_detail),
                                "next_evidence": action, "fields": report_fields})
    categories = {}
    for name, rows in sorted(scope.items()):
        categories[name] = {"rows": len(rows), "archived_detail_review": sum(
            row["archive_detail_review"] for row in rows),
            "field_coverage": {key: dict(sorted(Counter(
                row["fields"][key]["state"] for row in rows).items())) for key in _QUALITY_FIELDS},
            "items": rows}
    historical = categories.get("historical_tpac", {})
    controls = categories.get("synthetic_controls", {})
    if (namespaces != {"program": 20, "event": 18, "accupass": 1, "kktix": 1}
            or receipt.get("tpac_identities") != historical.get("rows")
            or receipt.get("tpac_archived_detail_review") != historical.get("archived_detail_review")
            or receipt.get("tpac_pending_or_held") != historical["rows"] - historical["archived_detail_review"]
            or receipt.get("synthetic_other_provider_siblings") != controls.get("rows")):
        raise ValueError("QUALITY_ARCHIVE_CARDINALITY_HOLD")
    return {"kind": "DERIVED_HISTORICAL_CANDIDATE_QUALITY_V1",
            "archive_sha256": expected, "embedded_snapshot_sha256": snapshot_hash,
            "embedded_receipt_sha256": receipt_hash, "scope": "HISTORICAL_REVIEW_NOT_NATIVE",
            "release_state": HOLD, "groups": categories,
            "same_opaque_id_observations": [
                {"identities": sorted(group), "decision": "IDENTITY_NOT_CORROBORATED_DO_NOT_MERGE"}
                for _, group in sorted(collisions.items()) if len(group) > 1],
            "cross_source_matches": 0, "accepted_fields": 0, "native_get": 0,
            "published_delta": 0, "commit_permitted": False}


def write_archived_candidate_quality(archive_path, digest, out, repo_root):
    """Atomic no-clobber, private local report only. Never modifies the carrier."""
    target = _isolated_snapshot_path(out, repo_root, boundary_error="QUALITY_OUTPUT_BOUNDARY_HOLD")
    folder_path = Path(repo_root).resolve() / "_isolated_review"
    if (target.parent != folder_path or Path(out).absolute() != target
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}\.json", target.name)
            or target.name in {"data.json", "platform_status.json", "candidate_lkg.json"}):
        raise ValueError("QUALITY_OUTPUT_BOUNDARY_HOLD")
    fd = os.open(archive_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("QUALITY_ARCHIVE_FILE_HOLD")
        report = _quality_report_from_archive(stream.read(250001), digest)
    body = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    folder_path.mkdir(mode=0o700, exist_ok=True)
    folder = os.open(folder_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = None
    try:
        st = os.fstat(folder)
        if st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700:
            raise ValueError("QUALITY_OUTPUT_PRIVATE_DIRECTORY_HOLD")
        candidate = ".quality-" + secrets.token_hex(16)
        outfd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                        0o600, dir_fd=folder)
        temporary = candidate
        with os.fdopen(outfd, "wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target.name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
        os.fsync(folder)
    finally:
        try:
            if temporary is not None:
                os.unlink(temporary, dir_fd=folder)
        finally:
            os.close(folder)
    return {"decision": "HISTORICAL_QUALITY_REPORT_WRITTEN", "sha256": hashlib.sha256(body).hexdigest(),
            "historical_rows": report["groups"]["historical_tpac"]["rows"],
            "synthetic_controls": report["groups"]["synthetic_controls"]["rows"],
            "cross_source_matches": 0, "native_get": 0, "published_delta": 0, "release_state": HOLD}


def main():
    ap = argparse.ArgumentParser()
    open_data = ap.add_mutually_exclusive_group()
    open_data.add_argument("--tourism-7778", action="store_true", help="Offline preserved Tourism LIST/DETAIL files only")
    open_data.add_argument("--ntpc-123038", action="store_true", help="Offline preserved New Taipei CSV and same-ID detail")
    open_data.add_argument("--taipei-121340", action="store_true",
                           help="Offline Taipei city portal JSON LIST_ONLY files; no HTTP")
    open_data.add_argument("--taipei-151940", action="store_true",
                           help="Offline Culture Express JSON LIST_ONLY files; no HTTP")
    open_data.add_argument("--archived-candidate-quality", action="store_true",
                           help="Report gaps in a pinned historical derived carrier, without data promotion")
    ap.add_argument("--archive-sha256", default=None, help="Exact retained carrier SHA256")
    open_data.add_argument("--open-data-review-board", action="store_true",
                           help="File-only cross-source candidate grouping; no identity merge")
    open_data.add_argument("--open-data-board-diff", action="store_true",
                           help="Compare two pinned isolated candidate boards without modifying LKG")
    open_data.add_argument("--open-data-review-preview", action="store_true",
                           help="Render a pinned board as isolated offline HTML; no hosting")
    open_data.add_argument("--open-data-activation-rehearsal", action="store_true",
                           help="Verify an offline signed readback packet; never activate or send HTTP")
    open_data.add_argument("--open-data-manifest-rehearsal", action="store_true",
                           help="Validate a pinned Open Data registry offline; never activate or send HTTP")
    open_data.add_argument("--open-data-cas-rehearsal", action="store_true",
                           help="Commit a simulated receipt in a private local Git test ledger only")
    open_data.add_argument("--open-data-mobile-reconcile", action="store_true",
                           help="Verify a synthetic Termux PENDING against an independently pinned backup")
    open_data.add_argument("--open-data-mobile-readiness", action="store_true",
                           help="Read-only existing Phone Lab and optional pinned V3 signed rehearsal evidence")
    open_data.add_argument("--open-data-mobile-r02-preclaim", action="store_true",
                           help="Read-only HOLD report from a separately retained closed V3 SQLite copy")
    ap.add_argument("--r02-ledger-sha256", help="Expected SHA256 of the separately retained closed copy")
    ap.add_argument("--r02-ledger-id", help="Expected V3 ledger identifier")
    ap.add_argument("--r02-history-sha256", help="Expected pinned historical-consumption SHA256")
    ap.add_argument("--mobile-readiness-packet", type=Path)
    ap.add_argument("--mobile-readiness-packet-sha256")
    ap.add_argument("--mobile-readiness-ledger", type=Path)
    open_data.add_argument("--open-data-mobile-catalog-readback", action="store_true",
                           help="Read the pinned private LIST_ONLY review catalog; no transport")
    open_data.add_argument("--open-data-mobile-catalog-selection", action="store_true",
                           help="Operate the isolated catalog's version selection, not its ingestion head")
    ap.add_argument("--mobile-catalog-selection-action", choices=("migrate","readback","prior","reselect-current"))
    ap.add_argument("--mobile-catalog-selection-pin", help="Expected selection SHA or EMPTY for explicit migration")
    ap.add_argument("--mobile-catalog-proof-revision-sha256",
                    help="Local metadata proof for the pinned current revision or its immediate predecessor")
    direct_list = ap.add_mutually_exclusive_group()
    direct_list.add_argument("--mobile-city121340-original", action="store_true",
                    help="Import one privately preserved, pinned Taipei JSON LIST without a derived file")
    direct_list.add_argument("--mobile-culture151940-original", action="store_true",
                    help="Import one privately preserved, pinned Culture Express JSON LIST without a derived file")
    direct_list.add_argument("--mobile-taipei-original-pair", action="store_true",
                    help="Import the two pinned Taipei LIST originals as one isolated candidate")
    direct_list.add_argument("--mobile-moc6478-original", action="store_true",
                     help="Import one pinned local iCulture LIST into the isolated candidate catalog; no GET")
    ap.add_argument("--mobile-moc6478-manifest-sha256",
                     help="Required exact private iCulture LIST manifest digest")
    ap.add_argument("--mobile-city121340-manifest-sha256",
                    help="Independently retained exact private Taipei LIST manifest digest (not acquisition proof)")
    ap.add_argument("--mobile-catalog", action="store_true",
                    help="Store a pinned review-board projection in the isolated candidate SQLite catalog")
    open_data.add_argument("--open-data-mobile-batch-fixture", action="store_true",
                           help="Build a fresh isolated SQLite lab from pinned synthetic prior/current JSON")
    open_data.add_argument("--open-data-mobile-export", action="store_true",
                           help="Export the pinned synthetic Termux backup into an isolated candidate ZIP")
    open_data.add_argument("--open-data-mobile-lkg", action="store_true",
                           help="Select, read back, roll back or reselect an isolated synthetic LKG")
    open_data.add_argument("--open-data-mobile-lkg-preview", action="store_true",
                           help="Render the pinned SQLite-bound selection as a static offline HTML review")
    open_data.add_argument("--open-data-mobile-pwa-handoff", action="store_true",
                           help="Package the pinned synthetic selection for the local PWA candidate picker")
    ap.add_argument("--mobile-export-readback-sha256", default=None,
                    help="Read back an existing synthetic export against an independently retained ZIP SHA256")
    ap.add_argument("--mobile-batch-input-sha256", default=None)
    ap.add_argument("--mobile-bundle-sha256", default=None)
    ap.add_argument("--mobile-backup", type=Path, help="Independently pinned synthetic SQLite backup for LKG")
    ap.add_argument("--mobile-lkg-sha256", default=None,
                    help="Exact current candidate state SHA256, or EMPTY for first selection")
    ap.add_argument("--mobile-lkg-action", choices=("current","prior","reselect-current","readback"))
    ap.add_argument("--mobile-manifest-sha256", default=None)
    ap.add_argument("--mobile-readback-challenge", default=None)
    ap.add_argument("--registry-sha256", default=None, help="Independently supplied exact registry SHA256")
    ap.add_argument("--open-data-list-only", action="store_true",
                    help="Explicit file-only LIST evidence; no DETAIL claim or fallback")
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--tainex-native-audits-dir", type=Path, default=None,
                    help="Local archived SHA-pinned audit.json copies only; no GET")
    ap.add_argument("--previous-plan", type=Path, default=None,
                    help="Previous isolated plan.json, never formal data")
    ap.add_argument("--previous-sha256", default=None,
                    help="Exact SHA256 of previous isolated plan.json")
    args = ap.parse_args()
    r02_options = ("r02_ledger_sha256", "r02_ledger_id", "r02_history_sha256")
    if args.open_data_mobile_r02_preclaim:
        only = {"input", "open_data_mobile_r02_preclaim", *r02_options}
        if not all(getattr(args, name) is not None for name in r02_options) or any(
                name not in only and value is not None and value is not False
                for name, value in vars(args).items()):
            ap.error("R02 preclaim takes only a closed copy and its three pins; stdout only")
        result = review_mobile_r02_preclaim_copy(
            args.input, args.r02_ledger_sha256, args.r02_ledger_id, args.r02_history_sha256)
        print(json.dumps(result, sort_keys=True))
        return 2 if result["evidence_rejected"] else 0
    if any(getattr(args, name) is not None for name in r02_options):
        ap.error("R02 preclaim pins require --open-data-mobile-r02-preclaim")
    selector_args=(args.mobile_catalog_selection_action,args.mobile_catalog_selection_pin)
    if args.open_data_mobile_catalog_selection!=all(v is not None for v in selector_args) or (
            not args.open_data_mobile_catalog_selection and any(v is not None for v in selector_args)):
        ap.error("catalog selection requires its explicit action and expected selection pin")
    if args.mobile_catalog_proof_revision_sha256 is not None and not args.open_data_mobile_catalog_readback:
        ap.error("--mobile-catalog-proof-revision-sha256 requires --open-data-mobile-catalog-readback")
    if args.mobile_export_readback_sha256 is not None and not args.open_data_mobile_export:
        ap.error("--mobile-export-readback-sha256 requires --open-data-mobile-export")
    if args.mobile_moc6478_original != (args.mobile_moc6478_manifest_sha256 is not None):
        ap.error("--mobile-moc6478-original requires its exact manifest pin")
    if args.mobile_moc6478_original and not args.mobile_catalog:
        ap.error("--mobile-moc6478-original requires --mobile-catalog")
    if args.mobile_city121340_manifest_sha256 is not None and not args.mobile_city121340_original:
        ap.error("--mobile-city121340-manifest-sha256 requires --mobile-city121340-original")
    if args.mobile_city121340_original and not args.mobile_catalog:
        ap.error("--mobile-city121340-original requires --mobile-catalog")
    if args.mobile_culture151940_original and not args.mobile_catalog:
        ap.error("--mobile-culture151940-original requires --mobile-catalog")
    if args.mobile_taipei_original_pair and not args.mobile_catalog:
        ap.error("--mobile-taipei-original-pair requires --mobile-catalog")
    if args.mobile_catalog and not args.open_data_review_board:
        ap.error("--mobile-catalog requires --open-data-review-board")
    readiness = (args.mobile_readiness_packet, args.mobile_readiness_packet_sha256,
                 args.mobile_readiness_ledger)
    if args.open_data_mobile_readiness:
        if any(v is not None for v in (args.output, args.previous_plan, args.previous_sha256,
                args.archive_sha256, args.registry_sha256, args.tainex_native_audits_dir,
                args.mobile_bundle_sha256, args.mobile_lkg_sha256, args.mobile_lkg_action,
                args.mobile_backup, args.mobile_batch_input_sha256)) or args.open_data_list_only:
            ap.error("mobile readiness is a read-only stdout-only mode")
        if any(v is not None for v in readiness) and not all(v is not None for v in readiness):
            ap.error("mobile readiness needs all three optional evidence arguments together")
        result = review_mobile_operator_readiness(args.input, args.mobile_manifest_sha256,
                    args.mobile_readback_challenge, packet_path=readiness[0],
                    packet_sha256=readiness[1], sealed_ledger=readiness[2])
        print(json.dumps(result, sort_keys=True))
        return 2 if result["evidence_rejected"] else 0
    if any(v is not None for v in readiness):
        ap.error("mobile readiness evidence requires --open-data-mobile-readiness")
    if args.mobile_catalog or args.open_data_mobile_catalog_readback or args.open_data_mobile_catalog_selection:
        import sys
        if any(v is not None for v in (args.previous_plan,args.tainex_native_audits_dir,
                args.archive_sha256,args.registry_sha256,args.mobile_manifest_sha256,
                args.mobile_readback_challenge,args.mobile_lkg_action,args.mobile_lkg_sha256,
                args.mobile_backup,args.mobile_bundle_sha256,args.mobile_batch_input_sha256)) or args.open_data_list_only:
            ap.error("candidate catalog does not accept other input flags")
        try:
            if args.open_data_mobile_catalog_selection:
                if args.output is not None:
                    ap.error("candidate catalog selection reports to stdout only")
                result=select_mobile_candidate_catalog_revision(args.input,args.previous_sha256,
                    args.mobile_catalog_selection_action,args.mobile_catalog_selection_pin)
            elif args.open_data_mobile_catalog_readback:
                if args.output is not None:
                    ap.error("candidate catalog readback is stdout only")
                result=read_mobile_candidate_catalog(args.input,args.previous_sha256,
                    proof_revision=args.mobile_catalog_proof_revision_sha256)
            else:
                if args.output is None:
                    ap.error("candidate catalog requires --output")
                if args.input.resolve()==args.output.resolve() or (
                        args.output.exists() and args.output.samefile(args.input)):
                    raise ValueError("MOBILE_CANDIDATE_MANIFEST_COLLISION_HOLD")
                if (args.mobile_city121340_original or args.mobile_culture151940_original
                        or args.mobile_taipei_original_pair or args.mobile_moc6478_original):
                    original_manifest=args.input.absolute()
                    manifest_pin=(args.mobile_moc6478_manifest_sha256 if args.mobile_moc6478_original
                                  else args.mobile_city121340_manifest_sha256)
                    if manifest_pin is not None:
                        _gov_od_require(_gov_od_digest(manifest_pin),"MOBILE_CITY_INDEPENDENT_MANIFEST_PIN_HOLD")
                    manifest_raw=_mobile_candidate_city_original_bytes(original_manifest,16384)
                    if manifest_pin is not None:
                        _gov_od_require(_mobile_export_sha(manifest_raw)==manifest_pin,
                                        "MOBILE_CITY_INDEPENDENT_MANIFEST_PIN_HOLD")
                    manifest=_ce_json(manifest_raw)
                    city_input_quality={} if manifest_pin is not None and not args.mobile_moc6478_original else None
                    result=write_mobile_candidate_catalog(
                        manifest,args.output,args.previous_sha256,city_original_manifest=original_manifest,
                        culture_original=args.mobile_culture151940_original,
                        taipei_original_pair=args.mobile_taipei_original_pair,
                        city_input_quality=city_input_quality,moc_original=args.mobile_moc6478_original)
                    if manifest_pin is not None:
                        result={**result,"independent_manifest_sha256":manifest_pin}
                        if city_input_quality is not None:
                            result["source_field_quality"]=city_input_quality
                else:
                    manifest=_ce_json(_tourism_read(args.input,16384))
                    result=write_mobile_candidate_catalog(manifest,args.output,args.previous_sha256)
        except (_MobileCandidateBootstrapUncertain,_MobileCandidateAppendUncertain) as exc:
            print(json.dumps({"decision":str(exc),"expected_revision_sha256":exc.expected_revision,
                              "next_action":"READBACK_ONLY_DO_NOT_REPLAY","production_authority":False,
                              "pilot":"NOT_ACTIVE","publisher":"DISABLED"},sort_keys=True),file=sys.stderr)
            return 2
        except (OSError,ValueError,sqlite3.Error,TypeError,AttributeError) as exc:
            reason=str(exc)
            print(reason if re.fullmatch(r"[A-Z0-9_]{1,90}",reason)
                  else "MOBILE_CANDIDATE_INPUT_OR_OUTPUT_HOLD",file=sys.stderr)
            return 2
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.output is None:
        ap.error("the following arguments are required: --output")
    if args.open_data_list_only and not (args.tourism_7778 or args.ntpc_123038 or args.taipei_151940 or args.taipei_121340):
        ap.error("--open-data-list-only requires an Open Data adapter")
    if args.registry_sha256 is not None and not args.open_data_manifest_rehearsal:
        ap.error("--registry-sha256 requires the registry rehearsal")
    if args.archived_candidate_quality:
        import sys
        if any(v is not None for v in (args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir,
                args.mobile_readback_challenge,args.mobile_bundle_sha256,args.mobile_lkg_sha256,
                args.mobile_lkg_action,args.mobile_backup,args.mobile_manifest_sha256,
                args.mobile_batch_input_sha256)):
            ap.error("archived quality accepts only the pinned carrier and isolated output")
        try:
            result = write_archived_candidate_quality(args.input, args.archive_sha256, args.output, Path.cwd())
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            reason = str(exc)
            print(reason if re.fullmatch(r"[A-Z0-9_]{1,90}", reason)
                  else "QUALITY_INPUT_OR_OUTPUT_HOLD", file=sys.stderr)
            return 2
        print(json.dumps(result, sort_keys=True))
        return 0
    if args.archive_sha256 is not None:
        ap.error("archive pin requires the archived candidate quality mode")
    if args.open_data_mobile_batch_fixture:
        import sys
        if any(v is not None for v in (args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir,
                args.mobile_readback_challenge,args.mobile_bundle_sha256,args.mobile_lkg_sha256,
                args.mobile_lkg_action,args.mobile_backup,args.mobile_manifest_sha256)):
            ap.error("mobile batch fixture does not accept other input flags")
        try:
            result=build_mobile_lab_batch_fixture(args.input,args.mobile_batch_input_sha256,args.output,Path.cwd())
        except (ValueError,OSError,sqlite3.Error,TypeError,AttributeError) as exc:
            reason=str(exc)
            print(reason if re.fullmatch(r"[A-Z0-9_]{1,90}",reason)
                  else "MOBILE_BATCH_INPUT_OR_OUTPUT_HOLD",file=sys.stderr)
            return 2
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.mobile_batch_input_sha256 is not None:
        ap.error("mobile batch input pin requires the batch fixture mode")
    if args.open_data_mobile_lkg or args.open_data_mobile_lkg_preview or args.open_data_mobile_pwa_handoff:
        import sys
        if any(v is not None for v in (args.previous_plan,args.previous_sha256,
                args.tainex_native_audits_dir,args.mobile_readback_challenge)):
            ap.error("mobile LKG does not accept other input flags")
        if (args.mobile_backup is None)!=(args.mobile_manifest_sha256 is None):
            ap.error("mobile LKG provenance requires both --mobile-backup and --mobile-manifest-sha256")
        if (args.open_data_mobile_lkg_preview or args.open_data_mobile_pwa_handoff) and (
                args.mobile_backup is None or args.mobile_lkg_action is not None):
            mode = "mobile LKG preview" if args.open_data_mobile_lkg_preview else "mobile PWA handoff"
            ap.error(mode + " requires pinned SQLite provenance and no selection action")
        try:
            if args.open_data_mobile_lkg_preview:
                result=preview_mobile_lab_lkg(args.input,args.mobile_bundle_sha256,args.output,Path.cwd(),
                                             args.mobile_lkg_sha256,backup=args.mobile_backup,
                                             manifest_pin=args.mobile_manifest_sha256)
            elif args.open_data_mobile_pwa_handoff:
                result=export_mobile_lab_pwa_handoff(args.input,args.mobile_bundle_sha256,args.output,Path.cwd(),
                                                     args.mobile_lkg_sha256,backup=args.mobile_backup,
                                                     manifest_pin=args.mobile_manifest_sha256)
            else:
                result=select_mobile_lab_lkg(args.input,args.mobile_bundle_sha256,args.output,Path.cwd(),
                                             args.mobile_lkg_action,args.mobile_lkg_sha256,
                                             backup=args.mobile_backup,manifest_pin=args.mobile_manifest_sha256)
        except (ValueError,OSError,sqlite3.Error,TypeError,AttributeError) as exc:
            reason=str(exc)
            print(reason if re.fullmatch(r"[A-Z0-9_]{1,90}",reason)
                  else "MOBILE_LKG_INPUT_OR_OUTPUT_HOLD",file=sys.stderr)
            return 2
        print(json.dumps(result,sort_keys=True))
        return 0
    if any(v is not None for v in (args.mobile_bundle_sha256,args.mobile_lkg_sha256,args.mobile_lkg_action,args.mobile_backup)):
        ap.error("mobile LKG options require an LKG selection or preview")
    if args.open_data_mobile_reconcile:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            ap.error("mobile reconciliation does not accept other input flags")
        target=_isolated_snapshot_path(args.output,Path.cwd(),boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
        result=reconcile_mobile_lab_backup(args.input,args.mobile_manifest_sha256,args.mobile_readback_challenge)
        write_isolated(result,target,Path.cwd())
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.open_data_mobile_export:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir,
                args.mobile_readback_challenge)):
            ap.error("mobile export does not accept other input flags")
        import sys
        try:
            result=export_mobile_lab_review(args.input,args.mobile_manifest_sha256,args.output,Path.cwd(),
                                            readback_sha256=args.mobile_export_readback_sha256)
        except (ValueError,OSError,sqlite3.Error,TypeError,AttributeError) as exc:
            reason=str(exc)
            print(reason if re.fullmatch(r"[A-Z0-9_]{1,90}",reason)
                  else "MOBILE_EXPORT_INPUT_OR_OUTPUT_HOLD",file=sys.stderr)
            return 2
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.mobile_manifest_sha256 is not None or args.mobile_readback_challenge is not None:
        ap.error("mobile options require a mobile rehearsal mode")
    if args.open_data_cas_rehearsal:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            raise ValueError("OD_CAS_PRIOR_FLAGS_HOLD")
        if args.input.resolve()==args.output.resolve() or (args.output.exists() and args.output.samefile(args.input)):
            raise ValueError("OD_CAS_INPUT_OUTPUT_COLLISION_HOLD")
        target=_isolated_snapshot_path(args.output,Path.cwd(),boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
        result=_government_open_data_cas_file(args.input,Path.cwd())
        write_isolated(result,target,Path.cwd())
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.open_data_manifest_rehearsal:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            raise ValueError("OD_REGISTRY_PRIOR_FLAGS_HOLD")
        if args.input.resolve()==args.output.resolve() or (args.output.exists() and args.output.samefile(args.input)):
            raise ValueError("OD_REGISTRY_INPUT_OUTPUT_COLLISION_HOLD")
        registry, aliases = validate_government_open_data_registry(
            _tourism_read(args.input, 262144), args.registry_sha256)
        result = {"decision":"REGISTRY_REHEARSAL_NOT_ACTIVE","pilot_active":False,
                  "accepted_candidates":len(registry),"alias_count":len(aliases),
                  "datasets":sorted(registry),"registry_sha256":args.registry_sha256,
                  "native_get":0,"source_claims":0,"published_delta":0,
                  "commit_permitted":False,"release_state":HOLD}
        write_isolated(result,args.output,Path.cwd())
        print(json.dumps(result,sort_keys=True))
        return 0
    if args.open_data_activation_rehearsal:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            raise ValueError("OD_ACTIVATION_PRIOR_FLAGS_HOLD")
        if args.input.resolve()==args.output.resolve() or (args.output.exists() and args.output.samefile(args.input)):
            raise ValueError("OD_ACTIVATION_INPUT_OUTPUT_COLLISION_HOLD")
        result=_government_activation_rehearsal_file(args.input)
        digest=write_isolated(result,args.output,Path.cwd())
        print(json.dumps({"decision":result["decision"],"pilot_active":False,
                          "isolated_sha256":digest,"native_get":0},sort_keys=True))
        return 0
    if args.open_data_board_diff:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            raise ValueError("OD_DIFF_PRIOR_FLAGS_HOLD")
        result,digest=_open_data_board_diff_file(args.input,args.output)
        print(json.dumps({"decision":result["decision"],"counts":result["counts"],
                          "isolated_sha256":digest,"native_get":0,"published_delta":0},sort_keys=True))
        return 0
    source = json.loads(args.input.read_text(encoding="utf-8"))
    if args.open_data_review_preview:
        if any((args.previous_plan,args.previous_sha256,args.tainex_native_audits_dir)):
            raise ValueError("OD_PREVIEW_PRIOR_FLAGS_HOLD")
        digest=_open_data_preview_file(source,args.input,args.output)
        print(json.dumps({"decision":"OFFLINE_PREVIEW_ONLY","html_sha256":digest,
                          "native_get":0,"published_delta":0},sort_keys=True))
        return 0
    if args.open_data_review_board:
        if args.previous_plan is not None or args.tainex_native_audits_dir is not None:
            raise ValueError("OD_BOARD_PRIOR_PATH_MODE_HOLD")
        if args.input.resolve()==args.output.resolve() or (args.output.exists() and args.output.samefile(args.input)):
            raise ValueError("OD_BOARD_MANIFEST_OUTPUT_COLLISION_HOLD")
        result,digest=_open_data_review_board_file(source,args.output,args.previous_sha256)
        print(json.dumps({"decision":result["decision"],"coverage":result["coverage"],
                          "isolated_sha256":digest,"identity_merges":0,"native_get":0,"published_delta":0},sort_keys=True))
        return 0
    if args.taipei_151940 or args.taipei_121340:
        if args.previous_plan is not None or args.tainex_native_audits_dir is not None:
            raise ValueError("CE_CROSS_SOURCE_SNAPSHOT_HOLD")
        result,digest=_cultureexpress_file_candidate(source,args.input,args.output,args.previous_sha256,
                                                        city_portal=args.taipei_121340)
        print(json.dumps({"decision":result["decision"],"evidence_mode":"LIST_ONLY",
                          "detail_decision":"HOLD","coverage":result["coverage"],
                          "isolated_sha256":digest,"native_get":0,"published_delta":0},sort_keys=True))
        return 0
    if args.tourism_7778 or args.ntpc_123038:
        if any((args.previous_plan, args.tainex_native_audits_dir)):
            raise ValueError("TOURISM_CROSS_SOURCE_SNAPSHOT_HOLD")
        result = _open_data_file_review(source, args.input, municipal=args.ntpc_123038,
                                        list_only=args.open_data_list_only, output=args.output)
        digest = _write_tourism_lkg(result, args.output, Path.cwd(), args.previous_sha256)
        print(json.dumps({"decision": result["decision"], "review_rows": 1,
                          "isolated_sha256": digest, "native_get": 0, "published_delta": 0},
                         sort_keys=True))
        return 0

    if (args.previous_plan is None) != (args.previous_sha256 is None):
        raise ValueError("PRIOR_SNAPSHOT_PAIR_HOLD")
    if args.previous_plan is not None and "previous" in source:
        raise ValueError("AMBIGUOUS_PRIOR_LKG_HOLD")
    previous = (load_previous_snapshot(args.previous_plan, args.previous_sha256,
                                       Path.cwd())
                if args.previous_plan is not None
                else source.get("previous", []))
    result = plan(source["packets"], previous=previous,
                  as_of=utc(source["as_of"]),
                  archived_native=(archived_inputs(args.tainex_native_audits_dir)
                                   if args.tainex_native_audits_dir else []),
                  raw_pairs=source.get("raw_pairs", []))
    digest = write_isolated(result, args.output, Path.cwd())
    print(json.dumps({"decision": result["decision"],
                      "source_reader_qualified": result["source_reader_qualified"],
                      "independently_accepted_fields": 0,
                      "archived_native_receipt_qualified": result["archived_native_receipt_qualified"],
                      "native_get": 0, "published_delta": 0,
                      "raw_pair_identity_parsed_unattested": result["raw_pair_identity_parsed_unattested"],
                      "isolated_sha256": digest}, sort_keys=True))
    return 0 if (result["source_reader_qualified"] or
                 result["archived_native_receipt_qualified"]) else 49



# Source-claim blocker resolution: GitHub protected-ref reservation, not GET authority.
# A six-hour sliding exclusion cannot be enforced by ONE six-hour bucket ref:
# attempts on opposite sides of a bucket boundary would both succeed.
# Reserve current AND next buckets. Any two starts <6h apart overlap at
# least one ref; create-ref uniqueness makes at most one pair complete.
# A crash/partial reservation is NEVER cleaned up: availability loses to safety.
# This is a staging provider; live HTTP remains HOLD until independent ruleset
# rejection and cross-host tests are witnessed on real GitHub.
CLAIM_SLOT_SECONDS = 6 * 3600
CLAIM_REPO = "easonliu714/event_scraper_public"
CLAIM_SOURCES = frozenset(("tainex", "famiticket", "tmc", "opentix", "ticc", "tpac"))
CLAIM_RULESET_INCLUDE = "refs/heads/source-claims/*"
CLAIM_REQUIRED_RULES = frozenset(("update", "deletion", "non_fast_forward"))
# Real deletion denial, independent hosts, sliding time, crash/retention and
# authority have not passed. Do not consume protected source Claim refs merely
# because the policy permits a future single-shot TaiNEX HTTP capture.
CLAIM_REAL_ENFORCEMENT_RELEASED = False


def claim_ref_plan(source, github_server_at):
    """Two intersecting immutable reservations; not a permit for official GET."""
    if source not in CLAIM_SOURCES:
        raise ValueError("CLAIM_UNREGISTERED_SOURCE_HOLD")
    at = github_server_at
    if (type(at) is not datetime or at.tzinfo is None or
            at.utcoffset() is None):
        raise ValueError("CLAIM_SERVER_CLOCK_HOLD")
    bucket = int(at.astimezone(timezone.utc).timestamp()) // CLAIM_SLOT_SECONDS
    if bucket < 0:
        raise ValueError("CLAIM_SERVER_CLOCK_HOLD")
    return tuple("refs/heads/source-claims/" + source + "-b" +
                 str(i).zfill(10) for i in (bucket, bucket + 1))


def _claim_ruleset_verified(api):
    """Inspect actual active branch ruleset; absence or ambiguity is HOLD."""
    status, rows, _ = api("GET", "/repos/" + CLAIM_REPO + "/rulesets", None)
    if status != 200 or not isinstance(rows, list):
        raise ValueError("CLAIM_RULESET_LIST_HOLD")
    qualified = 0
    for row in rows:
        if not isinstance(row, dict) or type(row.get("id")) is not int:
            continue
        status, rule, _ = api(
            "GET", "/repos/" + CLAIM_REPO + "/rulesets/" + str(row["id"]), None)
        if status != 200 or not isinstance(rule, dict):
            raise ValueError("CLAIM_RULESET_DETAIL_HOLD")
        if rule.get("enforcement") != "active" or rule.get("target") != "branch":
            continue
        cond = rule.get("conditions")
        names = cond.get("ref_name") if isinstance(cond, dict) else None
        if not isinstance(names, dict):
            continue
        # The live GitHub ruleset must cover the entire Claim namespace.
        # An exclusion or a wider include could silently exempt a protected
        # ref; a privileged current actor is not an immutable Claim writer.
        if (names.get("include") != [CLAIM_RULESET_INCLUDE]
                or names.get("exclude") != []):
            raise ValueError("CLAIM_RULESET_SCOPE_GAP_HOLD")
        if (rule.get("bypass_actors") != []
                or rule.get("current_user_can_bypass") != "never"):
            raise ValueError("CLAIM_RULESET_BYPASS_HOLD")
        types = {r.get("type") for r in rule.get("rules", [])
                 if isinstance(r, dict)}
        if not CLAIM_REQUIRED_RULES.issubset(types) or "creation" in types:
            raise ValueError("CLAIM_RULESET_RULES_HOLD")
        qualified += 1
    if qualified != 1:
        raise ValueError("CLAIM_RULESET_NOT_EXACTLY_ONE_ACTIVE_HOLD")


def reserve_protected_claim(source, anchor_sha, api):
    """Reserve two protected refs, with no retries/deletion and NO live GET permit.

    api(method, repository-relative path, JSON payload) must use authenticated
    GitHub REST and return (HTTP status, parsed JSON, GitHub HTTP Date as aware
    datetime). Only a controlled engineering host may supply it. This module
    does NOT provide a network transport, GitHub credential or public dispatch.
    """
    # Strict preflight: even a successful protected-ref reservation is a
    # permanent side effect. UNKNOWN/HOLD must not consume a source Claim.
    if not CLAIM_REAL_ENFORCEMENT_RELEASED:
        raise ValueError("CLAIM_REAL_ENFORCEMENT_UNVERIFIED_NO_RESERVATION_HOLD")
    if (not isinstance(anchor_sha, str) or
            re.fullmatch(r"[0-9a-f]{40}", anchor_sha, re.ASCII) is None):
        raise ValueError("CLAIM_ANCHOR_SHA_HOLD")
    _claim_ruleset_verified(api)
    status, head, server_at = api(
        "GET", "/repos/" + CLAIM_REPO + "/git/ref/heads/main", None)
    if (status != 200 or not isinstance(head, dict) or
            not isinstance(head.get("object"), dict) or
            head["object"].get("sha") != anchor_sha):
        raise ValueError("CLAIM_ANCHOR_MAIN_DRIFT_HOLD")
    refs = claim_ref_plan(source, server_at)
    for ref in refs:
        status, created, at = api(
            "POST", "/repos/" + CLAIM_REPO + "/git/refs",
            {"ref": ref, "sha": anchor_sha})
        if status != 201 or not isinstance(created, dict) or created.get("ref") != ref:
            raise ValueError("CLAIM_CREATE_REF_COLLISION_OR_DENIED_HOLD")
        if claim_ref_plan(source, at) != refs:
            raise ValueError("CLAIM_SERVER_CLOCK_CROSSED_BUCKET_HOLD")
    for ref in refs:
        status, got, at = api(
            "GET", "/repos/" + CLAIM_REPO + "/git/ref/" +
            ref.removeprefix("refs/"), None)
        if (status != 200 or not isinstance(got, dict) or
                got.get("ref") != ref or
                not isinstance(got.get("object"), dict) or
                got["object"].get("sha") != anchor_sha or
                claim_ref_plan(source, at) != refs):
            raise ValueError("CLAIM_REF_READBACK_OR_CLOCK_HOLD")
    _claim_ruleset_verified(api)
    return {
        "source": source, "refs": list(refs), "anchor_sha": anchor_sha,
        "reserved_ref_count": 2,
        "decision": "HOLD_REAL_RULESET_NEGATIVE_AND_TWO_HOST_VERIFICATION",
        "claim_provider_candidate": True,
        "independent_cross_host_verified": False,
        "native_get_allowed": False, "source_ready": False,
        "published": False, "cleanup_allowed": False,
    }



class GitHubClaimREST:
    """Controlled-host-only authenticated GitHub REST transport.

    Does not fetch source websites. No retries, token logging, or environment
    auto-discovery. Caller must supply the secret out-of-band. All requests
    are constrained to this repo; HTTP Date must be fresh and timezone-aware.
    """

    def __init__(self, token):
        if not isinstance(token, str) or len(token) < 16 or any(
                ch.isspace() for ch in token):
            raise ValueError("CLAIM_TOKEN_NOT_PROVIDED_HOLD")
        self._token = token

    def __call__(self, method, path, payload):
        from email.utils import parsedate_to_datetime
        from urllib.error import HTTPError
        from urllib.request import Request, urlopen
        if method not in ("GET", "POST") or not isinstance(path, str):
            raise ValueError("CLAIM_REST_METHOD_HOLD")
        prefix = "/repos/" + CLAIM_REPO + "/"
        if (not path.startswith(prefix) or "?" in path or "#" in path or
                ".." in path or "//" in path):
            raise ValueError("CLAIM_REST_PATH_HOLD")
        # Security boundary: this credential must not become a generic
        # GitHub ref writer. Only source-bucket Claim refs covered by the
        # exact protected Ruleset are eligible for creation; never main,
        # arbitrary branches, test/validation refs or other repository APIs.
        sources = "(?:" + "|".join(sorted(CLAIM_SOURCES)) + ")"
        bucket_ref = r"source-claims/" + sources + r"-b[0-9]{10}"
        relative = path[len(prefix):]
        if method == "GET":
            if payload is not None:
                raise ValueError("CLAIM_REST_GET_BODY_HOLD")
            if not (relative in ("rulesets", "git/ref/heads/main")
                    or re.fullmatch(r"rulesets/[1-9][0-9]*", relative, re.ASCII)
                    or re.fullmatch(r"git/ref/heads/" + bucket_ref,
                                    relative, re.ASCII)):
                raise ValueError("CLAIM_REST_GET_SCOPE_HOLD")
        else:
            if (relative != "git/refs" or type(payload) is not dict
                    or set(payload) != {"ref", "sha"}):
                raise ValueError("CLAIM_REST_POST_SCOPE_HOLD")
            if (not isinstance(payload["ref"], str)
                    or re.fullmatch(r"refs/heads/" + bucket_ref,
                                    payload["ref"], re.ASCII) is None):
                raise ValueError("CLAIM_REST_POST_UNPROTECTED_REF_HOLD")
            if (not isinstance(payload["sha"], str)
                    or re.fullmatch(r"[0-9a-f]{40}", payload["sha"],
                                    re.ASCII) is None):
                raise ValueError("CLAIM_REST_POST_ANCHOR_HOLD")
        # A direct transport call must never consume a protected source Claim
        # while the independent real-enforcement Gate is still HOLD. The
        # higher-level reservation preflight alone is not a side-effect guard.
        if method == "POST" and not CLAIM_REAL_ENFORCEMENT_RELEASED:
            raise ValueError("CLAIM_REAL_ENFORCEMENT_UNVERIFIED_NO_RESERVATION_HOLD")
        body = (json.dumps(payload, separators=(",", ":")).encode("utf-8")
                if payload is not None else None)
        req = Request(
            "https://api.github.com" + path, data=body, method=method,
            headers={"Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28",
                     "Authorization": "Bearer " + self._token,
                     "Cache-Control": "no-cache",
                     "User-Agent": "EventRadarSourceClaim/1.0",
                     **({"Content-Type": "application/json"}
                        if body is not None else {})})
        # A GitHub API redirect must not forward the Claim credential to
        # another host. Treat 3xx as terminal; no redirects or retries.
        from urllib.request import HTTPRedirectHandler, build_opener

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        try:
            response = build_opener(NoRedirect).open(req, timeout=12)
        except HTTPError as exc:
            response = exc
        with response:
            status = response.status
            stamp = response.headers.get("Date")
            if not stamp:
                raise ValueError("CLAIM_GITHUB_SERVER_DATE_MISSING_HOLD")
            try:
                at = parsedate_to_datetime(stamp).astimezone(timezone.utc)
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError("CLAIM_GITHUB_SERVER_DATE_INVALID_HOLD") from exc
            if abs((datetime.now(timezone.utc) - at).total_seconds()) > 120:
                raise ValueError("CLAIM_GITHUB_SERVER_CLOCK_STALE_HOLD")
            raw = response.read(524289)
            if len(raw) > 524288:
                raise ValueError("CLAIM_REST_RESPONSE_TOO_LARGE_HOLD")
        try:
            obj = json.loads(raw) if raw else None
        except (ValueError, UnicodeError) as exc:
            raise ValueError("CLAIM_REST_INVALID_JSON_HOLD") from exc
        # Any HTTP error is terminal. A 422 create-ref collision is returned
        # to the caller and then fails closed without retrying or deleting.
        return status, obj, at



# TaiNEX native-source P0: an actual bounded transport and robots/receipt path.
# Owner has NOT released native GET: this source-specific collector is fail-closed
# at entry until real cross-host Claim and source request-budget evidence pass.
# Existing archived and caller-supplied raw adapters remain unchanged.
TAINEX_ROBOTS = "https://www.tainex.com.tw/robots.txt"
TAINEX_USER_AGENT = "EventRadarSourceReview"
TAINEX_MAX_HTTP_BYTES = 1048576
TAINEX_OWNER_LIVE_GET_RELEASED = False


def _tainex_require_attested_egress():
    from urllib.request import getproxies

    # An ambient proxy would put requests and logs outside the attested route.
    # Fail closed rather than attempting to bypass a configured proxy.
    if any(name.lower() != "no" for name in getproxies()):
        raise ValueError("TAINEX_UNATTESTED_PROXY_HOLD")


def _tainex_bounded_http_get(url):
    """No redirect, cookies, login, retries, or implicit alternate URLs."""
    # Production HTTP transport is independently fail-closed. A direct
    # invocation must not bypass the capture entry-point or consume any
    # official TaiNEX request while either real release Gate remains HOLD.
    if not (CLAIM_REAL_ENFORCEMENT_RELEASED and TAINEX_OWNER_LIVE_GET_RELEASED):
        raise ValueError("TAINEX_NATIVE_TRANSPORT_RELEASE_HOLD")
    if TAINEX_A2_LIVE_PROVIDER is None:
        raise ValueError("TAINEX_A2_NATIVE_PROVIDER_NOT_CONFIGURED_HOLD")
    from urllib.error import HTTPError, URLError
    from urllib.request import Request, HTTPRedirectHandler, ProxyHandler, build_opener

    _tainex_require_attested_egress()
    # LIST chooses the actual event ID; permit only canonical TaiNEX detail
    # paths, never caller-supplied hosts, query strings or arbitrary URLs.
    if url not in (TAINEX_ROBOTS, REGISTRY["tainex"]["module"].LIST):
        try:
            _raw_source_detail_id(REGISTRY["tainex"], url)
        except (ValueError, TypeError) as exc:
            raise ValueError("TAINEX_HTTP_URL_ALLOWLIST_HOLD") from exc

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    req = Request(url, method="GET",
                  headers={"User-Agent": TAINEX_USER_AGENT + "/1.0",
                           "Accept": "text/plain" if url == TAINEX_ROBOTS
                           else "text/html",
                           "Cache-Control": "no-cache"})
    try:
        response = build_opener(ProxyHandler({}), NoRedirect).open(req, timeout=12)
    except HTTPError as exc:
        response = exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ValueError("TAINEX_HTTP_TRANSPORT_HOLD") from exc
    with response:
        status = response.status
        final_url = response.geturl()
        media = response.headers.get("Content-Type", "").split(";", 1)[0].lower().strip()
        cap = 65536 if url == TAINEX_ROBOTS else TAINEX_MAX_HTTP_BYTES
        body = response.read(cap + 1)
    return {"status": status, "url": final_url,
            "content_type": media, "body": body,
            "observed_at": datetime.now(timezone.utc).isoformat()}


def _tainex_verified_response(reply, url, role):
    """Reject redirect, 403/429, HTML challenge, oversized or ambiguous bytes."""
    if not isinstance(reply, dict) or reply.get("url") != url:
        raise ValueError("TAINEX_" + role + "_REDIRECT_OR_URL_HOLD")
    if type(reply.get("status")) is not int or reply["status"] != 200:
        raise ValueError("TAINEX_" + role + "_HTTP_STATUS_HOLD")
    expected = ("text/plain",) if role == "ROBOTS" else (
        "text/html", "application/xhtml+xml")
    if reply.get("content_type") not in expected:
        raise ValueError("TAINEX_" + role + "_CONTENT_TYPE_HOLD")
    raw = reply.get("body")
    cap = 65536 if role == "ROBOTS" else TAINEX_MAX_HTTP_BYTES
    if not isinstance(raw, bytes) or not 0 < len(raw) <= cap or b"\x00" in raw:
        raise ValueError("TAINEX_" + role + "_BODY_HOLD")
    seen = utc(reply.get("observed_at"))
    if abs((datetime.now(timezone.utc) - seen).total_seconds()) > 120:
        raise ValueError("TAINEX_" + role + "_CLOCK_HOLD")
    return {"role": role, "url": url, "http_status": 200,
            "content_type": reply["content_type"],
            "observed_at": seen.isoformat(),
            "body_bytes": len(raw), "body_sha256": hashlib.sha256(raw).hexdigest()}


def _tainex_robots_delay(raw, detail_url=None):
    """Check LIST and, once selected, its exact DETAIL against the same robots."""
    from urllib.robotparser import RobotFileParser
    try:
        content = raw.decode("utf-8-sig", errors="strict")
    except UnicodeError as exc:
        raise ValueError("TAINEX_ROBOTS_ENCODING_HOLD") from exc
    if not re.search(r"(?im)^\s*user-agent\s*:", content):
        raise ValueError("TAINEX_ROBOTS_DIRECTIVES_MISSING_HOLD")
    # Security: RobotFileParser silently ignores fractional/malformed
    # Crawl-delay values (e.g. 30.5 -> None). Never fall back to 10 seconds
    # when the official robots file declares a delay we cannot honor.
    declared_delays = re.findall(
        r"(?im)^\s*crawl-delay\s*:\s*([^\r\n#]*)", content)
    if any(re.fullmatch(r"[0-9]+", value.strip(), re.ASCII) is None
           for value in declared_delays):
        raise ValueError("TAINEX_ROBOTS_DELAY_FORMAT_HOLD")
    # RobotFileParser silently ignores malformed Request-rate directives.
    # A real robots policy may limit requests more strictly than Crawl-delay.
    # Validate every declared rate before interpreting the applicable group.
    declared_rates = re.findall(
        r"(?im)^\s*request-rate\s*:\s*([^\r\n#]*)", content)
    if any(re.fullmatch(r"[1-9][0-9]{0,5}/[1-9][0-9]{0,5}",
                        value.strip(), re.ASCII) is None
           for value in declared_rates):
        raise ValueError("TAINEX_ROBOTS_RATE_FORMAT_HOLD")
    parser = RobotFileParser()
    parser.parse(content.splitlines())
    urls = [REGISTRY["tainex"]["module"].LIST]
    if detail_url is not None:
        try:
            _raw_source_detail_id(REGISTRY["tainex"], detail_url)
        except (ValueError, TypeError) as exc:
            raise ValueError("TAINEX_ROBOTS_DETAIL_URL_HOLD") from exc
        urls.append(detail_url)
    if not all(parser.can_fetch(TAINEX_USER_AGENT + "/1.0", url)
               for url in urls):
        raise ValueError("TAINEX_ROBOTS_DISALLOW_HOLD")
    delay = parser.crawl_delay(TAINEX_USER_AGENT + "/1.0")
    if delay is None:
        delay = parser.crawl_delay("*")
    if delay is not None and (type(delay) is not int or delay < 0 or delay > 300):
        raise ValueError("TAINEX_ROBOTS_DELAY_HOLD")
    rate = parser.request_rate(TAINEX_USER_AGENT + "/1.0")
    if rate is None:
        rate = parser.request_rate("*")
    rate_delay = 0
    if rate is not None:
        if (type(rate.requests) is not int or type(rate.seconds) is not int
                or rate.requests <= 0 or rate.seconds <= 0):
            raise ValueError("TAINEX_ROBOTS_RATE_HOLD")
        # Conservative uniform spacing honors requests/seconds even when
        # a burst would technically be permitted; round up, never down.
        rate_delay = (rate.seconds + rate.requests - 1) // rate.requests
        if rate_delay > 300:
            raise ValueError("TAINEX_ROBOTS_RATE_HOLD")
    return max(10, delay or 0, rate_delay)



def _tainex_select_list_detail(raw, listing_url):
    """Choose first visible canonical event edge in official LIST order.

    No historical /event/691 pinning, external hosts or unlabelled links.
    Duplicated event edges fail closed instead of silently choosing a title.
    This is an ID-selection policy, NOT native-source or field acceptance.
    """
    if listing_url != REGISTRY["tainex"]["module"].LIST:
        raise ValueError("TAINEX_LIST_URL_HOLD")
    try:
        parser = _RawPairHTML()
        parser.feed(raw.decode("utf-8", errors="strict"))
        parser.close()
    except UnicodeError as exc:
        raise ValueError("TAINEX_LIST_UTF8_HOLD") from exc
    choices, seen = [], set()
    for href, title in parser.links:
        candidate = parser.list_link_url(listing_url, href)
        try:
            _raw_source_detail_id(REGISTRY["tainex"], candidate)
        except (ValueError, TypeError):
            continue
        if (not isinstance(title, str) or not 0 < len(title) <= 200
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in title)):
            raise ValueError("TAINEX_LIST_TITLE_HOLD")
        if candidate in seen:
            raise ValueError("TAINEX_LIST_DUPLICATE_ID_HOLD")
        seen.add(candidate)
        choices.append(candidate)
    if not choices:
        raise ValueError("TAINEX_LIST_NO_CANONICAL_EVENT_HOLD")
    return choices[0]


def _tainex_sync_directory(directory):
    """Fsync journal directory metadata; unsupported hosts fail closed.

    File fsync does not guarantee persistence of a newly created filename.
    This local guard is not proof of power-loss survival or cross-host Claims.
    """
    import os
    if (os.name != "posix" or not hasattr(os, "O_DIRECTORY")
            or not hasattr(os, "O_NOFOLLOW")):
        raise ValueError("TAINEX_DIRECTORY_FSYNC_UNSUPPORTED_HOLD")
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError as exc:
        raise ValueError("TAINEX_DIRECTORY_FSYNC_HOLD") from exc


def _tainex_attempt_directory(repo_root, archive_id):
    """Reserve an exclusive local journal before any official HTTP request.

    A crash or failed DETAIL must not erase the LIST request intent/response.
    Existing attempt IDs are never resumed or overwritten; the Claim stays
    consumed. This is isolated evidence, not a native-source acceptance Gate.
    """
    import os
    if not isinstance(archive_id, str) or not re.fullmatch(
            r"[a-z0-9][a-z0-9_-]{0,63}", archive_id, flags=re.ASCII):
        raise ValueError("TAINEX_ATTEMPT_ID_HOLD")
    root = Path(repo_root).resolve(strict=True)
    isolated = root / "_isolated_review"
    if isolated.is_symlink():
        raise ValueError("TAINEX_ATTEMPT_SYMLINK_HOLD")
    isolated.mkdir(exist_ok=True)
    _tainex_sync_directory(root)
    base = isolated / "tainex_http_attempts"
    if base.is_symlink():
        raise ValueError("TAINEX_ATTEMPT_SYMLINK_HOLD")
    base.mkdir(exist_ok=True)
    _tainex_sync_directory(isolated)
    if not base.resolve().is_relative_to(root):
        raise ValueError("TAINEX_ATTEMPT_ISOLATION_HOLD")
    target = base / archive_id
    if target.is_symlink():
        raise ValueError("TAINEX_ATTEMPT_SYMLINK_HOLD")
    try:
        target.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("TAINEX_ATTEMPT_REPLAY_HOLD") from exc
    _tainex_sync_directory(base)
    _tainex_sync_directory(target)
    return target


def _tainex_journal_get(target, role, url, transport):
    """Fsync pre-GET intent, then persist response bytes before validation.

    Non-200/403/429 responses are retained as failures, never accepted.
    A transport crash leaves the durable intent without an invented response.
    """
    import os
    if role not in ("ROBOTS", "LIST", "DETAIL"):
        raise ValueError("TAINEX_ATTEMPT_ROLE_HOLD")
    stem = role.lower()
    intent = {"kind": "TAINEX_HTTP_INTENT_V1", "role": role, "url": url,
              "created_at": datetime.now(timezone.utc).isoformat(),
              "native_source_accepted": False, "published": False}
    with (target / (stem + ".intent.json")).open("xb") as stream:
        stream.write((json.dumps(intent, sort_keys=True) + "\n").encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
    # Persist the intent filename before the first external request.
    _tainex_sync_directory(target)
    reply = transport(url)
    if not isinstance(reply, dict) or not isinstance(reply.get("body"), bytes):
        raise ValueError("TAINEX_ATTEMPT_RESPONSE_HOLD")
    raw = reply["body"]
    cap = 65536 if role == "ROBOTS" else TAINEX_MAX_HTTP_BYTES
    if len(raw) > cap + 1:
        raise ValueError("TAINEX_ATTEMPT_RESPONSE_CAP_HOLD")
    with (target / (stem + ".body")).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _tainex_sync_directory(target)
    receipt = {
        "kind": "TAINEX_HTTP_UNVERIFIED_RECEIPT_V1", "role": role,
        "url": reply.get("url"), "http_status": reply.get("status"),
        "content_type": reply.get("content_type"),
        "observed_at": reply.get("observed_at"),
        "body_bytes": len(raw), "body_sha256": hashlib.sha256(raw).hexdigest(),
        "native_source_accepted": False, "published": False,
    }
    with (target / (stem + ".receipt.json")).open("xb") as stream:
        stream.write((json.dumps(receipt, sort_keys=True) + "\n").encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
    _tainex_sync_directory(target)
    if hashlib.sha256((target / (stem + ".body")).read_bytes()).hexdigest() != (
            receipt["body_sha256"]):
        raise ValueError("TAINEX_ATTEMPT_READBACK_HOLD")
    return reply, _tainex_verified_response(reply, url, role)



def verify_tainex_attempt_after_restart(repo_root, archive_id):
    """Read a durable native-attempt journal after process death; NEVER resume GET.

    This is a local filesystem integrity check, not proof of GitHub Claim,
    native HTTP origin, cross-host retention, accepted FIELD or publication.
    Re-parse an intact HTTP 200 LIST/DETAIL pair for local identity evidence;
    incomplete intents and denied HTTP responses are terminal for this ID.
    """
    if not isinstance(archive_id, str) or re.fullmatch(
            r"[a-z0-9][a-z0-9_-]{0,63}", archive_id, re.ASCII) is None:
        raise ValueError("TAINEX_RESTART_ID_HOLD")
    root = Path(repo_root).resolve(strict=True)
    isolated = root / "_isolated_review"
    base = isolated / "tainex_http_attempts"
    target = base / archive_id
    if (any(p.is_symlink() for p in (isolated, base, target))
            or not target.is_dir() or not target.resolve().is_relative_to(root)):
        raise ValueError("TAINEX_RESTART_PATH_HOLD")

    def reject_non_json_constant(_):
        raise ValueError("TAINEX_RESTART_JSON_SCHEMA_HOLD")

    def unique_json_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("TAINEX_RESTART_JSON_SCHEMA_HOLD")
            result[key] = value
        return result

    def read_receipt(path):
        with path.open("rb") as stream:
            raw = stream.read(8193)
        if not 0 < len(raw) <= 8192:
            raise ValueError("TAINEX_RESTART_JSON_SIZE_HOLD")
        obj = json.loads(raw.decode("utf-8", errors="strict"),
                         object_pairs_hook=unique_json_object,
                         parse_constant=reject_non_json_constant)
        if not isinstance(obj, dict):
            raise ValueError("TAINEX_RESTART_JSON_SCHEMA_HOLD")
        return obj

    expected, completed, incomplete = set(), [], []
    prior_seen, delay, selected = None, 10, None
    list_body = None
    pair_identity = {"decision": "NOT_EVALUATED", "reason": "NO_COMPLETE_HTTP_200_PAIR"}
    terminal = False
    try:
        for role in ("ROBOTS", "LIST", "DETAIL"):
            stem = role.lower()
            intent_path = target / (stem + ".intent.json")
            body_path = target / (stem + ".body")
            receipt_path = target / (stem + ".receipt.json")
            present = [p.exists() for p in (intent_path, body_path, receipt_path)]
            if not any(present):
                continue
            if terminal or not present[0] or (role != "ROBOTS" and
                    (not completed or completed[-1]["role"] !=
                     ("ROBOTS" if role == "LIST" else "LIST"))):
                raise ValueError("TAINEX_RESTART_CHAIN_HOLD")
            for p, exists in zip((intent_path, body_path, receipt_path), present):
                if exists:
                    if p.is_symlink() or not p.is_file():
                        raise ValueError("TAINEX_RESTART_SYMLINK_HOLD")
                    expected.add(p.name)
            intent = read_receipt(intent_path)
            url = (TAINEX_ROBOTS if role == "ROBOTS" else
                   REGISTRY["tainex"]["module"].LIST if role == "LIST"
                   else selected)
            if (not isinstance(url, str)
                    or intent.get("kind") != "TAINEX_HTTP_INTENT_V1"
                    or intent.get("role") != role or intent.get("url") != url
                    or intent.get("native_source_accepted") is not False
                    or intent.get("published") is not False):
                raise ValueError("TAINEX_RESTART_INTENT_HOLD")
            created = utc(intent.get("created_at"))
            if created > datetime.now(timezone.utc) + __import__("datetime").timedelta(seconds=120):
                raise ValueError("TAINEX_RESTART_FUTURE_CLOCK_HOLD")
            if prior_seen is not None and (created - prior_seen).total_seconds() < delay:
                raise ValueError("TAINEX_RESTART_RATE_HOLD")
            if present[2] and not present[1]:
                raise ValueError("TAINEX_RESTART_ORPHAN_RECEIPT_HOLD")
            if not present[1] or not present[2]:
                incomplete.append(role)
                terminal = True
                continue
            cap = 65536 if role == "ROBOTS" else TAINEX_MAX_HTTP_BYTES
            with body_path.open("rb") as stream:
                raw = stream.read(cap + 2)
            receipt = read_receipt(receipt_path)
            # Some HTTP denials legitimately carry an empty body. Its exact
            # zero-byte receipt is terminal evidence, not an incomplete intent.
            # A final response is not informational; booleans and floats are
            # not byte counts even when Python compares them equal to zero.
            status, count = receipt.get("http_status"), receipt.get("body_bytes")
            if (len(raw) > cap + 1
                    or receipt.get("kind") != "TAINEX_HTTP_UNVERIFIED_RECEIPT_V1"
                    or receipt.get("role") != role or receipt.get("url") != url
                    or type(status) is not int or not 200 <= status <= 599
                    or type(count) is not int or count != len(raw)
                    or receipt.get("body_sha256") != hashlib.sha256(raw).hexdigest()
                    or receipt.get("native_source_accepted") is not False
                    or receipt.get("published") is not False):
                raise ValueError("TAINEX_RESTART_RECEIPT_HASH_HOLD")
            seen = utc(receipt.get("observed_at"))
            if seen < created or seen > datetime.now(timezone.utc) + __import__("datetime").timedelta(seconds=120):
                raise ValueError("TAINEX_RESTART_RESPONSE_CLOCK_HOLD")
            completed.append({"role": role, "url": url,
                              "http_status": receipt["http_status"],
                              "body_sha256": receipt["body_sha256"],
                              "observed_at": seen.isoformat()})
            prior_seen = seen
            if receipt["http_status"] != 200:
                terminal = True
                continue
            if not 0 < len(raw) <= cap or b"\x00" in raw:
                raise ValueError("TAINEX_RESTART_BODY_HOLD")
            media = receipt.get("content_type")
            if media not in (("text/plain",) if role == "ROBOTS" else
                             ("text/html", "application/xhtml+xml")):
                raise ValueError("TAINEX_RESTART_MEDIA_HOLD")
            if role == "ROBOTS":
                delay = _tainex_robots_delay(raw)
            elif role == "LIST":
                selected = _tainex_select_list_detail(
                    raw, REGISTRY["tainex"]["module"].LIST)
                delay = max(delay, _tainex_robots_delay(
                    (target / "robots.body").read_bytes(), selected))
                list_body = raw
            elif role == "DETAIL" and list_body is not None:
                packet = {
                    "source": "tainex", "list_url": REGISTRY["tainex"]["module"].LIST,
                    "detail_url": url, "observed_at": seen.isoformat(),
                    "list_html_b64": base64.b64encode(list_body).decode("ascii"),
                    "detail_html_b64": base64.b64encode(raw).decode("ascii"),
                }
                try:
                    identity = inspect_raw_pair(packet, datetime.now(timezone.utc))
                except ValueError as exc:
                    # Transport can succeed while identity remains on HOLD.
                    pair_identity = {"decision": "HOLD_RAW_PAIR_IDENTITY", "reason": str(exc)}
                else:
                    pair_identity = {"decision": identity["decision"], "reason": None,
                                     "source_event_id": identity["source_event_id"]}
        if not expected or {p.name for p in target.iterdir()} != expected:
            raise ValueError("TAINEX_RESTART_MEMBER_SET_HOLD")
    except (OSError, UnicodeError, TypeError, KeyError, RecursionError,
            json.JSONDecodeError) as exc:
        raise ValueError("TAINEX_RESTART_UNREADABLE_HOLD") from exc
    return {
        "decision": "HOLD_RESTART_READONLY_NO_SOURCE_AUTHORITY",
        "completed": completed, "incomplete_roles": incomplete,
        "pair_identity": pair_identity,
        "native_get_replayed": 0, "claim_consumption_verified": False,
        "independent_cross_host_verified": False,
        "native_http_attested": False, "accepted_fields": 0,
        "source_ready": False, "published": False,
        "commit_permitted": False,
    }



# A2 connects the collector entry to a fail-closed, idempotence-by-denial
# ledger. This revision has no independently authenticated live provider.
TAINEX_A2_LIVE_PROVIDER = None
TAINEX_A2_INTERVAL = 6 * 3600
TAINEX_A2_VERIFIER = "eventradar-dot-independent-readback-v1"
TAINEX_A2_ROLES = ("ROBOTS", "LIST", "DETAIL")


class TaiNEXA2Ledger:
    """One device; durable operation journal, never self-authorizes source I/O.

    Times supplied by the OFFLINE rehearsal are simulated. A live provider
    must supply independently bound clock bounds, prior history and a consumed
    grant expectation; this revision does not configure such a provider.
    """
    def __init__(self, root):
        import fcntl
        import os
        import sqlite3
        import stat
        root = Path(root).absolute()
        if (root.resolve(strict=True) != root or not root.is_dir()
                or root.stat().st_uid != os.getuid()
                or stat.S_IMODE(root.stat().st_mode) != 0o700):
            raise ValueError("A2_PRIVATE_ROOT_HOLD")
        self._fd = os.open(root / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        self.db = None
        try:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("A2_SECOND_PROCESS_HOLD") from exc
            for name in ("ledger.db", "ledger.db-wal", "ledger.db-shm", ".lock"):
                try:
                    s = (root / name).lstat()
                except FileNotFoundError:
                    continue
                if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_nlink != 1 or s.st_mode & 0o077:
                    raise ValueError("A2_LEDGER_PATH_HOLD")
            fd = os.open(root / "ledger.db", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            self.db = sqlite3.connect(root / "ledger.db", isolation_level=None, timeout=0)
            if self.db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise ValueError("A2_WAL_HOLD")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS device (
                    one INTEGER PRIMARY KEY CHECK(one=1), id TEXT NOT NULL, root_fingerprint TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS intents (
                    grant TEXT NOT NULL, seq INTEGER NOT NULL, executor TEXT NOT NULL, role TEXT NOT NULL,
                    owner_session TEXT NOT NULL,
                    possible_at INTEGER NOT NULL, completed_at INTEGER, receipt TEXT, proceed INTEGER,
                    PRIMARY KEY(grant, seq));
            """)
            import secrets
            st = root.stat()
            fingerprint = hashlib.sha256(f"{st.st_dev}:{st.st_ino}:{st.st_uid}".encode()).hexdigest()
            self.db.execute("INSERT OR IGNORE INTO device VALUES(1,?,?)",
                            (secrets.token_hex(32), fingerprint))
            device, pinned_root = self.db.execute("SELECT id,root_fingerprint FROM device WHERE one=1").fetchone()
            if pinned_root != fingerprint or self.db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("A2_DEVICE_OR_LEDGER_INTEGRITY_HOLD")
            self.device = device
            self._session = secrets.token_hex(32)
            _tainex_sync_directory(root)
        except BaseException:
            self.close()
            raise

    def close(self):
        import os
        try:
            if self.db is not None:
                self.db.close()
        finally:
            os.close(self._fd)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def rows(self):
        keys = ("grant", "seq", "executor", "role", "possible_at", "completed_at", "receipt", "proceed")
        return [dict(zip(keys, x)) for x in self.db.execute("SELECT grant,seq,executor,role,possible_at,completed_at,receipt,proceed FROM intents ORDER BY rowid")]

    def intent(self, *, grant, seq, now_lower, possible_at, expires_at, imported_last):
        # Current grant is "consumed" by existence of its FIRST intent, in
        # the same commit. No reservation/preflight-only path sets LAST_ATTEMPT.
        if (not isinstance(grant, str) or not re.fullmatch("[a-f0-9]{64}", grant)
                or any(type(v) is not int for v in (seq, now_lower, possible_at, expires_at))
                or not 0 <= seq < 3 or not 0 <= now_lower <= possible_at < expires_at
                or possible_at - now_lower > 60):
            raise ValueError("A2_GRANT_OR_CLOCK_HOLD")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            rows = self.rows()
            old = [r for r in rows if r["grant"] == grant]
            if any(r["completed_at"] is None for r in rows):
                raise ValueError("A2_PENDING_CONSUMED_NO_REPLAY_HOLD")
            if len(old) != seq or (seq == 0 and old):
                raise ValueError("A2_CONSUMED_GRANT_NO_REPLAY_HOLD")
            if seq:
                previous_session = self.db.execute("SELECT owner_session FROM intents WHERE grant=? AND seq=?",
                                                   (grant, seq-1)).fetchone()[0]
                if (rows[-1]["grant"] != grant or old[-1]["proceed"] != 1
                        or previous_session != self._session):
                    raise ValueError("A2_NO_CONTINUATION_HOLD")
                if now_lower < max(old[-1]["possible_at"], old[-1]["completed_at"]):
                    raise ValueError("A2_CLOCK_ROLLBACK_HOLD")
            else:
                if type(imported_last) is not int or imported_last < 0:
                    raise ValueError("A2_UNKNOWN_PRIOR_HISTORY_NO_BOOTSTRAP_HOLD")
                last = max([imported_last] + [max(r["possible_at"], r["completed_at"]) for r in rows])
                if now_lower < last + TAINEX_A2_INTERVAL:
                    raise ValueError("A2_SIX_HOUR_LAST_ATTEMPT_HOLD")
            self.db.execute("INSERT INTO intents VALUES(?,?,?,?,?,?,NULL,NULL,NULL)",
                            (grant, seq, self.device, TAINEX_A2_ROLES[seq], self._session, possible_at))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def complete(self, grant, seq, receipt, completion_upper, proceed):
        if (type(completion_upper) is not int or type(proceed) is not bool
                or not isinstance(receipt, str) or not re.fullmatch("[a-f0-9]{64}", receipt)):
            raise ValueError("A2_RECEIPT_SCHEMA_HOLD")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            rows = self.rows()
            if not rows:
                raise ValueError("A2_RECEIPT_WITHOUT_INTENT_HOLD")
            r = rows[-1]
            stored_session = self.db.execute("SELECT owner_session FROM intents ORDER BY rowid DESC LIMIT 1").fetchone()[0]
            if (stored_session != self._session or r["grant"] != grant or r["seq"] != seq or r["executor"] != self.device
                    or r["completed_at"] is not None or completion_upper < r["possible_at"]):
                raise ValueError("A2_FENCE_OR_RECEIPT_TIME_HOLD")
            self.db.execute("UPDATE intents SET completed_at=?,receipt=?,proceed=? WHERE grant=? AND seq=?",
                            (completion_upper, receipt, int(proceed), grant, seq))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def export_rehearsal(self):
        return {"kind": "TAINEX_A2_NON_SOURCE_REHEARSAL_V1",
                "verifier": TAINEX_A2_VERIFIER, "executor_binding": self.device,
                "clock": "SIMULATED_NO_SIX_HOUR_ELAPSED_ATTESTATION",
                "rows": self.rows(), "source_gets": 0, "source_claims": 0,
                "native_get_allowed": False, "publication": False}


def _tainex_a2_capture_rehearsal(root, phase):
    """No network, no fixture promoted to source. Exercised via collector entry."""
    import os
    root = Path(root).absolute()
    marker = hashlib.sha256(b"eventradar-tainex-a2-device-rehearsal-only-v1").hexdigest()
    now = 2_000_000_000
    if phase == "recover" and not (root / "ledger.db").is_file():
        raise ValueError("A2_RESTART_LEDGER_MISSING_HOLD")
    with TaiNEXA2Ledger(root) as journal:
        if phase == "crash":
            journal.intent(grant=marker, seq=0, now_lower=now, possible_at=now+2,
                           expires_at=now+60, imported_last=now-TAINEX_A2_INTERVAL)
            os._exit(73)  # This process alone; exactly after COMMIT and before any I/O.
        if phase != "recover":
            raise ValueError("A2_REHEARSAL_PHASE_HOLD")
        before = journal.rows()
        if len(before) != 1 or before[0]["grant"] != marker or before[0]["completed_at"] is not None:
            raise ValueError("A2_RESTART_INTENT_MISSING_OR_WRONG_HOLD")
        try:
            journal.intent(grant=marker, seq=0, now_lower=now+3, possible_at=now+5,
                           expires_at=now+60, imported_last=now-TAINEX_A2_INTERVAL)
        except ValueError as exc:
            if str(exc) != "A2_PENDING_CONSUMED_NO_REPLAY_HOLD":
                raise
        else:
            raise ValueError("A2_RECOVERY_UNEXPECTEDLY_RESERVED")
        evidence = journal.export_rehearsal()
        evidence["decision"] = "NON_SOURCE_PENDING_CONSUMED_RECOVERY_ONLY"
        return evidence


def verify_tainex_a2_rehearsal(receipt, expected_digest):
    """Independent second-host read-only; caller files never grant execution."""
    if not isinstance(receipt, bytes) or len(receipt) > 65536 or (
            hashlib.sha256(receipt).hexdigest() != expected_digest):
        raise ValueError("A2_HANDOFF_DIGEST_HOLD")
    packet = json.loads(receipt)
    rows = packet.get("rows", [])
    if len(rows) != 1:
        raise ValueError("A2_HANDOFF_ROW_COUNT_HOLD")
    row = rows[0]
    marker = hashlib.sha256(b"eventradar-tainex-a2-device-rehearsal-only-v1").hexdigest()
    if (packet.get("kind") != "TAINEX_A2_NON_SOURCE_REHEARSAL_V1"
            or packet.get("clock") != "SIMULATED_NO_SIX_HOUR_ELAPSED_ATTESTATION"
            or packet.get("verifier") != TAINEX_A2_VERIFIER
            or packet.get("decision") != "NON_SOURCE_PENDING_CONSUMED_RECOVERY_ONLY"
            or not re.fullmatch("[a-f0-9]{64}", str(packet.get("executor_binding")))
            or row != {"grant": marker, "seq": 0, "executor": packet["executor_binding"],
                       "role": "ROBOTS", "possible_at": 2_000_000_002,
                       "completed_at": None, "receipt": None, "proceed": None}
            or packet.get("source_gets") != 0 or packet.get("source_claims") != 0
            or packet.get("native_get_allowed") is not False or packet.get("publication") is not False):
        raise ValueError("A2_HANDOFF_SCOPE_HOLD")
    return {"decision": "NON_SOURCE_HANDOFF_READBACK_ONLY", "native_get_allowed": False,
            "grant_consumed_in_rehearsal": True, "source_gets": 0, "source_claims": 0}


def _tainex_a2_verified_native(claim, repo_root, archive_id):
    # A1 proves the Git ref create primitive, not a live provider. A future
    # separately approved provider must return a context-managed durable gate
    # with independently checked executor/policy/grant/clock/history not
    # supplied by the request caller. Do not expose an input/env override.
    if TAINEX_A2_LIVE_PROVIDER is None:
        raise ValueError("TAINEX_A2_NATIVE_PROVIDER_NOT_CONFIGURED_HOLD")
    _tainex_require_attested_egress()
    return TAINEX_A2_LIVE_PROVIDER(claim, repo_root, archive_id)


def tainex_native_capture_once(*, claim, repo_root, archive_id,
                               transport=None, pause=None, a2_rehearsal=None):
    """Future controlled-host-only collector: robots 1, LIST 1, same-ID DETAIL 1.

    NEVER enabled by PR/CI or user input. A separate Owner decision, real
    protected Claim verification and source-specific request-budget authority
    must first change the hard-coded release boundary. Returned source bytes
    are isolated REVIEW, never independently accepted fields or publication.
    """
    if a2_rehearsal is not None:
        if claim is not None or transport is not None or pause is not None:
            raise ValueError("A2_REHEARSAL_LIVE_INPUT_HOLD")
        return _tainex_a2_capture_rehearsal(repo_root, a2_rehearsal)
    if not TAINEX_OWNER_LIVE_GET_RELEASED:
        raise ValueError("TAINEX_OWNER_NATIVE_GET_NOT_RELEASED_HOLD")
    # Live acquisition must use the bounded official HTTP transport and real
    # sleep. Caller-supplied I/O can forge native receipts or bypass robots
    # crawl-delay even after a future separate Owner release.
    if transport is not None or pause is not None:
        raise ValueError("TAINEX_LIVE_IO_INJECTION_HOLD")
    if (not isinstance(claim, dict) or claim.get("source") != "tainex"
            or claim.get("native_get_allowed") is not True
            or claim.get("independent_cross_host_verified") is not True
            or claim.get("source_policy_verified") is not True
            or claim.get("source_request_budget") != 3
            or claim.get("cleanup_allowed") is not False):
        raise ValueError("TAINEX_CLAIM_OR_BUDGET_NOT_VERIFIED_HOLD")
    if not CLAIM_REAL_ENFORCEMENT_RELEASED:
        raise ValueError("TAINEX_A2_CLAIM_ENFORCEMENT_NOT_RELEASED_HOLD")
    with _tainex_a2_verified_native(claim, repo_root, archive_id) as gate:
        return _tainex_native_capture_with_a2(repo_root, archive_id, gate)


def _tainex_native_capture_with_a2(repo_root, archive_id, gate):
    # A trusted future gate must fsync its possible-outbound/consumption record
    # before the existing HTTP journal opens transport; failed/unknown I/O
    # never calls finish_step and therefore must not be resumed.
    import time
    transport = _tainex_bounded_http_get
    pause = time.sleep
    # Exclusive attempt reservation and fsynced intent precede all GETs.
    # A failed LIST/DETAIL leaves durable raw receipts and consumes the Claim.
    attempt = _tainex_attempt_directory(repo_root, archive_id)
    receipts = []

    def admitted_fetch(role, url):
        ticket = gate.begin_step(role, url)
        reply, verified = _tainex_journal_get(attempt, role, url, transport)
        gate.finish_step(ticket, verified)
        return reply, verified

    robots, verified = admitted_fetch("ROBOTS", TAINEX_ROBOTS)
    receipts.append(verified)
    delay = _tainex_robots_delay(robots["body"])
    listing_url = REGISTRY["tainex"]["module"].LIST
    pause(delay)
    listing, verified = admitted_fetch("LIST", listing_url)
    receipts.append(verified)
    # Select a real visible ID from this LIST, not the frozen 2026-11-02 /691.
    # Validate the selected URL against the already fetched robots before GET.
    detail_url = _tainex_select_list_detail(listing["body"], listing_url)
    detail_delay = _tainex_robots_delay(robots["body"], detail_url)
    pause(max(delay, detail_delay))
    detail, verified = admitted_fetch("DETAIL", detail_url)
    receipts.append(verified)
    packet = {
        "source": "tainex", "list_url": listing_url, "detail_url": detail_url,
        "observed_at": receipts[-1]["observed_at"],
        "list_html_b64": base64.b64encode(listing["body"]).decode("ascii"),
        "detail_html_b64": base64.b64encode(detail["body"]).decode("ascii"),
    }
    reviewed = inspect_raw_pair(packet, datetime.now(timezone.utc))
    archived = archive_raw_pair(
        packet, repo_root=repo_root, archive_id=archive_id,
        as_of=datetime.now(timezone.utc))
    if (archived["raw_bodies"] != reviewed["raw_bodies"]
            or not archived["raw_html_retention_verified"]):
        raise ValueError("TAINEX_NATIVE_ARCHIVE_READBACK_HOLD")
    return {
        "decision": "REVIEW_NATIVE_HTTP_UNPROMOTED",
        "source": "tainex", "source_event_id": reviewed["source_event_id"],
        "record_id": reviewed["record_id"], "http_receipts": receipts,
        "archive": archived, "attempt_journal": str(attempt),
        "native_get_count": 3,
        "accepted_fields": 0, "source_ready": False,
        "lkg_promoted": False, "published": False,
        "commit_permitted": False,
    }


# Government Open Data pilot offline policy/ledger core; no live provider.
# Government Open Data pilot: this code evaluates offline evidence only. It is
# intentionally not wired to any transport, Claim provider, or old one-shot.
_OPEN_DATA_ROBOTS_AGENT = "EventRadarSourceReview"
_OPEN_DATA_ROBOTS_CAP = 500 * 1024
_OPEN_DATA_ROBOTS_REDIRECT = frozenset(("location", "refresh"))
_OPEN_DATA_ROBOTS_BLOCK = frozenset(("www-authenticate", "proxy-authenticate",
                                    "cf-mitigated", "x-captcha", "x-waf-block"))
_OPEN_DATA_ROBOTS_UNRESERVED = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def _open_data_robots_path(text):
    if not text.startswith("/") or len(text) > 2048 or any(
            ord(c) <= 32 or ord(c) == 127 or c == "\\" for c in text):
        raise ValueError("GOV_OD_ROBOTS_PATH_FORMAT_HOLD")
    output = []
    pos = 0
    while pos < len(text):
        char = text[pos]
        if char == "%":
            pair = text[pos + 1:pos + 3]
            if len(pair) != 2 or re.fullmatch(r"[0-9a-fA-F]{2}", pair) is None:
                raise ValueError("GOV_OD_ROBOTS_PERCENT_ENCODING_HOLD")
            char = chr(int(pair, 16))
            output.append(char if char in _OPEN_DATA_ROBOTS_UNRESERVED else "%" + pair.upper())
            pos += 3
            continue
        output.append(char if ord(char) < 128 else "".join(
            f"%{octet:02X}" for octet in char.encode("utf-8")))
        pos += 1
    return "".join(output)


def _open_data_robots_match(pattern, target):
    anchored = pattern.endswith("$")
    parts = (pattern[:-1] if anchored else pattern).split("*")
    if len(parts) == 1:
        return target == parts[0] if anchored else target.startswith(parts[0])
    if not target.startswith(parts[0]):
        return False
    pos = len(parts[0])
    end = len(target)
    if anchored and parts[-1]:
        if not target.endswith(parts[-1]):
            return False
        end -= len(parts[-1])
        parts = parts[:-1]
    for part in parts[1:]:
        if part:
            start = target.find(part, pos, end)
            if start < 0:
                return False
            pos = start + len(part)
    return pos <= end


def _open_data_robots_rules(raw, target_path):
    if not 0 < len(raw) <= _OPEN_DATA_ROBOTS_CAP:
        raise ValueError("GOV_OD_ROBOTS_BODY_SIZE_HOLD")
    try:
        content = raw.decode("utf-8-sig", errors="strict")
    except UnicodeError as exc:
        raise ValueError("GOV_OD_ROBOTS_ENCODING_HOLD") from exc
    if any(ord(c) < 32 and c not in "\r\n\t" or ord(c) == 127 for c in content):
        raise ValueError("GOV_OD_ROBOTS_CONTROL_CHARACTER_HOLD")
    agents = set()
    directives = []
    groups = []
    saw_rep_rule = False
    for source_line in re.split(r"\r\n|\r|\n", content):
        line = source_line.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep or not re.fullmatch(r"[a-z][a-z0-9_-]*", key, re.ASCII):
            raise ValueError("GOV_OD_ROBOTS_AMBIGUOUS_DIRECTIVE_HOLD")
        if key == "user-agent":
            if not re.fullmatch(r"\*|[a-zA-Z_-]+", value, re.ASCII):
                raise ValueError("GOV_OD_ROBOTS_AGENT_FORMAT_HOLD")
            # Extension records must not change standard group boundaries.
            if saw_rep_rule:
                groups.append((agents, directives))
                agents, directives = set(), []
                saw_rep_rule = False
            agents.add(value.lower())
        elif key in ("allow", "disallow", "crawl-delay", "request-rate") and agents:
            directives.append((key, value))
            saw_rep_rule |= key in ("allow", "disallow")
    if agents:
        groups.append((agents, directives))
    if not groups:
        raise ValueError("GOV_OD_ROBOTS_GROUP_MISSING_HOLD")
    token = _OPEN_DATA_ROBOTS_AGENT.lower()
    specific = [directives for agents, directives in groups if token in agents]
    selected = specific or [directives for agents, directives in groups if "*" in agents]
    matches = []
    delay = 10
    for group in selected:
        for key, value in group:
            if key in ("allow", "disallow") and value:
                pattern = _open_data_robots_path(value)
                if "$" in pattern[:-1]:
                    raise ValueError("GOV_OD_ROBOTS_ANCHOR_FORMAT_HOLD")
                if _open_data_robots_match(pattern, target_path):
                    matches.append((len(pattern.rstrip("$").replace("*", "")), key))
            elif key == "crawl-delay":
                if not re.fullmatch(r"[0-9]{1,5}", value, re.ASCII):
                    raise ValueError("GOV_OD_ROBOTS_DELAY_FORMAT_HOLD")
                delay = max(delay, int(value))
            elif key == "request-rate":
                if not re.fullmatch(r"[1-9][0-9]{0,5}/[1-9][0-9]{0,5}", value, re.ASCII):
                    raise ValueError("GOV_OD_ROBOTS_RATE_FORMAT_HOLD")
                count, seconds = map(int, value.split("/"))
                # Space strictly beyond the average interval so a closed
                # rolling window cannot include another request at both ends.
                delay = max(delay, seconds // count + 1)
    if matches:
        longest = max(rank for rank, _ in matches)
        if any(rank == longest and key == "disallow" for rank, key in matches):
            # When equally specific rules conflict, the pilot chooses the more
            # conservative STOP instead of the RFC's recommended allow tie.
            return False, delay
    return True, delay


def review_government_open_data_robots(
        *, endpoint_url, approved_url, endpoint_kind, reply,
        official_route_verified=False, access_and_reuse_verified=False,
        prior_denial_clear=False, clean_missing_verified=False,
        known_policy_deny=False):
    """Return a robots policy opinion, never a permit to send a live request.

    Boolean attestations describe *offline* cases for now. No untrusted caller
    can use them to authorize egress. The future native provider must derive
    all evidence independently and charge its immutable pre-egress ledger.
    """
    def decision(state, reason, *, spacing_seconds=None, retry_after=None):
        return {"state": state, "reason": reason, "spacing_seconds": spacing_seconds,
                "retry_after": retry_after, "live_get_allowed": False}

    if known_policy_deny is True:
        return decision("STOP", "GOV_OD_ENDPOINT_KNOWN_DENY")
    if (official_route_verified is not True or access_and_reuse_verified is not True
            or prior_denial_clear is not True or endpoint_url != approved_url):
        return decision("HOLD", "GOV_OD_ENDPOINT_OR_TERMS_UNVERIFIED")
    try:
        if (not isinstance(endpoint_url, str)
                or any(ord(c) < 33 or ord(c) == 127 or c == "\\" for c in endpoint_url)):
            raise ValueError
        endpoint = urlsplit(endpoint_url)
        if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.port is not None
                or endpoint.netloc != endpoint.hostname or endpoint.fragment
                or "#" in endpoint_url or not re.fullmatch(
                    r"[a-z0-9]+(?:[.-][a-z0-9]+)*", endpoint.hostname, re.ASCII)):
            raise ValueError
        target_path = _open_data_robots_path(endpoint.path
                                              + ("?" + endpoint.query if endpoint.query else ""))
    except (ValueError, UnicodeError):
        return decision("HOLD", "GOV_OD_ENDPOINT_URL_INVALID")
    expected_robots = "https://" + endpoint.netloc + "/robots.txt"
    if not isinstance(reply, dict) or reply.get("transport_error") is not None:
        return decision("HOLD", "GOV_OD_ROBOTS_UNREACHABLE")
    if (reply.get("url") != expected_robots or reply.get("route_verified") is not True
            or reply.get("redirected") is not False):
        return decision("HOLD", "GOV_OD_ROBOTS_AUTHORITY_OR_ROUTE_UNVERIFIED")
    status = reply.get("status")
    headers = reply.get("headers")
    if type(status) is not int or not isinstance(headers, dict):
        return decision("HOLD", "GOV_OD_ROBOTS_RESPONSE_INVALID")
    normalized = {}
    for key, value in headers.items():
        if (not isinstance(key, str) or key.lower() in normalized
                or not re.fullmatch(r"[A-Za-z0-9-]+", key, re.ASCII)
                or not isinstance(value, str) or len(value) > 2048
                or any(c in value for c in "\r\n\0")):
            return decision("HOLD", "GOV_OD_ROBOTS_RESPONSE_INVALID")
        normalized[key.lower()] = value.strip()
    if status == 429:
        # Evidence only. The future runtime must validate the value and keep
        # the attempt consumed. This never authorizes a retry.
        return decision("STOP", "GOV_OD_ROBOTS_RATE_LIMITED",
                        retry_after=normalized.get("retry-after"))
    if status in (401, 403, 407, 451, 511) or _OPEN_DATA_ROBOTS_BLOCK & normalized.keys():
        return decision("STOP", "GOV_OD_ROBOTS_REJECTED")
    if 500 <= status <= 599:
        return decision("HOLD", "GOV_OD_ROBOTS_UNREACHABLE")
    if 300 <= status <= 399 or _OPEN_DATA_ROBOTS_REDIRECT & normalized.keys():
        return decision("HOLD", "GOV_OD_ROBOTS_REDIRECT")
    raw = reply.get("body")
    media = normalized.get("content-type", "").split(";", 1)[0].strip().lower()
    if not isinstance(raw, bytes) or len(raw) > _OPEN_DATA_ROBOTS_CAP:
        return decision("HOLD", "GOV_OD_ROBOTS_BODY_INVALID")
    if raw and (media in ("text/html", "application/xhtml+xml")
                or raw.lstrip().startswith(b"<")
                or raw.strip().lower() in (b"access denied", b"forbidden", b"captcha")):
        markers = (b"access denied", b"request blocked", b"request rejected", b"captcha", b"sign in",
                   b"login required", b"verify you are human", b"attention required")
        if any(marker in raw.lower() for marker in markers) or raw.strip().lower() == b"forbidden":
            return decision("STOP", "GOV_OD_ROBOTS_MASKED_REJECTION")
    if status == 404:
        if (endpoint_kind not in ("OFFICIAL_OPEN_API", "OFFICIAL_OPEN_DOWNLOAD")
                or clean_missing_verified is not True
                or normalized.get("via") is not None
                or normalized.get("age", "0") != "0"
                or normalized.get("retry-after") is not None
                or normalized.get("content-encoding", "identity").lower() != "identity"
                or not ((media == "" and not raw)
                        or (media == "text/plain" and raw.strip().lower() in
                            (b"", b"404", b"404 not found", b"not found")))):
            return decision("HOLD", "GOV_OD_ROBOTS_404_UNVERIFIED")
        return decision("ROBOTS_ONLY_PASS", "GOV_OD_MACHINE_ROBOTS_CLEAN_404",
                        spacing_seconds=10)
    if status != 200 or media != "text/plain":
        return decision("HOLD", "GOV_OD_ROBOTS_RESPONSE_UNEXPECTED")
    if normalized.get("content-encoding", "identity").lower() != "identity":
        return decision("HOLD", "GOV_OD_ROBOTS_ENCODING_UNVERIFIED")
    try:
        allowed, delay = _open_data_robots_rules(raw, target_path)
    except ValueError as exc:
        return decision("HOLD", str(exc))
    if not allowed:
        return decision("STOP", "GOV_OD_ROBOTS_RULE_DISALLOW")
    return decision("ROBOTS_ONLY_PASS", "GOV_OD_ROBOTS_RULES_CHECKED", spacing_seconds=delay)


def government_open_data_admission(**evidence):
    """Pre-activation classifier; no live transport or grant-consuming path."""
    result = review_government_open_data_robots(**evidence)
    return {"decision": "HOLD_GOV_OD_PILOT_NOT_ACTIVATED",
            "robots": result, "pilot_active": False, "native_get": 0,
            "source_claims": 0, "published_delta": 0, "live_get_allowed": False}


DAY = 86_400
TRIAL = 90 * DAY
MAX_GLOBAL_24H = 8
MAX_GLOBAL_7D = 24
MAX_HOST_24H = 4
MIN_INTERVAL = 10
MAX_TRUSTED_CLOCK_SPAN = 5
# Defense in depth: the live manifest provider must resolve further aliases.
BLOCKED_DATASETS = frozenset({"7778", "123038", "tainex"})
BLOCKED_HOSTS = frozenset({"media.taiwan.net.tw", "data.ntpc.gov.tw", "www.ntpc.gov.tw",
                           "tainex.com.tw", "www.tainex.com.tw"})
_gov_od_DIGEST = re.compile(r"[a-f0-9]{64}", re.ASCII)
_gov_od_DATASET = re.compile(r"[a-z0-9][a-z0-9._:-]{0,95}", re.ASCII)
_gov_od_EVENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._~-]{0,127}", re.ASCII)
_gov_od_ORIGIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+gov\.tw", re.ASCII)


def _gov_od_require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _gov_od_digest(value):
    return isinstance(value, str) and _gov_od_DIGEST.fullmatch(value) is not None


def _gov_od_hash(data):
    return hashlib.sha256(json.dumps(data, separators=(",", ":"), sort_keys=True)
                          .encode("ascii")).hexdigest()


def _gov_od_host(url):
    _gov_od_require(isinstance(url, str) and 0 < len(url) <= 2048
             and re.fullmatch(r"[!-~]+", url, re.ASCII) and "#" not in url
             and "\\" not in url, "OD_URL_HOLD")
    p = urlsplit(url)
    _gov_od_require(p.scheme == "https" and _gov_od_ORIGIN.fullmatch(p.netloc) and p.path.startswith("/")
             and p.netloc not in BLOCKED_HOSTS, "OD_ORIGIN_HOLD")
    return p.netloc


@dataclass(frozen=True)
class PilotActivation:
    effective_at: int
    expires_at: int
    policy_sha256: str
    validation_sha256: str
    verifier_readback_sha256: str

    def receipt_hash(self):
        hashes = (self.policy_sha256, self.validation_sha256, self.verifier_readback_sha256)
        _gov_od_require(all(_gov_od_digest(v) for v in hashes) and len(set(hashes)) == 3
                 and type(self.effective_at) is int and type(self.expires_at) is int
                 and 0 < self.effective_at < self.expires_at == self.effective_at + TRIAL,
                 "OD_ACTIVATION_HOLD")
        return _gov_od_hash([self.effective_at, self.expires_at, *hashes])


@dataclass(frozen=True)
class TrustedClockBounds:
    """Produced by the future trusted clock provider; test values are simulated."""

    lower: int
    upper: int

    def check(self, activation):
        _gov_od_require(type(self.lower) is int and type(self.upper) is int
                 and activation.effective_at <= self.lower <= self.upper < activation.expires_at
                 and self.upper - self.lower <= MAX_TRUSTED_CLOCK_SPAN, "OD_CLOCK_HOLD")


@dataclass(frozen=True)
class FirstCapturePlan:
    """Canonical catalogue ID; exact payload URLs, or a single DETAIL ID suffix.

    Only the manifest/provider, not this ledger, can attest real-world source
    ownership, the licensed schema and alias closure. The detail ID is chosen
    later by the collector from a verified LIST; the ledger binds its URL.
    """

    dataset: str
    manifest_sha256: str
    list_url: str
    detail_prefix: str | None = None
    minimum_interval: int = MIN_INTERVAL
    alias_keys: tuple[str, ...] = ()

    def stages(self):
        _gov_od_require(isinstance(self.dataset, str) and _gov_od_DATASET.fullmatch(self.dataset)
                 and not any(part in BLOCKED_DATASETS for part in re.split(r"[._:-]", self.dataset))
                 and type(self.alias_keys) is tuple and len(self.alias_keys) <= 34
                 and all(type(k) is str and _gov_od_DATASET.fullmatch(k) for k in self.alias_keys)
                 and _gov_od_digest(self.manifest_sha256) and type(self.minimum_interval) is int
                 and self.minimum_interval >= MIN_INTERVAL, "OD_MANIFEST_HOLD")
        data_host = _gov_od_host(self.list_url)
        data_robots = "https://" + data_host + "/robots.txt"
        _gov_od_require(self.list_url != data_robots, "OD_DUPLICATE_URL_HOLD")
        # Persist the licensed LIST before approaching an independently optional
        # DETAIL authority. Refusal there must not erase a valid LIST receipt.
        stages = [("ROBOTS", data_robots), ("LIST", self.list_url)]
        if self.detail_prefix is not None:
            _gov_od_require(isinstance(self.detail_prefix, str) and self.detail_prefix.endswith(("/", "=")),
                     "OD_DETAIL_PREFIX_HOLD")
            detail_host = _gov_od_host(self.detail_prefix + "id")
            if detail_host != data_host:
                stages.append(("ROBOTS", "https://" + detail_host + "/robots.txt"))
            stages.append(("DETAIL", self.detail_prefix))
        return stages

    def identity_hash(self):
        parts = [self.dataset, self.manifest_sha256, self.minimum_interval, self.stages()]
        if self.alias_keys:
            parts.append(self.alias_keys)
        return _gov_od_hash(parts)


_OD_REGISTRY_KIND = "EVENTRADAR_GOV_OD_LIST_REGISTRY_V1"
_OD_PAGING = {"page","pageindex","limit","pagesize","page_size","size","offset","top","skip"}
_OD_SIZES = {"limit","pagesize","page_size","size","top"}
_OD_TERMS = "https://data.gov.tw/license"


def validate_government_open_data_registry(raw, expected_sha256):
    """Offline LIST-only projection of an independently pinned registry.

    Exact catalogue identity is stable over host, publisher slug and version
    edits. Aliases are additional deny/dedup keys, never a new grant. Digests
    identify offline policy evidence; authenticity, alias completeness and
    source ownership still need an independent authority. No live provider.
    """
    _gov_od_require(isinstance(raw,bytes) and 0 < len(raw) <= 262144
                    and _gov_od_digest(expected_sha256)
                    and hashlib.sha256(raw).hexdigest()==expected_sha256,
                    "OD_REGISTRY_PIN_HOLD")
    doc = _ce_json(raw)
    _gov_od_require(isinstance(doc,dict) and set(doc)=={"kind","entries"}
                    and doc["kind"]==_OD_REGISTRY_KIND and isinstance(doc["entries"],list)
                    and 0 < len(doc["entries"]) <= 128, "OD_REGISTRY_SCHEMA_HOLD")
    plans, aliases, endpoints = {}, {}, set()
    schema = {"catalogue_id","catalogue_url","publisher_key","attribution","license_url",
              "catalogue_evidence_sha256","retention_terms_sha256","schema_evidence_sha256",
              "list_url","format","list_kind","max_rows","max_bytes","minimum_interval","aliases"}
    for entry in doc["entries"]:
        _gov_od_require(isinstance(entry,dict) and set(entry)==schema,"OD_REGISTRY_ENTRY_HOLD")
        number=entry["catalogue_id"]
        _gov_od_require(isinstance(number,str) and re.fullmatch(r"[1-9][0-9]{0,11}",number,re.ASCII)
                        and entry["catalogue_url"]==f"https://data.gov.tw/dataset/{number}",
                        "OD_REGISTRY_CATALOGUE_HOLD")
        stable=f"data.gov.tw:{number}"
        publisher=entry["publisher_key"]
        _gov_od_require(isinstance(publisher,str) and re.fullmatch(r"[a-z][a-z0-9-]{1,63}",publisher)
                        and _ce_safe_text(entry["attribution"],128)==entry["attribution"]
                        and isinstance(entry["attribution"],str) and entry["license_url"]==_OD_TERMS
                        and all(_gov_od_digest(entry[k]) for k in ("catalogue_evidence_sha256",
                              "retention_terms_sha256","schema_evidence_sha256")),
                        "OD_REGISTRY_LICENSE_OR_ATTRIBUTION_HOLD")
        alias=entry["aliases"]
        _gov_od_require(isinstance(alias,list) and len(alias)<=32
                        and all(isinstance(v,str) and _gov_od_DATASET.fullmatch(v) for v in alias),
                        "OD_REGISTRY_ALIAS_HOLD")
        names=[stable,number,f"{publisher}:{number}",*alias]
        _gov_od_require(len(names)==len(set(names)) and all(n not in aliases for n in names)
                        and not any(k.lstrip("0") in BLOCKED_DATASETS for n in names+[publisher]
                                    for k in re.split(r"[._:-]",n))
                        and not any("tainex" in re.sub(r"[._:-]", "", n)
                                    for n in names+[publisher]), "OD_REGISTRY_ALIAS_HOLD")
        endpoint=entry["list_url"]
        _gov_od_host(endpoint)
        parts=urlsplit(endpoint)
        _gov_od_require(re.fullmatch(r"/[A-Za-z0-9._~/-]{1,511}",parts.path,re.ASCII)
                        and all(s not in {"",".",".."} for s in parts.path[1:].split("/"))
                        and parts.path!="/robots.txt"
                        and "#" not in endpoint and not endpoint.endswith("?"),
                        "OD_REGISTRY_START_URL_HOLD")
        _gov_od_require(type(entry["max_bytes"]) is int and 0 < entry["max_bytes"] <= 4*1024**2
                        and isinstance(entry["format"],str) and entry["format"] in {"CSV","XML","JSON"},
                        "OD_REGISTRY_PAYLOAD_BOUNDS_HOLD")
        if entry["list_kind"]=="API_FIRST_PAGE":
            q={}
            for segment in parts.query.split("&"):
                match=re.fullmatch(r"([A-Za-z_]{1,24})=([0-9]{1,3})",segment,re.ASCII)
                _gov_od_require(match is not None,"OD_REGISTRY_QUERY_HOLD")
                key,value=match.group(1).lower(),int(match.group(2))
                _gov_od_require(key in _OD_PAGING and key not in q,"OD_REGISTRY_QUERY_HOLD")
                q[key]=value
            sizes=_OD_SIZES & q.keys()
            _gov_od_require(len(sizes)==1 and type(entry["max_rows"]) is int
                            and 0 < q[next(iter(sizes))] <= entry["max_rows"] <= 100
                            and all(v==0 if k in {"offset","skip"} else v in {0,1}
                                    for k,v in q.items() if k not in sizes)
                            and len(q)-len(sizes)<=1, "OD_REGISTRY_FIRST_PAGE_HOLD")
        else:
            _gov_od_require(entry["list_kind"]=="SINGLE_DOWNLOAD" and "?" not in endpoint
                            and entry["max_rows"] is None,"OD_REGISTRY_DOWNLOAD_HOLD")
        # One exact download or API family cannot be divided into multiple
        # first acquisitions by changing pagination parameters or their order.
        identity=(parts.netloc,parts.path)
        _gov_od_require(identity not in endpoints,"OD_REGISTRY_SHARED_PAYLOAD_HOLD")
        endpoints.add(identity)
        plan=FirstCapturePlan(stable,_gov_od_hash(entry),endpoint,
                              minimum_interval=entry["minimum_interval"], alias_keys=tuple(names[1:]))
        plan.stages()
        plans[stable]=plan
        aliases.update({n:stable for n in names})
    return plans, aliases


# A review representation for the single Owner-scoped source. It is deliberately
# not a registry version consumed by FirstCapturePlan, the CLI or any ledger.
# A matching byte pin is evidence binding only, never evidence of provenance.
_MOC6478_OFFLINE_POLICY_KIND = "EVENTRADAR_MOC6478_OFFLINE_COMPATIBILITY_V1"
_MOC6478_OFFLINE_REVIEW_KIND = "EVENTRADAR_MOC6478_OFFLINE_REVIEW_V1"
_MOC6478_OFFLINE_SOURCE = "data.gov.tw:6478"
_MOC6478_OFFLINE_ROBOTS = "https://cloud.culture.tw/robots.txt"
_MOC6478_OFFLINE_LIST = (
    "https://cloud.culture.tw/frontsite/trans/SearchShowAction.do?"
    "method=doFindTypeJ&category=all"
)
_MOC6478_OFFLINE_ATTRIBUTION = "資料來源：文化部，藝文活動-所有類別（政府資料開放授權條款第1版）"
_MOC6478_OFFLINE_MAX_BYTES = 4 * 1024 ** 2
_MOC6478_OFFLINE_MIN_GAP = 60
_MOC6478_OFFLINE_EVIDENCE_KEYS = frozenset({
    "catalogue_evidence_sha256", "retention_terms_sha256",
    "schema_evidence_sha256", "alias_evidence_sha256", "source_policy_sha256",
})


@dataclass(frozen=True)
class Moc6478OfflineCompatibilityReview:
    """Immutable non-operational evidence summary. No plan, URL or grant API.

    Even a manually constructed instance cannot be passed to the existing
    ledger as an intent. No downstream transport or admission consumes it.
    """
    policy_sha256: str
    review_sha256: str
    robots_state: str
    robots_spacing_seconds: int | None
    robots_reason: str | None
    robots_retry_after: str | None
    list_sha256: str | None
    list_candidate_count: int | None
    list_evidence_mode: str
    max_bytes: int
    max_rows: int
    minimum_interval: int

    @property
    def canonical_source(self):
        return _MOC6478_OFFLINE_SOURCE

    @property
    def aliases(self):
        # Existing identity labels only; no caller-defined aliases or new grants.
        return ("6478", _MOC6478_OFFLINE_SOURCE, "moc:6478")

    @property
    def bounds(self):
        # byte cap, row cap, minimum seconds, global 24h/7d and host 24h caps
        return (self.max_bytes, self.max_rows, self.minimum_interval,
                MAX_GLOBAL_24H, MAX_GLOBAL_7D,
                MAX_HOST_24H)

    @property
    def evidence_scope(self):
        return "OFFLINE_FIXTURE_ONLY"

    @property
    def decision(self):
        return "REVIEW_ONLY_HARD_HOLD_NO_PUBLICATION"

    # Fixed properties, not fields that a caller could fill in. The summary
    # does not attest source ownership, current consent, R02 or actual usage.
    @property
    def live_get_allowed(self):
        return False

    @property
    def commit_permitted(self):
        return False

    @property
    def registry_install_allowed(self):
        return False

    @property
    def claim_allowed(self):
        return False

    @property
    def initialization_allowed(self):
        return False

    @property
    def daily_active(self):
        return False

    @property
    def source_ready(self):
        return False

    @property
    def verified_authority(self):
        return False

    @property
    def operational_state(self):
        return "HOLD_PENDING_INDEPENDENT_R02_AND_SECURITY_ADMISSION"


def _moc6478_offline_pinned_object(raw, pin, reason):
    _gov_od_require(type(raw) is bytes and 0 < len(raw) <= 262144
                    and _gov_od_digest(pin)
                    and hashlib.sha256(raw).hexdigest() == pin, reason)
    doc = _ce_json(raw)
    _gov_od_require(type(doc) is dict, reason)
    return doc


def validate_moc6478_offline_compatibility(raw, expected_sha256, *,
                                           review_raw, expected_review_sha256,
                                           robots_reply=None, list_raw=None,
                                           list_sha256=None, observed_at=None,
                                           as_of=None):
    """Pure, exact #6478 policy/fixture comparison, always non-operational.

    Both byte pins must be supplied separately and the review must bind the
    complete policy and all evidence hashes. They are only integrity pins:
    this function cannot attest where either came from. It does not construct
    FirstCapturePlan, install a registry, generate a receipt or change quota.
    Robots/LIST inputs, if present, are supplied offline fixtures only.
    """
    doc = _moc6478_offline_pinned_object(
        raw, expected_sha256, "MOC6478_OFFLINE_POLICY_PIN_HOLD")
    _gov_od_require(set(doc) == {"kind", "entry"}
                    and doc["kind"] == _MOC6478_OFFLINE_POLICY_KIND
                    and type(doc["entry"]) is dict,
                    "MOC6478_OFFLINE_POLICY_SCHEMA_HOLD")
    entry = doc["entry"]
    fixed = {
        "catalogue_id": "6478", "catalogue_url": _MOC6478_CATALOGUE,
        "publisher_key": "moc", "attribution": _MOC6478_OFFLINE_ATTRIBUTION,
        "license_url": _OD_TERMS, "robots_url": _MOC6478_OFFLINE_ROBOTS,
        "list_url": _MOC6478_OFFLINE_LIST, "format": "JSON",
        "list_kind": "FIXED_SOURCE_LIST", "aliases": [],
    }
    sizes = {"max_rows": _MOC6478_MAX_ROWS,
             "max_bytes": _MOC6478_OFFLINE_MAX_BYTES,
             "minimum_interval": _MOC6478_OFFLINE_MIN_GAP}
    _gov_od_require(set(entry) == set(fixed) | set(sizes) | _MOC6478_OFFLINE_EVIDENCE_KEYS,
                    "MOC6478_OFFLINE_ENTRY_SCHEMA_HOLD")
    _gov_od_require(all(type(entry[k]) is type(v) and entry[k] == v
                        for k, v in fixed.items()),
                    "MOC6478_OFFLINE_SOURCE_SCOPE_HOLD")
    _gov_od_require(all(type(entry[k]) is int for k in sizes)
                    and 0 < entry["max_rows"] <= sizes["max_rows"]
                    and 0 < entry["max_bytes"] <= sizes["max_bytes"]
                    and entry["minimum_interval"] >= sizes["minimum_interval"],
                    "MOC6478_OFFLINE_BOUNDS_HOLD")
    _gov_od_require(all(_gov_od_digest(entry[k])
                        for k in _MOC6478_OFFLINE_EVIDENCE_KEYS),
                    "MOC6478_OFFLINE_EVIDENCE_HOLD")
    # Existing deny sets retain priority. Exact labels only cannot be cloned,
    # renamed or split into a different catalogue to acquire another budget.
    _gov_od_require(not {"6478", _MOC6478_OFFLINE_SOURCE, "moc:6478"} & BLOCKED_DATASETS
                    and "cloud.culture.tw" not in BLOCKED_HOSTS,
                    "MOC6478_OFFLINE_KNOWN_DENY_HOLD")
    review = _moc6478_offline_pinned_object(
        review_raw, expected_review_sha256, "MOC6478_OFFLINE_REVIEW_PIN_HOLD")
    expected = {"kind": _MOC6478_OFFLINE_REVIEW_KIND,
                "canonical_source": _MOC6478_OFFLINE_SOURCE,
                "policy_sha256": expected_sha256,
                **{k: entry[k] for k in _MOC6478_OFFLINE_EVIDENCE_KEYS}}
    _gov_od_require(review == expected and expected_review_sha256 != expected_sha256,
                    "MOC6478_OFFLINE_REVIEW_BINDING_HOLD")

    robots_state, spacing, robots_reason, retry_after = "NOT_RUN", None, None, None
    if robots_reply is not None:
        # Existing robots opinion for supplied synthetic evidence only.
        # The boolean assumptions below are ONLY for a fixture comparison;
        # neither current source legal authority nor prior-denial clearance
        # is established. No clean-404 exception and no operational reader.
        robots = review_government_open_data_robots(
            endpoint_url=_MOC6478_OFFLINE_LIST, approved_url=_MOC6478_OFFLINE_LIST,
            endpoint_kind="FIXED_SOURCE_LIST", reply=robots_reply,
            official_route_verified=True, access_and_reuse_verified=True,
            prior_denial_clear=True, clean_missing_verified=False)
        robots_state = robots["state"]
        robots_reason, retry_after = robots["reason"], robots["retry_after"]
        if robots_state == "ROBOTS_ONLY_PASS":
            spacing = max(entry["minimum_interval"], robots["spacing_seconds"] or 0)

    list_count, list_mode = None, "NOT_RUN"
    if any(v is not None for v in (list_raw, list_sha256, observed_at, as_of)):
        _gov_od_require(robots_state == "ROBOTS_ONLY_PASS",
                        "MOC6478_OFFLINE_ROBOTS_OPINION_HOLD")
        _gov_od_require(type(list_raw) is bytes and 0 < len(list_raw) <= entry["max_bytes"]
                        and _gov_od_digest(list_sha256)
                        and hashlib.sha256(list_raw).hexdigest() == list_sha256,
                        "MOC6478_OFFLINE_LIST_PIN_OR_BYTES_HOLD")
        rows = _ce_json(list_raw)
        _gov_od_require(type(rows) is list and 0 < len(rows) <= entry["max_rows"],
                        "MOC6478_OFFLINE_LIST_ROWS_HOLD")
        summary = moc_6478_list_review(raw=list_raw, list_sha256=list_sha256,
                                       catalogue=_MOC6478_CATALOGUE,
                                       observed_at=observed_at, as_of=as_of)
        list_count, list_mode = len(summary["review_rows"]), "LIST_ONLY"
    fixture_state = ("OFFLINE_FIXTURE_" + robots_state
                     if robots_state != "NOT_RUN" else "NOT_RUN")
    return Moc6478OfflineCompatibilityReview(
        expected_sha256, expected_review_sha256, fixture_state, spacing,
        robots_reason, retry_after, list_sha256, list_count, list_mode, entry["max_bytes"],
        entry["max_rows"], entry["minimum_interval"])


def _gov_od_history_rows(raw, expected_pin):
    """Validate the independently pinned archive projection, not the originals.

    V1 is one debit per dataset. V2 can preserve separate host debits, each
    with its own latest possible UTC bound. Archive and alias completeness
    remain external acceptance conditions; a pin is not transport authority.
    """
    _gov_od_require(type(raw) is bytes and 0 < len(raw) <= 65536
                    and _gov_od_digest(expected_pin)
                    and hashlib.sha256(raw).hexdigest() == expected_pin,
                    "OD_HISTORY_PIN_HOLD")
    doc = _ce_json(raw)
    require = _gov_od_require
    fmt = "OD_HISTORY_FORMAT_HOLD"
    require(type(doc) is dict and set(doc) == {"kind", "entries"}
            and doc["kind"] in ("EVENTRADAR_OD_HISTORY_V1", "EVENTRADAR_OD_HISTORY_V2")
            and type(doc["entries"]) is list and 3 <= len(doc["entries"]) <= 128, fmt)
    multi = doc["kind"] == "EVENTRADAR_OD_HISTORY_V2"
    debit_keys = {"host", "count", "upper", "receipt"}
    row_keys = {"dataset", "aliases"} | ({"debits"} if multi else debit_keys)
    rows, used_aliases = {}, set()
    for row in doc["entries"]:
        require(type(row) is dict and set(row) == row_keys, fmt)
        dataset, aliases = row["dataset"], row["aliases"]
        require(type(aliases) is list and len(aliases) <= 32
                and all(type(a) is str and _gov_od_DATASET.fullmatch(a)
                        for a in [dataset, *aliases])
                and len(set([dataset, *aliases])) == len(aliases) + 1
                and used_aliases.isdisjoint([dataset, *aliases]), fmt)
        debits = row["debits"] if multi else [{k: row[k] for k in debit_keys}]
        require(type(debits) is list and 1 <= len(debits) <= 2, fmt)
        hosts, total = set(), 0
        for debit in debits:
            require(type(debit) is dict and set(debit) == debit_keys, fmt)
            host, count, upper, receipt = (debit[k] for k in ("host", "count", "upper", "receipt"))
            require((upper is None or (type(upper) is int and 0 < upper <= 2**63-1))
                    and ((count is None and len(debits) == 1 and host is None and receipt is None)
                         or (type(count) is int and 1 <= count <= 4
                             and type(host) is str
                             and (host in BLOCKED_HOSTS or _gov_od_ORIGIN.fullmatch(host))
                             and _gov_od_digest(receipt))), fmt)
            require(host not in hosts, fmt)
            hosts.add(host)
            # A shared evidence receipt is not a shared request budget.
            total += count or 0
        require(total <= 4, fmt)
        used_aliases.update([dataset, *aliases])
        rows[dataset] = {"dataset": dataset, "aliases": aliases, "debits": debits}
    coverage = "OD_HISTORY_COVERAGE_HOLD"
    require(BLOCKED_DATASETS <= rows.keys(), coverage)
    for dataset, host, count in (("tainex", None, None), ("7778", "media.taiwan.net.tw", 1),
                                 ("123038", "data.ntpc.gov.tw", 1)):
        debits = rows[dataset]["debits"]
        require(len(debits) == 1 and (debits[0]["host"], debits[0]["count"]) == (host, count), coverage)
    return tuple(rows.values())


class GovOpenDataLedger:
    """Private local single-executor receipt journal. Never use as a network lease.

    A successful committed intent records possible egress, not proof of an
    HTTP request. The first such row is the irrevocable dataset consumption.
    A process crash leaves its PENDING row; reopening is readback-only until
    a future independently validated disposition exists. No restore/replay API.
    """

    def __init__(self, root, activation, *, bootstrap_offline=False, expected_id=None,
                 history_payload=None, expected_history_pin=None):
        try:
            import fcntl
        except ImportError as exc:
            raise ValueError("OD_SINGLE_EXECUTOR_LOCK_UNAVAILABLE") from exc
        _gov_od_require(isinstance(activation, PilotActivation), "OD_NOT_ACTIVE")
        self._history_pin = expected_history_pin
        if history_payload is not None or expected_history_pin is not None:
            _gov_od_require(bootstrap_offline is (history_payload is not None)
                            and _gov_od_digest(expected_history_pin), "OD_HISTORY_PIN_HOLD")
            if bootstrap_offline:
                _gov_od_history_rows(history_payload, expected_history_pin)
        self._activation = activation
        pin = activation.receipt_hash()
        root = Path(root).absolute()
        st = root.stat()
        _gov_od_require(root.resolve(strict=True) == root and stat.S_ISDIR(st.st_mode)
                 and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700,
                 "OD_PRIVATE_ROOT_HOLD")
        self._db = None
        self._lock = os.open(root / ".od-ledger.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as e:
                raise ValueError("OD_SECOND_WRITER_HOLD") from e
            for name in (".od-ledger.lock", "od-ledger.db", "od-ledger.db-wal",
                         "od-ledger.db-shm", "od-ledger.db-journal"):
                self._validate_file(root / name)
            dbpath = root / "od-ledger.db"
            if bootstrap_offline is True:
                _gov_od_require(expected_id is None and not any((root / f"od-ledger.db{f}").exists()
                                                         for f in ("-wal", "-shm", "-journal")),
                         "OD_BOOTSTRAP_HOLD")
                fd = os.open(dbpath, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                os.close(fd)
            else:
                _gov_od_require(_gov_od_digest(expected_id) and dbpath.is_file(), "OD_MISSING_LEDGER_HOLD")
            mode = "rw"
            self._db = sqlite3.connect(dbpath.as_uri() + "?mode=" + mode, uri=True,
                                       timeout=0, isolation_level=None)
            self._db.execute("PRAGMA synchronous=FULL")
            fingerprint = _gov_od_hash([st.st_dev, st.st_ino, st.st_uid])
            if bootstrap_offline is True:
                _gov_od_require(self._db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",),
                         "OD_WAL_HOLD")
                self._db.executescript("""
                    CREATE TABLE meta (
                        singleton INTEGER PRIMARY KEY CHECK (singleton=1),
                        ledger_id TEXT NOT NULL, activation_pin TEXT NOT NULL,
                        root_pin TEXT NOT NULL);
                    CREATE TABLE intents (
                        serial INTEGER PRIMARY KEY,
                        dataset TEXT NOT NULL, seq INTEGER NOT NULL CHECK (seq BETWEEN 0 AND 3),
                        manifest_pin TEXT NOT NULL, session TEXT NOT NULL,
                        role TEXT NOT NULL, host TEXT NOT NULL, url TEXT NOT NULL,
                        possible_upper INTEGER NOT NULL, min_gap INTEGER NOT NULL CHECK (min_gap>=10),
                        completed_upper INTEGER, receipt TEXT, proceed INTEGER CHECK (proceed IN (0,1)),
                        selected_id_sha256 TEXT,
                        retry_after_upper INTEGER,
                        UNIQUE (dataset, seq));
                    CREATE INDEX intent_quota ON intents(MAX(possible_upper,
                                                   COALESCE(completed_upper,possible_upper)), host);
                    PRAGMA user_version=2;
                """)
                expected_id = secrets.token_hex(32)
                self._db.execute("BEGIN IMMEDIATE")
                if history_payload is not None:
                    self._db.execute("CREATE TABLE retired_history (id INTEGER PRIMARY KEY CHECK(id=1), payload BLOB NOT NULL)")
                    self._db.execute("INSERT INTO retired_history VALUES (1,?)", (history_payload,))
                    self._db.execute("PRAGMA user_version=3")
                self._db.execute("INSERT INTO meta VALUES (1,?,?,?)", (expected_id, pin, fingerprint))
                self._db.commit()
            _gov_od_require(self._db.execute("PRAGMA user_version").fetchone()
                            == (3 if self._history_pin is not None else 2,),
                            "OD_LEDGER_SCHEMA_READBACK_REQUIRED_HOLD")
            meta = self._db.execute("SELECT ledger_id,activation_pin,root_pin FROM meta WHERE singleton=1").fetchone()
            _gov_od_require(meta == (expected_id, pin, fingerprint)
                     and self._db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
                     and self._db.execute("PRAGMA quick_check").fetchone() == ("ok",),
                     "OD_LEDGER_IDENTITY_OR_INTEGRITY_HOLD")
            self._retired_history()
            self.ledger_id = expected_id
            self._session = secrets.token_hex(32)
            _tainex_sync_directory(root)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _validate_file(path):
        try:
            st = path.lstat()
        except FileNotFoundError:
            return
        _gov_od_require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
                 and st.st_nlink == 1 and not st.st_mode & 0o077,
                 "OD_LEDGER_PATH_HOLD")

    def close(self):
        try:
            if self._db is not None:
                self._db.close()
                self._db = None
        finally:
            if self._lock is not None:
                os.close(self._lock)
                self._lock = None

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def readback(self):
        """JSON-ready audit metadata; do not publicly expose private journal URLs."""
        return [{"dataset": d, "seq": s, "role": role, "host": h,
                 "possible_upper": p, "state": "PENDING" if c is None else (
                     "PROCEED_RECORDED" if allowed else "STOP_RECORDED"),
                 "completed_upper": c, "receipt_sha256": receipt, "retry_after_upper": retry}
                for d,s,role,h,p,c,receipt,allowed,retry in self._db.execute("""
                    SELECT dataset,seq,role,host,possible_upper,completed_upper,receipt,proceed,retry_after_upper
                    FROM intents ORDER BY serial
                """)]

    def _retired_history(self):
        if self._history_pin is None:
            return ()
        try:
            payload = self._db.execute("SELECT payload FROM retired_history WHERE id=1").fetchone()
        except sqlite3.DatabaseError as exc:
            raise ValueError("OD_HISTORY_READBACK_HOLD") from exc
        _gov_od_require(payload is not None, "OD_HISTORY_READBACK_HOLD")
        return _gov_od_history_rows(payload[0], self._history_pin)

    def _historical_quota(self, plan, host, lower):
        rows = self._retired_history()
        keys = {plan.dataset, *plan.alias_keys}
        for row in rows:
            # Frozen identifiers never age out; quota debits do.
            _gov_od_require(keys.isdisjoint([row["dataset"], *row["aliases"]]),
                            "OD_HISTORY_NEVER_RERUN_HOLD")
        day_total = week_total = host_day_total = 0
        for row in rows:
            for debit in row["debits"]:
                upper, count = debit["upper"], debit["count"]
                _gov_od_require(upper is not None, "OD_HISTORY_TIME_UNVERIFIED_HOLD")
                _gov_od_require(count is not None or upper <= lower-7*DAY,
                                "OD_HISTORY_UNKNOWN_QUOTA_HOLD")
                _gov_od_require(lower >= upper + plan.minimum_interval, "OD_HISTORY_DELAY_HOLD")
                if upper > lower-7*DAY:
                    week_total += count
                    if upper > lower-DAY:
                        day_total += count
                        if debit["host"] == host:
                            host_day_total += count
        return day_total, week_total, host_day_total

    def claim_pending(self, *, plan, seq, clock, detail_id=None, expected_revision=None):
        _gov_od_require(isinstance(plan, FirstCapturePlan) and isinstance(clock, TrustedClockBounds)
                 and type(seq) is int, "OD_BAD_INTENT")
        clock.check(self._activation)
        stages = plan.stages()
        _gov_od_require(0 <= seq < len(stages) <= 4, "OD_SEQUENCE_HOLD")
        role, url = stages[seq]
        if role == "DETAIL":
            _gov_od_require(isinstance(detail_id, str) and _gov_od_EVENT_ID.fullmatch(detail_id),
                     "OD_SAME_ID_REQUIRED")
            url += detail_id
        else:
            _gov_od_require(detail_id is None, "OD_UNEXPECTED_DETAIL_ID")
        host = _gov_od_host(url)
        _gov_od_require(role != "DETAIL" or url not in {plan.list_url, f"https://{host}/robots.txt"},
                        "OD_DUPLICATE_URL_HOLD")
        plan_pin = plan.identity_hash()
        db = self._db
        db.execute("BEGIN IMMEDIATE")
        try:
            if expected_revision is not None:
                _gov_od_require(_gov_od_digest(expected_revision) and self._history_pin is not None
                                and _mobile_rehearsal_revision(db, self.ledger_id, self._history_pin)[0]
                                == expected_revision, "OD_MOBILE_REVISION_HOLD")
            old_24, old_7, old_host = self._historical_quota(plan, host, clock.lower)
            last = db.execute("""
                SELECT dataset,seq,manifest_pin,session,possible_upper,completed_upper,proceed,min_gap
                FROM intents ORDER BY serial DESC LIMIT 1
            """).fetchone()
            used = db.execute("SELECT COUNT(*) FROM intents WHERE dataset=?", (plan.dataset,)).fetchone()[0]
            _gov_od_require(used == seq, "OD_CONSUMED_DATASET_OR_OUT_OF_SEQUENCE_HOLD")
            if last:
                previous_dataset, previous_seq, old_pin, old_session, possible, completed, allowed, old_gap = last
                _gov_od_require(completed is not None, "OD_UNCERTAIN_NO_REPLAY_HOLD")
                if seq:
                    _gov_od_require((previous_dataset, previous_seq, old_pin, old_session, allowed)
                             == (plan.dataset, seq - 1, plan_pin, self._session, 1),
                             "OD_NO_CONTINUATION_HOLD")
                if seq > 1:
                    selection = db.execute("""
                        SELECT selected_id_sha256 FROM intents WHERE dataset=? AND seq=1
                          AND role='LIST' AND manifest_pin=? AND session=? AND proceed=1
                    """, (plan.dataset,plan_pin,self._session)).fetchone()
                    _gov_od_require(selection is not None and _gov_od_digest(selection[0]),
                                    "OD_LIST_DETAIL_SELECTION_HOLD")
                    if role == "DETAIL":
                        _gov_od_require(selection[0] == _gov_od_hash(detail_id),
                                        "OD_SAME_ID_REQUIRED")
                _gov_od_require(clock.lower >= max(possible, completed) + max(old_gap, plan.minimum_interval),
                         "OD_DELAY_OR_CLOCK_ROLLBACK_HOLD")
            else:
                _gov_od_require(seq == 0, "OD_NO_PRIOR_STAGE_HOLD")
            # Preserve the previous authority's slower rate across another host's
            # intervening requests. An observed 429 deadline likewise survives a
            # new dataset or process session and is not reset at local midnight.
            last_host_gap, retry_until, prior_host_rate = db.execute("""
                SELECT MAX(MAX(possible_upper,completed_upper)+min_gap), MAX(retry_after_upper), MAX(min_gap)
                FROM intents WHERE host=?
            """, (host,)).fetchone()
            _gov_od_require(last_host_gap is None or clock.lower >= last_host_gap, "OD_HOST_DELAY_HOLD")
            _gov_od_require(retry_until is None or clock.lower >= retry_until, "OD_RETRY_AFTER_HOLD")
            # The request can be sent after PENDING but no later than its
            # receipt. Without a trusted send time, age from the later bound.
            c_24, c_7, c_host = db.execute("""
                SELECT COALESCE(SUM(latest_possible > ?), 0), COUNT(*),
                       COALESCE(SUM(latest_possible > ? AND host = ?), 0)
                FROM (SELECT MAX(possible_upper,COALESCE(completed_upper,possible_upper))
                             AS latest_possible, host FROM intents)
                WHERE latest_possible > ?
            """, (clock.lower-DAY, clock.lower-DAY, host, clock.lower-7*DAY)).fetchone()
            _gov_od_require(c_24 + old_24 < MAX_GLOBAL_24H and c_7 + old_7 < MAX_GLOBAL_7D
                            and c_host + old_host < MAX_HOST_24H,
                     "OD_ROLLING_QUOTA_HOLD")
            db.execute("""
                INSERT INTO intents(dataset,seq,manifest_pin,session,role,host,url,possible_upper,min_gap)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (plan.dataset,seq,plan_pin,self._session,role,host,url,clock.upper,max(plan.minimum_interval, prior_host_rate or MIN_INTERVAL)))
            db.commit()
        except BaseException:
            db.rollback()
            raise
        # The exact URL comes from the committed transaction, not a second caller parameter.
        return {"dataset": plan.dataset, "seq": seq, "role": role, "url": url,
                "possible_upper": clock.upper, "production_authority": False}

    def leave_receipt(self, *, dataset, seq, clock, receipt_sha256, proceed,
                      retry_after_upper=None, observed_min_gap=None, selected_list_id=None):
        """The collector archives before this call and converts Retry-After to UTC.

        Supply selected_list_id only when validated against the archived LIST
        linked by receipt_sha256. Absence permits LIST preservation but cannot
        authorize even a DETAIL-host robots attempt. This offline journal
        binds selection; it does not attest the collector or original bytes.

        An absent/indeterminate 429 cooldown must be handled by the production
        provider's STOP scope; this optional field records an attested bound.
        """
        _gov_od_require(isinstance(clock, TrustedClockBounds) and type(proceed) is bool
                 and type(seq) is int and _gov_od_digest(receipt_sha256), "OD_RECEIPT_FORMAT_HOLD")
        clock.check(self._activation)
        _gov_od_require(retry_after_upper is None or (type(retry_after_upper) is int and not proceed
                 and clock.upper <= retry_after_upper <= 2**63-1), "OD_RETRY_AFTER_FORMAT_HOLD")
        _gov_od_require(observed_min_gap is None or (type(observed_min_gap) is int
                        and observed_min_gap >= MIN_INTERVAL and proceed),
                        "OD_OBSERVED_SPACING_HOLD")
        _gov_od_require(selected_list_id is None or (proceed and seq == 1
                        and isinstance(selected_list_id,str)
                        and _gov_od_EVENT_ID.fullmatch(selected_list_id)), "OD_LIST_DETAIL_SELECTION_HOLD")
        selected_pin = None if selected_list_id is None else _gov_od_hash(selected_list_id)
        db = self._db
        db.execute("BEGIN IMMEDIATE")
        try:
            last = db.execute("""
                SELECT serial,dataset,seq,session,possible_upper,completed_upper,role
                FROM intents ORDER BY serial DESC LIMIT 1
            """).fetchone()
            _gov_od_require(last is not None and last[1:4] == (dataset,seq,self._session)
                     and last[5] is None and clock.lower >= last[4], "OD_RECEIPT_FENCE_HOLD")
            _gov_od_require(selected_pin is None or last[6] == "LIST", "OD_LIST_DETAIL_SELECTION_HOLD")
            db.execute("""
                UPDATE intents SET completed_upper=?, receipt=?, proceed=?, retry_after_upper=?,
                                   min_gap=MAX(min_gap,?), selected_id_sha256=?
                WHERE serial=?
            """, (clock.upper, receipt_sha256, int(proceed), retry_after_upper,
                  observed_min_gap or MIN_INTERVAL, selected_pin, last[0]))
            db.commit()
        except BaseException:
            db.rollback()
            raise


def bind_government_open_data_list_robots_rehearsal(*, ledger, plan, clock, reply, endpoint_kind,
                                                    evidence, archive_sha256):
    """Bind an offline archived robots receipt to the exact pending LIST authority.

    This path never opens transport. Its booleans, UTC and archive digest are
    rehearsal inputs, not authoritative production attestations. The detail
    authority requires a separate receipt even when sharing a host/path policy.
    """
    _gov_od_require(type(ledger) is GovOpenDataLedger and type(plan) is FirstCapturePlan
                    and type(evidence) is dict and isinstance(clock, TrustedClockBounds)
                    and _gov_od_digest(archive_sha256), "OD_REHEARSAL_PACKET_HOLD")
    endpoint = plan.list_url
    data_robots = plan.stages()[0][1]
    active = ledger._db.execute("""SELECT dataset,seq,role,url,manifest_pin,session,completed_upper
        FROM intents ORDER BY serial DESC LIMIT 1""").fetchone()
    _gov_od_require(active == (plan.dataset, 0, "ROBOTS", data_robots,
                              plan.identity_hash(), ledger._session, None), "OD_ROBOTS_INTENT_BINDING_HOLD")
    result = review_government_open_data_robots(
        endpoint_url=endpoint, approved_url=endpoint, endpoint_kind=endpoint_kind, reply=reply,
        official_route_verified=evidence.get("official_route_verified"),
        access_and_reuse_verified=evidence.get("access_and_reuse_verified"),
        prior_denial_clear=evidence.get("prior_denial_clear"),
        clean_missing_verified=evidence.get("clean_missing_verified"),
        known_policy_deny=evidence.get("known_policy_deny"))
    proceed = result["state"] == "ROBOTS_ONLY_PASS"
    retry = None
    if result["reason"] == "GOV_OD_ROBOTS_RATE_LIMITED":
        value = result["retry_after"]
        if isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value, re.ASCII):
            retry = clock.upper + int(value)
        elif isinstance(value, str):
            from email.utils import parsedate_to_datetime
            try:
                when = parsedate_to_datetime(value)
                if when.utcoffset() is not None and when >= datetime.fromtimestamp(clock.upper, timezone.utc):
                    retry = int(when.timestamp())
            except (ValueError, OverflowError, TypeError, OSError):
                pass
        if retry is None:
            # Missing or invalid value stays quarantined for this simulated
            # ledger; no automatic retry/alternate dataset on this host.
            retry = 2**63 - 1
    elif result["reason"] in ("GOV_OD_ROBOTS_REJECTED", "GOV_OD_ROBOTS_MASKED_REJECTION"):
        # Authority-wide rejection of robots is neither a clean 404 nor an
        # invitation to retry under a different dataset on the same host.
        retry = 2**63 - 1
    ledger.leave_receipt(dataset=plan.dataset, seq=0, clock=clock, receipt_sha256=archive_sha256,
                         proceed=proceed, retry_after_upper=retry,
                         observed_min_gap=result["spacing_seconds"] if proceed else None)
    return {**result, "pilot_active": False, "production_authority": False}


_OD_CAS_REF="refs/eventradar/rehearsal/government-open-data"
_OD_CAS_ZERO="0"*40
_OD_CAS_SHA=re.compile(r"[0-9a-f]{40}",re.ASCII)


def _gov_od_cas_git(repo, *argv, body=b"", tolerate_mismatch=False):
    # Fixed local Git binary/arguments. Disable inherited configs, replacement
    # objects, hooks, and all Git transports. This is not a remote driver.
    import subprocess
    env={"PATH":"/usr/bin:/bin","HOME":"/dev/null","XDG_CONFIG_HOME":"/dev/null",
         "LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
         "GIT_NO_REPLACE_OBJECTS":"1","GIT_ALLOW_PROTOCOL":"","GIT_TERMINAL_PROMPT":"0",
         "GIT_AUTHOR_NAME":"EventRadar Rehearsal","GIT_AUTHOR_EMAIL":"offline@example.invalid",
         "GIT_COMMITTER_NAME":"EventRadar Rehearsal","GIT_COMMITTER_EMAIL":"offline@example.invalid"}
    try:
        proc=subprocess.run(["/usr/bin/git","--git-dir="+str(repo),"-c","core.hooksPath=/dev/null",
                             "-c","core.fsync=committed,loose-object,reference",
                             "-c","core.fsyncMethod=fsync","-c","commit.gpgsign=false",*argv],
                            cwd=repo,env=env,input=body,capture_output=True,timeout=8)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError("OD_CAS_UNKNOWN_READBACK_ONLY_HOLD") from exc
    if tolerate_mismatch:
        return proc.returncode==0
    _gov_od_require(proc.returncode==0 and len(proc.stdout)<=16384,"OD_CAS_GIT_READBACK_HOLD")
    return proc.stdout


def _government_open_data_cas_file(path, root):
    """Drive a real local Git CAS against one isolated test ref; no grants."""
    packet=_ce_json(_tourism_read(path,8192))
    _gov_od_require(isinstance(packet,dict) and set(packet)=={
        "kind","ledger","expected","receipt_sha256","intent_nonce_sha256"},
        "OD_CAS_PACKET_HOLD")
    name=packet["ledger"]
    old=packet["expected"]
    _gov_od_require(packet["kind"]=="EVENTRADAR_GOV_OD_LOCAL_CAS_REHEARSAL_V1"
                    and isinstance(name,str) and re.fullmatch(r"[a-z][a-z0-9-]{0,47}\.git",name,re.ASCII)
                    and isinstance(old,str) and _OD_CAS_SHA.fullmatch(old)
                    and _gov_od_digest(packet["receipt_sha256"]) and _gov_od_digest(packet["intent_nonce_sha256"]),
                    "OD_CAS_PACKET_HOLD")
    sandbox=root/"_od_cas_rehearsal"
    repo=sandbox/name
    _gov_od_require(not sandbox.is_symlink() and not repo.is_symlink() and repo.is_dir()
                    and repo.resolve(strict=True)==repo and repo.stat().st_uid==os.getuid()
                    and stat.S_IMODE(repo.stat().st_mode)==0o700,
                    "OD_CAS_PRIVATE_REPO_HOLD")
    for component in ("objects","refs","config","HEAD"):
        x=repo/component
        _gov_od_require(x.exists() and not x.is_symlink(),"OD_CAS_PRIVATE_REPO_HOLD")
    # Accept only a freshly initialized test repository's fixed bare config,
    # never a repository linked to an existing remote, hook or object store.
    config=_tourism_read(repo/"config",1024)
    _gov_od_require(re.fullmatch(rb"\[core\]\n\trepositoryformatversion = 0\n"
                                 rb"\tfilemode = (?:true|false)\n\tbare = true\n",config)
                    and not any(os.path.lexists(repo/x) for x in
                                ("commondir","objects/info/alternates","objects/info/http-alternates"))
                    and all(not (repo/x).is_symlink() for x in
                            ("refs/eventradar","refs/eventradar/rehearsal",_OD_CAS_REF,"packed-refs")),
                    "OD_CAS_TEST_REPO_CONFIG_HOLD")
    _gov_od_require(_gov_od_cas_git(repo,"rev-parse","--is-bare-repository","--show-object-format")
                    ==b"true\nsha1\n","OD_CAS_PRIVATE_REPO_HOLD")
    # This implementation is deliberately a disposable proof of expected-head
    # transaction semantics, not the authoritative SQLite journal or a lease.
    def verify(commit, expected_record=None):
        line=_gov_od_cas_git(repo,"rev-list","--max-count=1","--parents",commit).decode("ascii").strip().split()
        _gov_od_require(len(line) in {1,2} and line[0]==commit,"OD_CAS_PARENT_HOLD")
        previous=_OD_CAS_ZERO if len(line)==1 else line[1]
        blob=_gov_od_cas_git(repo,"show",commit+":rehearsal.json")
        x=_ce_json(blob)
        _gov_od_require(isinstance(x,dict) and set(x)=={"kind","expected","receipt_sha256","intent_nonce_sha256"}
                        and x["kind"]==packet["kind"] and x["expected"]==previous
                        and _gov_od_digest(x["receipt_sha256"]) and _gov_od_digest(x["intent_nonce_sha256"])
                        and (expected_record is None or x==expected_record),"OD_CAS_RECEIPT_READBACK_HOLD")
    if old!=_OD_CAS_ZERO:
        verify(old)
    record={k:v for k,v in packet.items() if k!="ledger"}
    body=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    blob=_gov_od_cas_git(repo,"hash-object","-w","--stdin",body=body).strip().decode("ascii")
    _gov_od_require(_OD_CAS_SHA.fullmatch(blob),"OD_CAS_OBJECT_HOLD")
    tree=_gov_od_cas_git(repo,"mktree",body=f"100644 blob {blob}\trehearsal.json\n".encode("ascii")).strip().decode("ascii")
    _gov_od_require(_OD_CAS_SHA.fullmatch(tree),"OD_CAS_OBJECT_HOLD")
    parents=("-p",old) if old!=_OD_CAS_ZERO else ()
    candidate=_gov_od_cas_git(repo,"commit-tree",tree,*parents,body=b"Offline CAS rehearsal only\n").strip().decode("ascii")
    _gov_od_require(_OD_CAS_SHA.fullmatch(candidate),"OD_CAS_OBJECT_HOLD")
    verify(candidate,record)
    won=_gov_od_cas_git(repo,"update-ref","--no-deref",_OD_CAS_REF,candidate,old,tolerate_mismatch=True)
    head=_gov_od_cas_git(repo,"show-ref","--verify","--hash",_OD_CAS_REF).strip().decode("ascii")
    _gov_od_require(_OD_CAS_SHA.fullmatch(head),"OD_CAS_REF_READBACK_HOLD")
    verify(head,record if won else None)
    # A moving ref after an otherwise successful write is uncertain. Don’t
    # retry or advertise ownership. A loser only reports the observed head.
    _gov_od_require(not won or head==candidate,"OD_CAS_UNKNOWN_READBACK_ONLY_HOLD")
    return {"decision":"LOCAL_CAS_COMMIT_READBACK_ONLY" if won else "LOCAL_CAS_NO_OWNERSHIP_HOLD",
            "candidate":candidate,"readback":head,"expected":old,"pilot_active":False,
            "native_get":0,"source_claims":0,"published_delta":0,"commit_permitted":False,
            "release_state":HOLD}


_GOV_OD_ACTIVATION_KIND="EVENTRADAR_GOV_OD_ACTIVATION_V1"
_GOV_OD_READBACK_KIND="EVENTRADAR_GOV_OD_INDEPENDENT_READBACK_V1"
_GOV_OD_MAX_READBACK_WAIT=3600
_GOV_OD_PIN_FIELDS=("activation_id","policy_sha256","validation_sha256","ledger_identity_sha256",
                    "ledger_revision_sha256","manifest_registry_sha256","writer_identity_sha256",
                    "transport_binding_sha256","clock_authority_sha256")


def _gov_od_attestation_bytes(role,message):
    if role not in ("ACTIVATE","READBACK","CLOCK","MOBILE_PEND_READBACK","MOBILE_DEVICE") or not isinstance(message,dict):
        raise ValueError("OD_ATTESTATION_SCHEMA_HOLD")
    prefix=b"EventRadar government Open Data pilot v1\0"+role.encode("ascii")+b"\0"
    body=prefix+json.dumps(message,sort_keys=True,ensure_ascii=True,separators=(",",":"),
                           allow_nan=False).encode("ascii")
    _gov_od_require(len(body)<=8192,"OD_ATTESTATION_SIZE_HOLD")
    return body


def _gov_od_sig_bytes(signed):
    if not isinstance(signed,str) or len(signed)!=88:
        raise ValueError("OD_ATTESTATION_FORMAT_HOLD")
    try:
        raw=base64.b64decode(signed,validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("OD_ATTESTATION_FORMAT_HOLD") from exc
    _gov_od_require(len(raw)==64 and base64.b64encode(raw).decode()==signed,"OD_ATTESTATION_FORMAT_HOLD")
    return raw


def _gov_od_verify_detached_ed25519(role,message,signature,public_der):
    # Fixed SPKI Ed25519 header followed by the 32-byte public key only.
    prefix=bytes.fromhex("302a300506032b6570032100")
    _gov_od_require(isinstance(public_der,bytes) and len(public_der)==44
                    and public_der.startswith(prefix),"OD_ATTESTATION_KEY_HOLD")
    encoded=_gov_od_attestation_bytes(role,message)
    sig=_gov_od_sig_bytes(signature)
    return _gov_od_verify_openssl(encoded,sig,public_der,p256=False)


def _gov_od_verify_openssl(encoded,sig,public_der,*,p256):
    import subprocess
    import sys
    import tempfile
    # Do not trust an environment PATH or a packet-provided executable.
    termux = Path("/data/data/com.termux/files/usr/bin")
    exe = (termux/"openssl" if Path(sys.executable).resolve().parent==termux
           else Path("/usr/bin/openssl"))
    command = (["dgst","-sha256","-keyform","DER","-verify","public.der","-signature","signature","message"]
               if p256 else ["pkeyutl","-verify","-rawin","-pubin","-keyform","DER",
                             "-inkey","public.der","-in","message","-sigfile","signature"])
    with tempfile.TemporaryDirectory(prefix="od-readback-") as local:
        root=Path(local)
        for name, data in (("message",encoded),("signature",sig),("public.der",public_der)):
            fd=os.open(root/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,"wb") as stream:
                stream.write(data)
        try:
            result=subprocess.run([str(exe),*command],cwd=root,stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False,
                env={"PATH":"/usr/bin:/bin","LANG":"C","OPENSSL_CONF":"/dev/null"})
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("OD_ATTESTATION_VERIFIER_UNAVAILABLE_HOLD") from exc
    _gov_od_require(result.returncode==0,"OD_ATTESTATION_SIGNATURE_HOLD")
    return hashlib.sha256(encoded+sig).hexdigest()


def verify_government_open_data_activation_rehearsal(*, activation, readback,
        activation_signature, readback_signature, activator_public_der, verifier_public_der, trust_pins, clock):
    """Validate an activation/readback contract offline. Never grants egress.

    A future protected provider has to supply and authenticate the trust pins,
    the pinned clock authority and the fresh bounds. Here they are read-only
    inputs to a verifier with no production config, network code or write path.
    A successful result demonstrates the contract, not a live activation.
    """
    if (not isinstance(trust_pins,dict)
            or set(trust_pins)!=(set(_GOV_OD_PIN_FIELDS)|{"activator_key_sha256","verifier_key_sha256"})
            or not all(_gov_od_digest(v) for v in trust_pins.values())
            or not isinstance(activator_public_der,bytes) or not isinstance(verifier_public_der,bytes)
            or trust_pins["activator_key_sha256"]==trust_pins["verifier_key_sha256"]
            or hashlib.sha256(activator_public_der).hexdigest()!=trust_pins["activator_key_sha256"]
            or hashlib.sha256(verifier_public_der).hexdigest()!=trust_pins["verifier_key_sha256"]):
        raise ValueError("OD_ACTIVATION_TRUST_PINS_HOLD")
    if (not isinstance(activation,dict)
            or set(activation)!=(set(_GOV_OD_PIN_FIELDS)|{"kind","recorded_at_utc"})
            or activation["kind"]!=_GOV_OD_ACTIVATION_KIND
            or any(activation[k]!=trust_pins[k] for k in _GOV_OD_PIN_FIELDS)
            or type(activation["recorded_at_utc"]) is not int or activation["recorded_at_utc"]<=0):
        raise ValueError("OD_ACTIVATION_RECORD_BINDING_HOLD")
    first=_gov_od_verify_detached_ed25519("ACTIVATE",activation,activation_signature,activator_public_der)
    if (not isinstance(readback,dict) or set(readback)!={"kind","activation_id","activation_attestation_sha256",
            "readback_at_utc","ledger_revision_sha256","ledger_identity_sha256","clock_authority_sha256"}
            or readback["kind"]!=_GOV_OD_READBACK_KIND or readback["activation_attestation_sha256"]!=first
            or any(readback[k]!=trust_pins[k] for k in ("activation_id","ledger_revision_sha256",
                  "ledger_identity_sha256","clock_authority_sha256"))
            or type(readback["readback_at_utc"]) is not int
            or not activation["recorded_at_utc"]<=readback["readback_at_utc"]<=
                   activation["recorded_at_utc"]+_GOV_OD_MAX_READBACK_WAIT):
        raise ValueError("OD_INDEPENDENT_READBACK_BINDING_HOLD")
    proof=_gov_od_verify_detached_ed25519("READBACK",readback,readback_signature,verifier_public_der)
    start=readback["readback_at_utc"]
    contract=PilotActivation(start,start+TRIAL,activation["policy_sha256"],
                             activation["validation_sha256"],proof)
    _gov_od_require(isinstance(clock,TrustedClockBounds),"OD_CLOCK_HOLD")
    clock.check(contract)
    return {"decision":"REHEARSAL_VERIFIED_NOT_ACTIVE","production_authority":False,
            "pilot_active":False,"effective_at_utc":None,"expires_at_utc":None,
            "simulated_effective_at_utc":start,"simulated_expires_at_utc":start+TRIAL,
            "activation_attestation_sha256":first,"independent_readback_sha256":proof,
            "ledger_identity_sha256":trust_pins["ledger_identity_sha256"],
            "ledger_revision_sha256":trust_pins["ledger_revision_sha256"],
            "native_get":0,"source_claims":0,"published_delta":0,"commit_permitted":False,
            "release_state":HOLD}


_GOV_OD_CLOCK_KIND="EVENTRADAR_GOV_OD_UTC_ATTESTATION_V1"
_GOV_OD_CLOCK_PURPOSES=frozenset({"PILOT_READBACK","PENDING_SOURCE_STAGE","COMPLETION_RECEIPT"})


def _gov_od_decode_public_der(src):
    _gov_od_require(isinstance(src,str) and len(src)==60,"OD_ATTESTATION_KEY_HOLD")
    try:
        out=base64.b64decode(src,validate=True)
    except (ValueError,TypeError) as exc:
        raise ValueError("OD_ATTESTATION_KEY_HOLD") from exc
    _gov_od_require(base64.b64encode(out).decode("ascii")==src,"OD_ATTESTATION_KEY_HOLD")
    return out


def verify_government_open_data_clock_envelope(*, envelope, signature, clock_public_der,
        authority_sha256, activation_id, ledger_revision_sha256, purpose, nonce_sha256,
        sent_mono_ns, received_mono_ns, current_mono_ns):
    """Conservative bounds from an independently pinned signed UTC reply.

    A production client must generate a new challenge, durably bind and
    consume it for this operation, and capture all three monotonic values
    on the same trusted host/boot. Serialized timing values here are only
    for rehearsal, never accepted as evidence of that runtime behavior.
    """
    pins={"nonce_sha256":nonce_sha256,"activation_id":activation_id,
          "ledger_revision_sha256":ledger_revision_sha256}
    _gov_od_require(all(_gov_od_digest(v) for v in [authority_sha256,*pins.values()])
                    and isinstance(clock_public_der,bytes)
                    and hashlib.sha256(clock_public_der).hexdigest()==authority_sha256
                    and isinstance(purpose,str) and purpose in _GOV_OD_CLOCK_PURPOSES,
                    "OD_UTC_CLOCK_AUTHORITY_HOLD")
    _gov_od_require(isinstance(envelope,dict) and set(envelope)==
                    set(pins)|{"kind","purpose","lower_utc","upper_utc"}
                    and envelope["kind"]==_GOV_OD_CLOCK_KIND
                    and envelope["purpose"]==purpose
                    and all(envelope[k]==v for k,v in pins.items()),
                    "OD_UTC_CLOCK_CHALLENGE_HOLD")
    lo,hi=envelope["lower_utc"],envelope["upper_utc"]
    stamps=(sent_mono_ns,received_mono_ns,current_mono_ns)
    _gov_od_require(type(lo) is int and type(hi) is int and 0 < lo <= hi < 2**63-5
                    and all(type(n) is int and 0 <= n < 2**63 for n in stamps)
                    and sent_mono_ns<=received_mono_ns<=current_mono_ns
                    and current_mono_ns-sent_mono_ns<=MAX_TRUSTED_CLOCK_SPAN*10**9,
                    "OD_UTC_CLOCK_SPAN_HOLD")
    proof=_gov_od_verify_detached_ed25519("CLOCK",envelope,signature,clock_public_der)
    return _gov_od_clock_bounds(envelope,sent_mono_ns,received_mono_ns,current_mono_ns),proof


def _gov_od_clock_bounds(envelope,sent_mono_ns,received_mono_ns,current_mono_ns):
    lo,hi=envelope["lower_utc"],envelope["upper_utc"]
    _gov_od_require(current_mono_ns-sent_mono_ns<=MAX_TRUSTED_CLOCK_SPAN*10**9,
                    "OD_UTC_CLOCK_SPAN_HOLD")
    # The authority signed after the challenge and before its response
    # arrived. Round delay outward, not toward apparent precision.
    lo+=(current_mono_ns-received_mono_ns)//10**9
    hi+=(current_mono_ns-sent_mono_ns+10**9-1)//10**9
    _gov_od_require(hi-lo<=MAX_TRUSTED_CLOCK_SPAN,"OD_UTC_CLOCK_SPAN_HOLD")
    return TrustedClockBounds(lo,hi)



def _mobile_rehearsal_revision(db, expected_ledger_id, expected_history_pin):
    """Read a consistent V3 snapshot; bind the private rows without exposing them."""
    _gov_od_require(_gov_od_digest(expected_ledger_id) and _gov_od_digest(expected_history_pin)
                    and db.execute("PRAGMA user_version").fetchone() == (3,),
                    "OD_MOBILE_REHEARSAL_LEDGER_HOLD")
    meta = db.execute("SELECT ledger_id,activation_pin,root_pin FROM meta WHERE singleton=1").fetchone()
    _gov_od_require(meta is not None and meta[0] == expected_ledger_id,
                    "OD_MOBILE_REHEARSAL_LEDGER_HOLD")
    saved = db.execute("SELECT payload FROM retired_history WHERE id=1").fetchone()
    _gov_od_require(saved is not None, "OD_HISTORY_READBACK_HOLD")
    _gov_od_history_rows(saved[0], expected_history_pin)
    rows = db.execute("""
        SELECT serial,dataset,seq,manifest_pin,session,role,host,url,possible_upper,min_gap,
               completed_upper,receipt,proceed,selected_id_sha256,retry_after_upper
        FROM intents ORDER BY serial LIMIT 4097
    """).fetchall()
    _gov_od_require(len(rows) <= 4096,"OD_MOBILE_REHEARSAL_LEDGER_HOLD")
    return _gov_od_hash(["EVENTRADAR_V3_MOBILE_REHEARSAL_REVISION",meta,expected_history_pin,rows]), (
            rows[-1] if rows else None)


def read_mobile_r02_preclaim_snapshot(db, expected_ledger_id, expected_history_pin):
    """Collect local R02 intake evidence; never attest freshness, device or custody.

    Caller owns the closed/pinned attachment or existing read-only connection.
    The operation never reserves an intent and refuses a caller's live transaction.
    """
    require = _gov_od_require
    require(not db.in_transaction
            and db.execute("PRAGMA query_only").fetchone() == (1,)
            and db.execute("PRAGMA trusted_schema").fetchone() == (0,),
            "R02_READ_ONLY_CONNECTION_REQUIRED_HOLD")
    db.execute("BEGIN")
    try:
        require(all(row[1] in ("main", "temp") for row in db.execute("PRAGMA database_list"))
                and db.execute("SELECT 1 FROM temp.sqlite_schema LIMIT 1").fetchone() is None,
                "R02_SINGLE_MAIN_DATABASE_REQUIRED_HOLD")
        names = db.execute(
            "SELECT name FROM main.sqlite_schema WHERE type='table' AND rootpage>0 "
            "AND name IN ('meta','retired_history','intents') ORDER BY name"
        ).fetchall()
        require(names == [("intents",), ("meta",), ("retired_history",)],
                "R02_LEDGER_SCHEMA_HOLD")
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)],
                "R02_SQLITE_INTEGRITY_HOLD")
        revision, _ = _mobile_rehearsal_revision(db, expected_ledger_id, expected_history_pin)
        total, pending = db.execute(
            "SELECT count(*), count(CASE WHEN completed_upper IS NULL THEN 1 END) FROM intents"
        ).fetchone()
        # A restored or damaged row cannot look closed because just one cell is non-null.
        for opened, closed, receipt, proceed in db.execute(
                "SELECT possible_upper, completed_upper, receipt, proceed FROM intents"):
            require((closed is None and receipt is None and proceed is None)
                    or (type(opened) is int and type(closed) is int and closed >= opened
                        and _gov_od_digest(receipt) and type(proceed) is int and proceed in (0, 1)),
                    "R02_INTENT_RECEIPT_INCONSISTENT_HOLD")
        return {"kind": "EVENTRADAR_R02_LOCAL_PREFLIGHT_EVIDENCE_V1",
                "result": "HOLD", "pilot": "NOT_ACTIVE", "production_authority": False,
                "ledger_revision_sha256": revision, "history_sha256": expected_history_pin,
                "intent_count": total, "pending_count": pending,
                "next_requirement": ("PENDING_DISPOSITION_REQUIRED" if pending else
                                     "SAME_SESSION_DEVICE_UTC_HISTORY_AND_CUSTODY_REQUIRED")}
    finally:
        db.execute("ROLLBACK")


def review_mobile_r02_preclaim_copy(ledger_copy, expected_blob_sha256, expected_ledger_id,
                                  expected_history_pin):
    """Observe only an already retained closed copy; never attest the live mobile ledger."""
    import tempfile

    report = {"kind": "EVENTRADAR_R02_LOCAL_PREFLIGHT_EVIDENCE_V1", "result": "HOLD",
              "pilot": "NOT_ACTIVE", "production_authority": False, "native_get": 0,
              "source_claims": 0, "published_delta": 0, "evidence_rejected": True}
    if not all(_gov_od_digest(pin) for pin in (expected_blob_sha256, expected_ledger_id,
                                               expected_history_pin)):
        return {**report, "next_requirement": "R02_VALID_RETAINED_COPY_PINS_REQUIRED"}
    ledger_copy = Path(ledger_copy).absolute()
    sidecars = [ledger_copy.with_name(ledger_copy.name + suffix)
                for suffix in ("-wal", "-shm", "-journal")]
    if any(os.path.lexists(path) for path in sidecars):
        return {**report, "next_requirement": "R02_CLOSED_COPY_WITHOUT_SIDECARS_REQUIRED"}
    try:
        ledger_bytes = _mobile_export_bytes(ledger_copy)
    except (OSError, ValueError, RuntimeError):
        return {**report, "next_requirement": "R02_READABLE_PRIVATE_CLOSED_COPY_REQUIRED"}
    if any(os.path.lexists(path) for path in sidecars):
        return {**report, "next_requirement": "R02_CLOSED_COPY_WITHOUT_SIDECARS_REQUIRED"}
    if _mobile_export_sha(ledger_bytes) != expected_blob_sha256:
        return {**report, "next_requirement": "R02_RETAINED_COPY_DIGEST_MISMATCH"}
    try:
        # Stage only the verified evidence image, never open its original path with SQLite.
        with tempfile.TemporaryDirectory(prefix="er-r02-preclaim-") as work:
            staged = Path(work).resolve() / "ledger.db"
            with os.fdopen(os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
                stream.write(ledger_bytes)
            with contextlib.closing(sqlite3.connect(staged.as_uri() + "?mode=ro&immutable=1",
                                                    uri=True, timeout=0)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA query_only=ON")
                snapshot = read_mobile_r02_preclaim_snapshot(db, expected_ledger_id,
                                                               expected_history_pin)
    except (OSError, sqlite3.Error, ValueError, TypeError, RuntimeError):
        return {**report, "next_requirement": "R02_RECHECK_LEDGER_SCHEMA_ID_HISTORY_OR_RECEIPTS"}
    return {**report, **snapshot, "evidence_rejected": False,
            "retained_copy_sha256": expected_blob_sha256}


def _mobile_device_proof(pending, evidence, expected_key_sha256):
    """Verify possession of a pinned P-256 key, not Android key attestation."""
    _gov_od_require(type(evidence) is dict and set(evidence)=={"public_der","signature"},
                    "OD_MOBILE_DEVICE_PROOF_HOLD")
    public_der, signature = evidence["public_der"], evidence["signature"]
    prefix=bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d03010703420004")
    _gov_od_require(_gov_od_digest(expected_key_sha256) and isinstance(public_der,bytes)
        and len(public_der)==91 and public_der.startswith(prefix)
        and hashlib.sha256(public_der).hexdigest()==expected_key_sha256,
        "OD_MOBILE_DEVICE_KEY_HOLD")
    _gov_od_require(isinstance(signature,str) and 12<=len(signature)<=96,
                    "OD_MOBILE_DEVICE_PROOF_HOLD")
    try:
        sig=base64.b64decode(signature,validate=True)
    except ValueError as exc:
        raise ValueError("OD_MOBILE_DEVICE_PROOF_HOLD") from exc
    _gov_od_require(base64.b64encode(sig).decode()==signature,
                    "OD_MOBILE_DEVICE_PROOF_HOLD")
    return _gov_od_verify_openssl(_gov_od_attestation_bytes("MOBILE_DEVICE",pending),
                                  sig,public_der,p256=True)


def mobile_pending_device_statement_rehearsal(challenge, clock_proof_sha256):
    return {"kind":"EVENTRADAR_V3_MOBILE_DEVICE_POSSESSION_REHEARSAL",
            "ledger_revision_sha256":challenge["ledger_revision_sha256"],
            "challenge_sha256":challenge["nonce_sha256"],"clock_proof_sha256":clock_proof_sha256}


def mobile_pending_clock_challenge_rehearsal(*, ledger, plan, seq, verifier_nonce, device_key_sha256, detail_id=None):
    """Build an offline challenge for this private writer/session/route/revision.

    The nonce is an independently generated fixture; this function is not a
    nonce authority, a device attestation, or a transport admission API.
    """
    _gov_od_require(type(ledger) is GovOpenDataLedger and type(plan) is FirstCapturePlan
                    and type(seq) is int and _gov_od_digest(verifier_nonce)
                    and _gov_od_digest(device_key_sha256),
                    "OD_MOBILE_CHALLENGE_HOLD")
    revision,_ = _mobile_rehearsal_revision(ledger._db,ledger.ledger_id,ledger._history_pin)
    return {"activation_id":ledger._activation.receipt_hash(),"ledger_revision_sha256":revision,
            "nonce_sha256":_gov_od_hash(["EVENTRADAR_V3_MOBILE_REHEARSAL_CHALLENGE",
                                        verifier_nonce,device_key_sha256,ledger._session,revision,
                                        plan.identity_hash(),seq,detail_id])}


def _mobile_boottime_ns():
    # Android elapsed realtime includes suspend, unlike CLOCK_MONOTONIC.
    # Missing kernel/Python support is a HOLD, not a change of clock domain.
    try:
        instant = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    except (AttributeError, OSError, ValueError) as exc:
        raise ValueError("OD_MOBILE_ELAPSED_CLOCK_UNAVAILABLE_HOLD") from exc
    _gov_od_require(type(instant) is int and 0 <= instant < 2**63,
                    "OD_MOBILE_ELAPSED_CLOCK_UNAVAILABLE_HOLD")
    return instant


class _MobileElapsedClockAttempt:
    """Process-local single-use rehearsal state; never a transferable capability."""

    def __init__(self, binding, sent):
        from threading import Lock
        self.binding = binding
        self.sent = sent
        self.owner_pid = os.getpid()
        self.random = secrets.token_hex(32)
        self._used = False
        self._lock = Lock()

    def challenge(self, binding):
        key_set = ("activation_id", "ledger_revision_sha256", "nonce_sha256")
        _gov_od_require(tuple(binding[k] for k in key_set) == self.binding,
                        "OD_MOBILE_ELAPSED_BINDING_HOLD")
        return {**binding, "nonce_sha256": _gov_od_hash([
            "EVENTRADAR_V3_MOBILE_BOOTTIME_REHEARSAL_V1", binding["nonce_sha256"], self.random])}

    def consume(self):
        # Do not touch a copied process's lock, which may have been held at fork.
        _gov_od_require(os.getpid() == self.owner_pid, "OD_MOBILE_ELAPSED_PROCESS_HOLD")
        with self._lock:
            _gov_od_require(not self._used, "OD_MOBILE_ELAPSED_ATTEMPT_SPENT_HOLD")
            self._used = True
        return _mobile_boottime_ns()


def start_mobile_elapsed_clock_rehearsal(*, ledger, plan, seq, verifier_nonce, device_key_sha256, detail_id=None):
    """Capture same-boot elapsed time before returning a fresh offline challenge.

    This does not contact an authority, validate Android identity, or enable
    capture. Finish through prepare_mobile_pending_rehearsal with this attempt.
    """
    binding = mobile_pending_clock_challenge_rehearsal(ledger=ledger,plan=plan,seq=seq,
                      verifier_nonce=verifier_nonce,device_key_sha256=device_key_sha256,detail_id=detail_id)
    attempt = _MobileElapsedClockAttempt(tuple(binding[k] for k in
        ("activation_id", "ledger_revision_sha256", "nonce_sha256")), _mobile_boottime_ns())
    return attempt, attempt.challenge(binding)


def prepare_mobile_pending_rehearsal(*, ledger, plan, seq, verifier_nonce,
        clock_evidence, clock_authority_sha256, device_key_sha256, device_evidence, detail_id=None,
        elapsed_attempt=None):
    """Use the existing signed-clock contract to reserve one offline PENDING.

    Without a local attempt the legacy serialized timing path remains fixture
    rehearsal only. Neither mode returns a transport, raw URL or capability.
    """
    local_elapsed = elapsed_attempt is not None
    expected_fields = {"envelope", "signature", "clock_public_der"}
    if local_elapsed:
        _gov_od_require(type(elapsed_attempt) is _MobileElapsedClockAttempt,
                        "OD_MOBILE_ELAPSED_ATTEMPT_HOLD")
        received = elapsed_attempt.consume()
    else:
        expected_fields.update(("sent_mono_ns", "received_mono_ns", "current_mono_ns"))
    challenge = mobile_pending_clock_challenge_rehearsal(ledger=ledger,plan=plan,seq=seq,
                         verifier_nonce=verifier_nonce,device_key_sha256=device_key_sha256,detail_id=detail_id)
    _gov_od_require(type(clock_evidence) is dict and set(clock_evidence)==expected_fields
                    and type(clock_evidence["envelope"]) is dict, "OD_MOBILE_CLOCK_EVIDENCE_HOLD")
    clock_evidence = {**clock_evidence,"envelope":dict(clock_evidence["envelope"])}
    if local_elapsed:
        challenge = elapsed_attempt.challenge(challenge)
        clock_evidence.update(sent_mono_ns=elapsed_attempt.sent, received_mono_ns=received,
                              current_mono_ns=received)
    _,clock_pin = verify_government_open_data_clock_envelope(**clock_evidence,**challenge,
                    authority_sha256=clock_authority_sha256,purpose="PENDING_SOURCE_STAGE")
    _gov_od_require(device_key_sha256!=clock_authority_sha256,"OD_MOBILE_DEVICE_KEY_HOLD")
    device_proof = _mobile_device_proof(
        mobile_pending_device_statement_rehearsal(challenge,clock_pin),device_evidence,device_key_sha256)
    # Verification consumes monotonic time. Use projected bounds at the later
    # instant, not the time sampled before checking device possession.
    now = _mobile_boottime_ns() if local_elapsed else time.monotonic_ns()
    _gov_od_require(now>=clock_evidence["current_mono_ns"],"OD_UTC_MONOTONIC_HOLD")
    clock = _gov_od_clock_bounds(clock_evidence["envelope"],clock_evidence["sent_mono_ns"],
                                 clock_evidence["received_mono_ns"],now)
    ledger.claim_pending(plan=plan,seq=seq,clock=clock,detail_id=detail_id,
                         expected_revision=challenge["ledger_revision_sha256"])
    revision,row = _mobile_rehearsal_revision(ledger._db,ledger.ledger_id,ledger._history_pin)
    _gov_od_require(row is not None and row[10] is None and row[1:5]==(
                    plan.dataset,seq,plan.identity_hash(),ledger._session),
                    "OD_MOBILE_PEND_READBACK_HOLD")
    return {"kind":"EVENTRADAR_V3_MOBILE_PEND_REHEARSAL","ledger_id":ledger.ledger_id,
            "history_sha256":ledger._history_pin,"serial":row[0],
            "previous_revision_sha256":challenge["ledger_revision_sha256"],
            "pending_revision_sha256":revision,"pending_sha256":_gov_od_hash(row),
            "challenge_sha256":challenge["nonce_sha256"],"clock_proof_sha256":clock_pin,
            "clock_authority_sha256":clock_authority_sha256,
            "device_key_sha256":device_key_sha256,"device_proof_sha256":device_proof}


def verify_mobile_pending_readback_rehearsal(*, ledger_path, pending, witness,
        signature, verifier_public_der, verifier_authority_sha256, expected_latest_witness_sha256,
        expected_previous_witness_sha256, expected_history_sha256, expected_ledger_id,
        device_evidence, expected_device_key_sha256, include_custody_handoff=False):
    """Independent process reads the committed SQLite state and checks latest pin.

    Pins must be independently supplied in any eventual authority. Software
    fixture verification proves neither Android key custody nor UTC provisioning.
    The optional handoff is an output-only rehearsal record for separate custody;
    it is never accepted as proof or used to release a recovery HOLD.
    """
    _gov_od_require(type(include_custody_handoff) is bool, "OD_MOBILE_PEND_READBACK_HOLD")
    _gov_od_require(type(pending) is dict and set(pending)=={
        "kind","ledger_id","history_sha256","serial","previous_revision_sha256",
        "pending_revision_sha256","pending_sha256","challenge_sha256","clock_proof_sha256",
        "clock_authority_sha256","device_key_sha256","device_proof_sha256"} and pending["kind"]=="EVENTRADAR_V3_MOBILE_PEND_REHEARSAL"
        and type(pending["serial"]) is int and pending["serial"]>0
        and all(_gov_od_digest(v) for k,v in pending.items() if k not in ("kind","serial"))
        and pending["history_sha256"]==expected_history_sha256
        and pending["ledger_id"]==expected_ledger_id,"OD_MOBILE_PEND_READBACK_HOLD")
    _gov_od_require(isinstance(verifier_public_der,bytes)
        and hashlib.sha256(verifier_public_der).hexdigest()==verifier_authority_sha256
        and _gov_od_digest(expected_device_key_sha256)
        and len({verifier_authority_sha256,pending["clock_authority_sha256"],
                 expected_device_key_sha256})==3
        and pending["device_key_sha256"]==expected_device_key_sha256
        and _gov_od_digest(expected_latest_witness_sha256)
        and _gov_od_digest(expected_previous_witness_sha256),"OD_MOBILE_WITNESS_AUTHORITY_HOLD")
    expected = {"kind":"EVENTRADAR_V3_MOBILE_WITNESS_REHEARSAL","serial":pending["serial"],
                "pending_projection_sha256":_gov_od_hash(pending),
                "previous_witness_sha256":expected_previous_witness_sha256}
    _gov_od_require(type(witness) is dict and witness==expected,"OD_MOBILE_WITNESS_BINDING_HOLD")
    proof = _gov_od_verify_detached_ed25519("MOBILE_PEND_READBACK",witness,signature,verifier_public_der)
    _gov_od_require(proof==expected_latest_witness_sha256,"OD_MOBILE_WITNESS_NOT_LATEST_HOLD")
    statement = mobile_pending_device_statement_rehearsal(
        {"ledger_revision_sha256":pending["previous_revision_sha256"],
         "nonce_sha256":pending["challenge_sha256"]},pending["clock_proof_sha256"])
    _gov_od_require(_mobile_device_proof(statement,device_evidence,expected_device_key_sha256)
        ==pending["device_proof_sha256"],"OD_MOBILE_DEVICE_PROOF_HOLD")
    path=Path(ledger_path).absolute()
    _gov_od_require(path.name=="od-ledger.db" and path.resolve(strict=True)==path,
                    "OD_MOBILE_READBACK_PATH_HOLD")
    for suffix in ("","-wal","-shm","-journal"):
        GovOpenDataLedger._validate_file(path.with_name(path.name+suffix))
    with contextlib.closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=0)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        _gov_od_require(db.execute("PRAGMA quick_check").fetchone()==("ok",),"OD_MOBILE_READBACK_INTEGRITY_HOLD")
        revision,row = _mobile_rehearsal_revision(db,expected_ledger_id,expected_history_sha256)
        pending_row_sha256 = _gov_od_hash(row) if row is not None else None
        _gov_od_require(row is not None and row[10] is None and row[0]==pending["serial"]
            and pending_row_sha256==pending["pending_sha256"]
            and revision==pending["pending_revision_sha256"],"OD_MOBILE_PEND_READBACK_HOLD")
    report = {"decision":"MOBILE_PEND_WITNESS_REHEARSAL_ONLY","pilot_active":False,
              "production_authority":False,"native_get":0,"source_claims":0,
              "published_delta":0,"release_state":HOLD}
    if include_custody_handoff:
        report["custody_handoff"] = {
            "kind":"EVENTRADAR_V3_MOBILE_CUSTODY_HANDOFF_REHEARSAL_V1",
            "serial":row[0],
            "revision_sha256":revision,
            "history_sha256":expected_history_sha256,
            "pending_sha256":pending_row_sha256,
            "witness_sha256":proof,
            "previous_witness_sha256":expected_previous_witness_sha256,
        }
    return report


def _government_activation_rehearsal_file(path):
    packet=_ce_json(_tourism_read(path,65536))
    keys={"activation","readback","activation_signature","readback_signature",
          "activator_public_der","verifier_public_der","trust_pins","clock"}
    if not isinstance(packet,dict) or set(packet)!=keys or not isinstance(packet["clock"],dict):
        raise ValueError("OD_ACTIVATION_REHEARSAL_PACKET_HOLD")
    for k in ("activator_public_der","verifier_public_der"):
        packet[k]=_gov_od_decode_public_der(packet[k])
    clock=packet["clock"]
    proof=None
    if set(clock)=={"lower","upper"}:
        # Prior rehearsal packets remain readable but do not demonstrate a
        # signed UTC authority even when their activation signatures pass.
        packet["clock"]=TrustedClockBounds(**clock)
    elif set(clock)=={"envelope","signature","clock_public_der","nonce_sha256",
                      "sent_mono_ns","received_mono_ns","current_mono_ns"}:
        pins=packet["trust_pins"]
        _gov_od_require(isinstance(pins,dict) and {"clock_authority_sha256","activation_id",
                 "ledger_revision_sha256","activator_key_sha256","verifier_key_sha256"}<=set(pins)
                 and pins["clock_authority_sha256"] not in (pins["activator_key_sha256"],
                                                          pins["verifier_key_sha256"]),
                 "OD_UTC_CLOCK_AUTHORITY_HOLD")
        clock["clock_public_der"]=_gov_od_decode_public_der(clock["clock_public_der"])
        packet["clock"],proof=verify_government_open_data_clock_envelope(**clock,
                authority_sha256=pins["clock_authority_sha256"],activation_id=pins["activation_id"],
                ledger_revision_sha256=pins["ledger_revision_sha256"],purpose="PILOT_READBACK")
    else:
        raise ValueError("OD_ACTIVATION_REHEARSAL_PACKET_HOLD")
    result=verify_government_open_data_activation_rehearsal(**packet)
    return {**result,"clock_mode":"SIGNED_CHALLENGE_REHEARSAL" if proof else "UNSIGNED_REHEARSAL",
            "clock_attestation_sha256":proof}


def reconcile_mobile_lab_backup(root, prior_manifest_sha256, challenge):
    """Cross-check a known v1 synthetic mobile snapshot without restoring or authorizing it.

    The caller must independently retain the manifest hash from before failure.
    Any copy of the same pinned snapshot can match; this is not host identity,
    rollback protection for subsequent writes, clock validation or a lease.
    """
    import tempfile
    import fcntl
    from contextlib import ExitStack, closing

    require = _gov_od_require
    require(_gov_od_digest(prior_manifest_sha256) and _gov_od_digest(challenge),
            "MOBILE_EXTERNAL_PIN_OR_CHALLENGE_HOLD")
    root = Path(root).absolute()
    require(root.name == ".eventradar-v3-lab", "MOBILE_LAB_ROOT_NAME_HOLD")
    scope_name = "V3_G01_SYNTHETIC_LAB"
    activation = PilotActivation(1_800_000_000, 1_800_000_000+90*86400,
                                 "a"*64, "b"*64, "c"*64)
    plan = FirstCapturePlan("lab:1", "e"*64, "https://fixture.example.gov.tw/list")
    stage, url = plan.stages()[0]

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def private(p, directory=False):
        st = p.lstat()
        require(p.resolve(strict=True) == p and st.st_uid == os.getuid(),
                "MOBILE_PRIVATE_PATH_HOLD")
        if directory:
            require(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700,
                    "MOBILE_PRIVATE_DIRECTORY_HOLD")
        else:
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and not st.st_mode&0o077,
                    "MOBILE_PRIVATE_FILE_HOLD")
        return st

    def material(p, cap=1 << 20):
        st = private(p)
        with os.fdopen(os.open(p, os.O_RDONLY|os.O_NOFOLLOW), "rb") as f:
            fst = os.fstat(f.fileno())
            require((st.st_dev, st.st_ino)==(fst.st_dev, fst.st_ino), "MOBILE_FILE_CHANGED_HOLD")
            raw = f.read(cap+1)
        require(len(raw)<=cap, "MOBILE_FILE_LIMIT_HOLD")
        return raw

    def inspect(p):
        with closing(sqlite3.connect(p.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            require(db.execute("PRAGMA quick_check").fetchall()==[("ok",)] and
                    db.execute("PRAGMA user_version").fetchone()==(2,) and
                    db.execute("PRAGMA journal_mode").fetchone()==("wal",), "MOBILE_SQLITE_INTEGRITY_HOLD")
            meta = db.execute("SELECT singleton,ledger_id,activation_pin,root_pin FROM meta LIMIT 2").fetchall()
            rows = db.execute("SELECT serial,dataset,seq,manifest_pin,session,role,host,url,possible_upper,min_gap,"
                              "completed_upper,receipt,proceed,selected_id_sha256,retry_after_upper "
                              "FROM intents ORDER BY serial LIMIT 2").fetchall()
        require(len(meta)==1 and len(rows)==1, "MOBILE_EXACT_ONE_PENDING_HOLD")
        m,r = meta[0],rows[0]
        require(m[0]==1 and all(_gov_od_digest(x) for x in m[1:]) and
                r[:4]==(1,plan.dataset,0,plan.identity_hash()) and _gov_od_digest(r[4]) and
                r[5:10]==(stage,urlsplit(url).hostname,url,activation.effective_at,10) and
                r[10:]==(None,)*5, "MOBILE_EXPECTED_SYNTHETIC_PENDING_HOLD")
        return m,r

    private(root, directory=True)
    ledger, backup = root/"ledger", root/"backup"
    footprint = private(ledger, directory=True)
    private(backup, directory=True)
    with ExitStack() as s:
        for lock in (root/".lab.lock", ledger/".od-ledger.lock"):
            private(lock)
            f = s.enter_context(os.fdopen(os.open(lock, os.O_RDONLY|os.O_NOFOLLOW), "rb"))
            fcntl.flock(f, fcntl.LOCK_EX|fcntl.LOCK_NB)
        scope = json.loads(material(root/"scope.json", 8192))
        require(scope.get("scope")==scope_name and scope.get("pilot")=="NOT_ACTIVE" and
                scope.get("authority")=="HOLD" and scope.get("source_gets")==0, "MOBILE_SYNTHETIC_SCOPE_HOLD")
        raw = material(backup/"manifest.json", 8192)
        require(digest(raw)==prior_manifest_sha256, "MOBILE_PRIOR_EXTERNAL_PIN_MISMATCH_HOLD")
        m = json.loads(raw)
        require(set(m)=={"scope","catalog_sha256","ledger_sha256"} and m["scope"]==scope_name,
                "MOBILE_BACKUP_SCOPE_HOLD")
        body = material(backup/"ledger.db")
        require(digest(body)==m["ledger_sha256"] and digest(material(backup/"catalog.db"))==m["catalog_sha256"],
                "MOBILE_BACKUP_MEMBER_DIGEST_HOLD")
        with tempfile.TemporaryDirectory(prefix="er-v3-reconcile-") as work:
            tmp = Path(work).resolve()
            pinned = tmp/"backup.db"
            pinned.write_bytes(body)
            for suffix in ("","-wal","-journal"):
                src = ledger/("od-ledger.db"+suffix)
                if not suffix or src.exists() or src.is_symlink():
                    (tmp/src.name).write_bytes(material(src))
            before,current = inspect(pinned),inspect(tmp/"od-ledger.db")
        require(before==current, "MOBILE_LIVE_DIFFERS_FROM_PINNED_BACKUP_HOLD")
        meta = current[0]
        require(meta[1]==material(root/"ledger_id", 256).decode().strip() and
                meta[2]==activation.receipt_hash(), "MOBILE_LEDGER_OR_ACTIVATION_ID_HOLD")
    return {"decision":"EVIDENCE_RECONCILED_ONLY","pending_rows":1,"scope":scope_name,
            "prior_manifest_sha256":prior_manifest_sha256,"report_challenge":challenge,
            "directory_pin_matches":meta[3]==_gov_od_hash([footprint.st_dev,footprint.st_ino,footprint.st_uid]),
            "device_identity_proven":False,"capture_authority":False,"pilot_active":False,"native_get":0,
            "published_delta":0,"release_state":HOLD}


def _review_mobile_readiness_signed_packet(lab_root, packet_path, packet_sha256, ledger_path, challenge):
    """Verify a distinct, closed V3 proof copy. Never open its original SQLite file."""
    import tempfile

    require = _gov_od_require
    require(_gov_od_digest(packet_sha256), "MOBILE_READINESS_PACKET_PIN_HOLD")
    packet_path, ledger_path = Path(packet_path).absolute(), Path(ledger_path).absolute()
    require(all(not (p == lab_root or lab_root in p.parents) for p in (packet_path, ledger_path)),
            "MOBILE_READINESS_SEPARATE_EVIDENCE_HOLD")
    raw = _mobile_export_bytes(packet_path, 64 * 1024)
    require(_mobile_export_sha(raw)==packet_sha256, "MOBILE_READINESS_PACKET_PIN_HOLD")
    packet = _ce_json(raw)
    require(type(packet) is dict and set(packet)=={
        "kind", "report_challenge", "ledger_blob_sha256", "clock", "readback"
    } and packet["kind"]=="EVENTRADAR_V3_MOBILE_OPERATOR_EVIDENCE_V1"
        and packet["report_challenge"]==challenge and _gov_od_digest(packet["ledger_blob_sha256"]),
        "MOBILE_READINESS_PACKET_BINDING_HOLD")
    require(all(not os.path.lexists(ledger_path.with_name(ledger_path.name+suffix))
                for suffix in ("-wal", "-shm", "-journal")), "MOBILE_READINESS_CLOSED_COPY_REQUIRED")
    ledger_bytes = _mobile_export_bytes(ledger_path)
    require(_mobile_export_sha(ledger_bytes)==packet["ledger_blob_sha256"],
            "MOBILE_READINESS_LEDGER_PIN_HOLD")
    readback, clock = packet["readback"], packet["clock"]
    require(type(readback) is dict and set(readback)=={
        "pending", "witness", "signature", "verifier_public_der", "verifier_authority_sha256",
        "expected_latest_witness_sha256", "expected_previous_witness_sha256", "expected_history_sha256",
        "expected_ledger_id", "device_evidence", "expected_device_key_sha256"
    } and type(clock) is dict and set(clock)=={
        "envelope", "signature", "clock_public_der", "sent_mono_ns", "received_mono_ns", "current_mono_ns"
    }, "MOBILE_READINESS_PACKET_BINDING_HOLD")
    pending, device = readback["pending"], readback["device_evidence"]
    require(type(pending) is dict and {"clock_authority_sha256", "clock_proof_sha256",
            "previous_revision_sha256", "challenge_sha256"} <= set(pending)
            and type(device) is dict and set(device)=={"public_der", "signature"}
            and type(device["public_der"]) is str and len(device["public_der"])==124,
            "MOBILE_READINESS_PACKET_BINDING_HOLD")
    device_der = base64.b64decode(device["public_der"], validate=True)
    require(base64.b64encode(device_der).decode("ascii")==device["public_der"],
            "MOBILE_READINESS_PACKET_BINDING_HOLD")
    readback = {**readback, "verifier_public_der": _gov_od_decode_public_der(readback["verifier_public_der"]),
                "device_evidence": {**device, "public_der": device_der}}
    clock = {**clock, "clock_public_der": _gov_od_decode_public_der(clock["clock_public_der"])}
    with tempfile.TemporaryDirectory(prefix="er-mobile-operator-read-") as tmp:
        staged = Path(tmp).resolve()/"od-ledger.db"
        with os.fdopen(os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(ledger_bytes)
        with contextlib.closing(sqlite3.connect(staged.as_uri()+"?mode=ro", uri=True, timeout=0)) as db:
            db.execute("PRAGMA query_only=ON")
            meta = db.execute("SELECT activation_pin FROM meta WHERE singleton=1").fetchone()
        require(meta is not None, "MOBILE_READINESS_LEDGER_PIN_HOLD")
        _, clock_proof = verify_government_open_data_clock_envelope(**clock,
            authority_sha256=pending["clock_authority_sha256"], activation_id=meta[0],
            ledger_revision_sha256=pending["previous_revision_sha256"],
            purpose="PENDING_SOURCE_STAGE", nonce_sha256=pending["challenge_sha256"])
        require(clock_proof==pending["clock_proof_sha256"], "MOBILE_READINESS_CLOCK_BINDING_HOLD")
        verify_mobile_pending_readback_rehearsal(ledger_path=staged, **readback)


def review_mobile_operator_readiness(lab_root, manifest_pin, challenge, *,
                                     packet_path=None, packet_sha256=None, sealed_ledger=None):
    """Redacted operator report. A complement to the lab, not an authority or a migration."""
    report = {
        "kind": "EVENTRADAR_V3_MOBILE_OPERATOR_READINESS_V1",
        "lab_backup_and_pending_reconciled": False, "lab_directory_pin_matches": None,
        "signed_clock_device_witness_and_v3_readback_checked": False,
        "verified_scope": "OFFLINE_REHEARSAL_ONLY", "next_requirement": None,
        "evidence_rejected": False, "production_authority": False, "pilot_active": False,
        "device_identity_proven": False, "production_history_migrated": False,
        "production_latest_witness_verified": False, "production_utc_verified": False,
        "native_get": 0, "source_claims": 0, "published_delta": 0, "release_state": HOLD,
    }
    if not _gov_od_digest(manifest_pin) or not _gov_od_digest(challenge):
        return {**report, "evidence_rejected": True,
                "next_requirement": "INDEPENDENT_LAB_BACKUP_PIN_AND_CHALLENGE"}
    try:
        lab_root = Path(lab_root).absolute()
        lab = reconcile_mobile_lab_backup(lab_root, manifest_pin, challenge)
    except (ValueError, OSError, sqlite3.Error, TypeError, AttributeError, RuntimeError):
        return {**report, "evidence_rejected": True, "next_requirement": "VERIFY_EXISTING_LAB_AND_PINNED_BACKUP"}
    report.update(lab_backup_and_pending_reconciled=True, lab_directory_pin_matches=lab["directory_pin_matches"])
    if packet_path is None and packet_sha256 is None and sealed_ledger is None:
        return {**report, "next_requirement": "SEPARATE_PINNED_V3_REHEARSAL_EVIDENCE"}
    try:
        _review_mobile_readiness_signed_packet(lab_root, packet_path, packet_sha256, sealed_ledger, challenge)
    except (ValueError, OSError, sqlite3.Error, TypeError, AttributeError, RuntimeError) as exc:
        next_step = ("SUPPORTED_OFFLINE_SIGNATURE_VERIFIER" if
                     str(exc)=="OD_ATTESTATION_VERIFIER_UNAVAILABLE_HOLD"
                     else "RECHECK_PINNED_V3_CLOCK_DEVICE_WITNESS_AND_LEDGER")
        return {**report, "evidence_rejected": True, "next_requirement": next_step}
    return {**report, "signed_clock_device_witness_and_v3_readback_checked": True,
            "next_requirement": "INDEPENDENT_PHONE_IDENTITY_ATTESTATION"}


_MOBILE_CANDIDATE_CONTROL = ("V3_G02_PINNED_LIST_ONLY_CANDIDATE", "NOT_ACTIVE", "DISABLED")
_MOBILE_CANDIDATE_DB_VERSION = 202
_MOBILE_CANDIDATE_SELECTION_DB_VERSION = 203
_MOBILE_CANDIDATE_SELECTION_SCHEMA = (
    "CREATE TABLE candidate_selection(singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
    "catalog_head_sha256 TEXT NOT NULL REFERENCES snapshot, selected_sha256 TEXT NOT NULL REFERENCES snapshot, "
    "mode TEXT NOT NULL, generation INTEGER NOT NULL, selection_sha256 TEXT NOT NULL)"
)
_MOBILE_CANDIDATE_APPLICATION_ID = 0x45524332  # ERC2, not the capture Ledger or synthetic lab.
_MOBILE_CANDIDATE_SCHEMA = (
    "CREATE TABLE control(scope TEXT NOT NULL, pilot TEXT NOT NULL, publisher TEXT NOT NULL)",
    "CREATE TABLE snapshot(snapshot_sha256 TEXT PRIMARY KEY, prior_sha256 TEXT REFERENCES snapshot, "
    "payload_sha256 TEXT NOT NULL, payload BLOB NOT NULL, "
    "source_clocks BLOB NOT NULL, status TEXT NOT NULL)",
    "CREATE TABLE snapshot_diff(to_sha256 TEXT PRIMARY KEY REFERENCES snapshot, "
    "from_sha256 TEXT NOT NULL REFERENCES snapshot, change_kind TEXT NOT NULL, change_record BLOB NOT NULL)",
    "CREATE TABLE candidate_head(singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
    "snapshot_sha256 TEXT NOT NULL REFERENCES snapshot)",
)


def _mobile_candidate_catalog_path(path, root, *, create=False):
    require=_gov_od_require
    folder=root/"_isolated_review"/".eventradar-v3-candidate"
    target=_isolated_snapshot_path(path,root,boundary_error="MOBILE_CANDIDATE_PATH_HOLD")
    require(target==folder/"catalog.db" and Path(path).absolute()==target,
            "MOBILE_CANDIDATE_PATH_HOLD")
    if create:
        folder.parent.mkdir(mode=0o700,exist_ok=True)
        folder.mkdir(mode=0o700,exist_ok=True)
    for directory in (folder.parent,folder):
        st=directory.lstat()
        require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,
                "MOBILE_CANDIDATE_PRIVATE_DIRECTORY_HOLD")
    for suffix in ("","-wal","-shm","-journal"):
        GovOpenDataLedger._validate_file(target.with_name(target.name+suffix))
    return target


def _mobile_candidate_require_header(path):
    # Verify this is our own catalog before SQLite can open a misplaced
    # authority database or create sidecars. The bootstrap checkpoints these
    # identity fields to the base file; app/version never change on append.
    with os.fdopen(os.open(path,os.O_RDONLY | os.O_NOFOLLOW),"rb") as stream:
        header=stream.read(100)
    _gov_od_require(len(header)==100 and header[:16]==b"SQLite format 3\x00"
                    and header[18:20]==b"\x02\x02"
                    and int.from_bytes(header[60:64],"big") in
                        (_MOBILE_CANDIDATE_DB_VERSION,_MOBILE_CANDIDATE_SELECTION_DB_VERSION)
                    and int.from_bytes(header[68:72],"big")==_MOBILE_CANDIDATE_APPLICATION_ID,
                    "MOBILE_CANDIDATE_HEADER_HOLD")


class _MobileCandidateBootstrapUncertain(ValueError):
    """The no-clobber install ran, but durable completion could not be reported."""

    def __init__(self, expected_revision):
        super().__init__("MOBILE_CANDIDATE_BOOTSTRAP_COMMIT_UNCERTAIN_READBACK_REQUIRED")
        self.expected_revision=expected_revision


class _MobileCandidateAppendUncertain(ValueError):
    """An existing V202 catalog append reached COMMIT, without confirmed completion."""

    def __init__(self, expected_revision):
        super().__init__("MOBILE_CANDIDATE_IMPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED")
        self.expected_revision=expected_revision


@contextlib.contextmanager
def _mobile_candidate_private_target(target, expected, *, bootstrap_revision):
    if expected is not None:
        _mobile_candidate_require_header(target)
        yield target
        return
    import tempfile
    _gov_od_require(not any(os.path.lexists(target.with_name(target.name+ext))
                            for ext in ("","-wal","-shm","-journal")),
                    "MOBILE_CANDIDATE_PRIOR_PIN_HOLD")
    fd,name=tempfile.mkstemp(prefix=".candidate-catalog-",dir=target.parent)
    os.close(fd)
    stage=Path(name)
    installed=False
    try:
        yield stage
        _mobile_candidate_require_header(stage)
        _gov_od_require(not any(os.path.lexists(stage.with_name(stage.name+ext))
                                for ext in ("-wal","-shm","-journal")),
                        "MOBILE_CANDIDATE_CHECKPOINT_HOLD")
        with os.fdopen(os.open(stage,os.O_RDONLY | os.O_NOFOLLOW),"rb") as stream:
            os.fsync(stream.fileno())
        # No-clobber install. If final already exists, leave it unchanged.
        os.link(stage,target,follow_symlinks=False)
        installed=True
        stage.unlink()
        # Commit the newly created file and both private directory entries.
        for directory in (target.parent,target.parent.parent,target.parent.parent.parent):
            _tainex_sync_directory(directory)
    except (OSError,ValueError) as exc:
        # Directory sync wraps an underlying syscall error in a HOLD. Once
        # linked, that still needs the exact readback pin, not a blind retry.
        wrapped_sync_hold=str(exc) in {"TAINEX_DIRECTORY_FSYNC_HOLD",
                                       "TAINEX_DIRECTORY_FSYNC_UNSUPPORTED_HOLD"}
        if installed and (isinstance(exc,OSError) or wrapped_sync_hold):
            # Never delete or replace the final link after the commit boundary.
            raise _MobileCandidateBootstrapUncertain(bootstrap_revision) from exc
        raise
    finally:
        try:
            for ext in ("","-wal","-shm","-journal"):
                stage.with_name(stage.name+ext).unlink(missing_ok=True)
        except OSError as exc:
            if installed:
                raise _MobileCandidateBootstrapUncertain(bootstrap_revision) from exc
            raise


def _mobile_candidate_validated_board(raw, board_sha):
    """Validate catalog counters against the existing candidate board contract."""
    board,_,_,member_count=_open_data_review_preview_components(raw,board_sha)
    coverage,inputs,cards=board.get("coverage"),board.get("inputs"),board["cards"]
    keys={"sources","input_rows","expired_rows","display_cards",
          "possible_duplicate_groups","retained_source_rows"}
    hold="MOBILE_CANDIDATE_COVERAGE_HOLD"
    _gov_od_require(type(coverage) is dict and coverage.keys()==keys
                    and all(type(n) is int and 0<=n<=_CE_MAX_ROWS for n in coverage.values())
                    and type(inputs) is list and 1<=len(inputs)<=len(_od_board_catalogues()),hold)
    _gov_od_require(coverage["sources"]==len(inputs)<=coverage["input_rows"]
                    and coverage["input_rows"]==member_count+coverage["expired_rows"]
                    and coverage["display_cards"]==len(cards)
                    and coverage["possible_duplicate_groups"]==sum(
                        c["group_decision"]=="POSSIBLE_DUPLICATE_REVIEW" for c in cards)
                    and coverage["retained_source_rows"]==member_count,hold)
    # Root revisions also require the declared-source and member-binding
    # checks otherwise provided by the predecessor diff. A content digest
    # alone is no substitute for source identity and semantic consistency.
    known={source[0] for source in _od_board_catalogues().values()}
    declared=set()
    hold="MOBILE_CANDIDATE_SOURCE_BINDING_HOLD"
    for item in inputs:
        _gov_od_require(type(item) is dict
                        and set(item)=={"source_id","snapshot_sha256","list_sha256"}
                        and type(item["source_id"]) is str and item["source_id"] in known
                        and item["source_id"] not in declared
                        and all(_gov_od_digest(item[key]) for key in ("snapshot_sha256","list_sha256")),hold)
        declared.add(item["source_id"])
    represented={member["source_id"] for card in cards for member in card["members"]}
    _gov_od_require(represented<=declared
                    and len(declared-represented)<=coverage["expired_rows"],hold)
    return board


def _mobile_candidate_clock_bindings(board, clock_raw):
    require=_gov_od_require
    require(type(clock_raw) is bytes and 0<len(clock_raw)<=4096,"MOBILE_CANDIDATE_SOURCE_CLOCK_HOLD")
    clocks=_ce_json(clock_raw)
    inputs={item["source_id"]:item for item in board["inputs"]}
    require(type(clocks) is dict and clocks.keys()==inputs.keys(),"MOBILE_CANDIDATE_SOURCE_CLOCK_HOLD")
    bound={}
    for kind,source in _od_board_catalogues().items():
        source_id=source[0]
        if source_id not in inputs:
            continue
        pair=clocks[source_id]
        observed=evaluated=None
        if kind in (_CE_KIND,_CITY121340_KIND,_MOC6478_KIND):
            require(type(pair) is list and len(pair)==2,"MOBILE_CANDIDATE_SOURCE_CLOCK_HOLD")
            observed,evaluated=(_od_review_clock(value) for value in pair)
            require([observed.isoformat(),evaluated.isoformat()]==pair
                    and timedelta(0)<=evaluated-observed<=timedelta(days=2)
                    and evaluated<=_od_review_clock(board["as_of"]),"MOBILE_CANDIDATE_SOURCE_CLOCK_HOLD")
        else:
            require(pair is None,"MOBILE_CANDIDATE_SOURCE_CLOCK_HOLD")
        item=inputs[source_id]
        bound[source_id]=(observed,evaluated,item["snapshot_sha256"],item["list_sha256"])
    return bound


def _mobile_candidate_source_advances(old_board,old_clocks,new_board,new_clocks):
    before=_mobile_candidate_clock_bindings(old_board,old_clocks)
    after=_mobile_candidate_clock_bindings(new_board,new_clocks)
    for source,(old_seen,old_eval,old_snapshot,old_list) in before.items():
        _gov_od_require(source in after,"MOBILE_CANDIDATE_SOURCE_MISSING_HOLD")
        seen,evaluated,snapshot,list_pin=after[source]
        if old_seen is None:
            # No trusted chronology can be compared for the legacy format.
            # An unchanged pinned snapshot can be reevaluated, never replaced.
            advance=old_snapshot==snapshot
        else:
            advance=(seen is not None and seen>=old_seen and evaluated>=old_eval
                     and (seen>old_seen or list_pin==old_list)
                     and (seen!=old_seen or evaluated!=old_eval or snapshot==old_snapshot))
        _gov_od_require(advance,"MOBILE_CANDIDATE_SOURCE_DOWNSHIFT_HOLD")


def _mobile_candidate_lkg_change(prior_raw, prior_sha, raw, digest):
    difference=diff_open_data_review_boards(prior_raw=prior_raw,prior_sha256=prior_sha,
                                            candidate_raw=raw,candidate_sha256=digest)
    # Absence from a bounded LIST is not cancellation evidence. Apply the
    # same rule before accepting a write or trusting a retained revision.
    _gov_od_require(difference["counts"]["not_observed"]==0,
                    "MOBILE_CANDIDATE_UNOBSERVED_ACTIVE_RETAIN_LKG_HOLD")
    return _mobile_export_json(difference)


def _mobile_candidate_catalog_head(db, expected):
    require=_gov_od_require
    (version,)=db.execute("PRAGMA user_version").fetchone()
    require(version in (_MOBILE_CANDIDATE_DB_VERSION,_MOBILE_CANDIDATE_SELECTION_DB_VERSION)
            and db.execute("PRAGMA application_id").fetchone()==(_MOBILE_CANDIDATE_APPLICATION_ID,)
            and db.execute("PRAGMA journal_mode").fetchone()==("wal",)
            and db.execute("PRAGMA quick_check").fetchone()==("ok",),
            "MOBILE_CANDIDATE_SCHEMA_OR_INTEGRITY_HOLD")
    schema=db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY sql").fetchall()
    definitions=_MOBILE_CANDIDATE_SCHEMA
    if version==_MOBILE_CANDIDATE_SELECTION_DB_VERSION:
        definitions+=(_MOBILE_CANDIDATE_SELECTION_SCHEMA,)
    require(schema==[(sql,) for sql in sorted(definitions)]
            and db.execute("SELECT scope,pilot,publisher FROM control LIMIT 2").fetchall()
                    ==[_MOBILE_CANDIDATE_CONTROL],"MOBILE_CANDIDATE_BINDING_HOLD")
    heads=db.execute("SELECT singleton,snapshot_sha256 FROM candidate_head LIMIT 2").fetchall()
    require(_gov_od_digest(expected) and heads==[(1,expected)],"MOBILE_CANDIDATE_PRIOR_PIN_HOLD")
    found=db.execute("SELECT snapshot_sha256,prior_sha256,payload_sha256,payload,source_clocks,status "
                     "FROM snapshot LIMIT 17").fetchall()
    require(1<=len(found)<=16,"MOBILE_CANDIDATE_REVISION_CAP_HOLD")
    history={row[0]:row[1:] for row in found}
    differences={row[0]:row[1:] for row in db.execute(
        "SELECT to_sha256,from_sha256,change_kind,change_record FROM snapshot_diff LIMIT 17").fetchall()}
    require(len(differences)==len(history)-1,"MOBILE_CANDIDATE_DRIFT_HOLD")
    current=expected
    seen=set()
    while current is not None:
        require(current in history and current not in seen,"MOBILE_CANDIDATE_PRIOR_MISSING_HOLD")
        seen.add(current)
        previous,board_sha,raw,clock_raw,status=history[current]
        require(status=="CANDIDATE_ONLY","MOBILE_CANDIDATE_DRIFT_HOLD")
        board=_mobile_candidate_validated_board(raw,board_sha)
        _mobile_candidate_clock_bindings(board,clock_raw)
        diff=differences.get(current)
        if previous is None:
            require(diff is None,"MOBILE_CANDIDATE_DRIFT_HOLD")
            change=None
        else:
            require(previous in history,"MOBILE_CANDIDATE_PRIOR_MISSING_HOLD")
            older=history[previous]
            older_board=_mobile_candidate_validated_board(older[2],older[1])
            _mobile_candidate_source_advances(older_board,older[3],board,clock_raw)
            change=_mobile_candidate_lkg_change(older[2],older[1],raw,board_sha)
            require(diff==(previous,"LIST_ONLY_REVIEW_DIFF",change),"MOBILE_CANDIDATE_DRIFT_HOLD")
        require(current==_mobile_candidate_revision(previous,board_sha,clock_raw,change),
                "MOBILE_CANDIDATE_REVISION_BINDING_HOLD")
        if current==expected:
            result=board,raw,previous,board_sha,clock_raw,len(history)
        current=previous
    require(seen==history.keys(),"MOBILE_CANDIDATE_DRIFT_HOLD")
    if version==_MOBILE_CANDIDATE_SELECTION_DB_VERSION:
        _mobile_candidate_selection_row(db,expected,result[2])
    return result


def _mobile_candidate_revision(prior, board_sha, clock_raw, change):
    return _gov_od_hash([_MOBILE_CANDIDATE_CONTROL[0],prior,board_sha,_mobile_export_sha(clock_raw),
                        None if change is None else _mobile_export_sha(change)])


def _mobile_candidate_catalog_report(board, revision, prior, digest, action):
    return {"decision":"MOBILE_LIST_ONLY_CANDIDATE_"+action,
            "scope":_MOBILE_CANDIDATE_CONTROL[0],"pilot":"NOT_ACTIVE","publisher":"DISABLED",
            "revision_sha256":revision,"previous_revision_sha256":prior,
            "candidate_sha256":digest,"coverage":board["coverage"],
            "input_authority":"PRESERVED_FILES_UNATTESTED_ACQUISITION","native_get":0,
            "source_claims":0,"independently_accepted_fields":0,"published_delta":0,
            "production_authority":False,"release_state":HOLD}


def _mobile_candidate_city_original_bytes(path, cap):
    folder=path.parent.lstat()
    _gov_od_require(stat.S_ISDIR(folder.st_mode) and folder.st_uid==os.getuid()
                    and stat.S_IMODE(folder.st_mode)==0o700,
                    "MOBILE_CITY_ORIGINAL_PRIVATE_DIRECTORY_HOLD")
    return _mobile_export_bytes(path,cap)


def _mobile_candidate_taipei_snapshot(manifest, manifest_path, target, *, culture_original=False,
                                      retain_city_expired_evidence=False, city_input_quality=None,
                                      moc_original=False):
    """Validate one pinned LIST for the existing private candidate board."""
    _gov_od_require(not moc_original or (not culture_original and city_input_quality is None),
                    "MOBILE_MOC_ORIGINAL_SCOPE_HOLD")
    _gov_od_require(isinstance(manifest,dict) and set(manifest)==
                    {"catalogue","list_file","list_sha256","observed_at","as_of"},
                    "MOBILE_CITY_ORIGINAL_MANIFEST_HOLD")
    name=manifest["list_file"]
    _gov_od_require(isinstance(name,str) and
                    re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}[.]json",name),
                    "MOBILE_CITY_ORIGINAL_FILENAME_HOLD")
    original=manifest_path.parent/name
    _gov_od_require(original not in (manifest_path,target) and
                    not (target.exists() and original.is_file() and target.samefile(original)),
                    "MOBILE_CITY_ORIGINAL_COLLISION_HOLD")
    as_of=_od_review_clock(manifest["as_of"])
    if moc_original:
        parser, cap, options = moc_6478_list_review, _MOC6478_CAP, {}
    else:
        parser = cultureexpress_151940_list_review if culture_original else taipei_city_121340_list_review
        cap = _CE_CAP
        options = {} if culture_original else {"_retain_expired_evidence":retain_city_expired_evidence}
    candidate=parser(raw=_mobile_candidate_city_original_bytes(original,cap),
        catalogue=manifest["catalogue"],list_sha256=manifest["list_sha256"],
        observed_at=_od_review_clock(manifest["observed_at"]),as_of=as_of,**options)
    # For normal active inputs match the standard write_isolated LIST bytes,
    # so either entry can recognize identical input without a new revision.
    snap=(json.dumps(candidate,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode("utf-8")
    _gov_od_require(len(snap)<=_ISOLATED_SNAPSHOT_MAX_BYTES,"MOBILE_CANDIDATE_INPUT_SIZE_HOLD")
    digest=_mobile_export_sha(snap)
    if city_input_quality is not None:
        # These are aggregate counts from this parse, not reconstructible from
        # the filtered board. Never produce a receipt for database-only reads.
        city_input_quality.update(scope="REQUEST_LOCAL_NOT_STORED_AS_RECEIPT",
            source_id="TAIPEI121340",list_sha256=candidate["list_sha256"],source_snapshot_sha256=digest,
            counts={key:candidate["coverage"][key] for key in _CITY121340_COUNT_FIELDS})
    return snap,digest,as_of


def _mobile_candidate_city_original(manifest, manifest_path, target, *, candidate_clocks,
                                    culture_original=False,retain_city_expired_evidence=False,
                                    city_input_quality=None,moc_original=False):
    snap,digest,as_of=_mobile_candidate_taipei_snapshot(
        manifest,manifest_path,target,culture_original=culture_original,
        retain_city_expired_evidence=retain_city_expired_evidence,city_input_quality=city_input_quality,
        moc_original=moc_original)
    return _build_open_data_review_board([(snap,digest)],as_of,candidate_clocks=candidate_clocks)


def _mobile_candidate_taipei_original_pair(manifest, manifest_path, target, *, candidate_clocks):
    """Build both fixed LIST sources before opening a candidate transaction."""
    require=_gov_od_require
    require(type(manifest) is dict and set(manifest)=={"as_of","city121340","culture151940"},
            "MOBILE_TAIPEI_PAIR_MANIFEST_HOLD")
    as_of=_od_review_clock(manifest["as_of"])
    city,culture=manifest["city121340"],manifest["culture151940"]
    require(type(city) is dict and type(culture) is dict,
            "MOBILE_TAIPEI_PAIR_MANIFEST_HOLD")
    require(city.get("list_file")!=culture.get("list_file")
            and city.get("list_sha256")!=culture.get("list_sha256"),
            "MOBILE_TAIPEI_PAIR_REUSED_LIST_HOLD")
    inputs=[]
    for source,is_culture in ((city,False),(culture,True)):
        snap,digest,_=_mobile_candidate_taipei_snapshot(
            source,manifest_path,target,culture_original=is_culture)
        inputs.append((snap,digest))
        require(sum(len(raw) for raw,_ in inputs)<=_ISOLATED_SNAPSHOT_MAX_BYTES,
                "OD_BOARD_TOTAL_BYTES_HOLD")
    return _build_open_data_review_board(inputs,as_of,candidate_clocks=candidate_clocks)


def write_mobile_candidate_catalog(manifest, path, expected, *, city_original_manifest=None,
                                   culture_original=False,taipei_original_pair=False,city_input_quality=None,
                                   moc_original=False):
    """Install a validated BOARD in the review catalog; never open the phone source ledger."""
    # MOC file-only input reuses the same Catalog and LKG transaction.
    _gov_od_require(not moc_original or (city_original_manifest is not None and
                    not culture_original and not taipei_original_pair and city_input_quality is None),
                    "MOBILE_MOC_ORIGINAL_SCOPE_HOLD")
    require=_gov_od_require
    require(expected is None or _gov_od_digest(expected),"MOBILE_CANDIDATE_PRIOR_PIN_HOLD")
    require(not (culture_original and taipei_original_pair)
            and (not (culture_original or taipei_original_pair) or city_original_manifest is not None),
            "MOBILE_CITY_ORIGINAL_MANIFEST_HOLD")
    require(city_input_quality is None or (type(city_input_quality) is dict
            and city_original_manifest is not None and not (culture_original or taipei_original_pair)),
            "MOBILE_CITY_FIELD_QUALITY_SCOPE_HOLD")
    root=Path.cwd()
    target=_mobile_candidate_catalog_path(path,root,create=expected is None)
    clock_data={}
    if city_original_manifest is None:
        result=_read_open_data_review_board_inputs(manifest,target,root,candidate_clocks=clock_data)
    elif taipei_original_pair:
        result=_mobile_candidate_taipei_original_pair(manifest,city_original_manifest,target,
                                                      candidate_clocks=clock_data)
    else:
        result=_mobile_candidate_city_original(manifest,city_original_manifest,target,
                                               candidate_clocks=clock_data,culture_original=culture_original,
                                               retain_city_expired_evidence=expected is not None,
                                               city_input_quality=city_input_quality,moc_original=moc_original)
    clock_raw=_mobile_export_json(clock_data)
    _mobile_candidate_clock_bindings(result,clock_raw)
    raw=_mobile_export_json(result)
    require(len(raw)<=_ISOLATED_SNAPSHOT_MAX_BYTES,"MOBILE_CANDIDATE_INPUT_SIZE_HOLD")
    digest=_mobile_export_sha(raw)
    _mobile_candidate_validated_board(raw,digest)
    uncertainty="MOBILE_CANDIDATE_IMPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED"
    bootstrap_revision=(_mobile_candidate_revision(None,digest,clock_raw,None) if expected is None else None)
    with _mobile_candidate_private_target(target,expected,bootstrap_revision=bootstrap_revision) as database, _mobile_candidate_safe_close(
            sqlite3.connect(database.as_uri()+"?mode=rw",uri=True,timeout=0,isolation_level=None),
            uncertainty) as (db,mark_committed):
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        if expected is None:
            require(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",),
                    "MOBILE_CANDIDATE_WAL_HOLD")
        db.execute("BEGIN IMMEDIATE")
        selection_metadata={}
        try:
            if expected is None:
                require(db.execute("SELECT COUNT(*) FROM sqlite_schema").fetchone()==(0,),
                        "MOBILE_CANDIDATE_BOOTSTRAP_HOLD")
                for sql in _MOBILE_CANDIDATE_SCHEMA:
                    db.execute(sql)
                db.execute(f"PRAGMA user_version={_MOBILE_CANDIDATE_DB_VERSION}")
                db.execute(f"PRAGMA application_id={_MOBILE_CANDIDATE_APPLICATION_ID}")
                db.execute("INSERT INTO control VALUES (?,?,?)",_MOBILE_CANDIDATE_CONTROL)
                revision=bootstrap_revision
                db.execute("INSERT INTO snapshot VALUES (?,NULL,?,?,?,'CANDIDATE_ONLY')",
                           (revision,digest,raw,clock_raw))
                db.execute("INSERT INTO candidate_head VALUES (1,?)",(revision,))
            else:
                prior,old,parent,prior_sha,prior_clocks,count=_mobile_candidate_catalog_head(db,expected)
                if digest==prior_sha and clock_raw==prior_clocks:
                    if db.execute("PRAGMA user_version").fetchone()==(_MOBILE_CANDIDATE_SELECTION_DB_VERSION,):
                        generation,mode,_,selector_pin=_mobile_candidate_selection_row(db,expected,parent)
                        selection_metadata=_mobile_candidate_import_selection_report(selector_pin,mode,generation)
                    return {**_mobile_candidate_catalog_report(prior,expected,parent,prior_sha,"READBACK"),
                            **selection_metadata}
                require(count<16,"MOBILE_CANDIDATE_REVISION_CAP_HOLD")
                _mobile_candidate_source_advances(prior,prior_clocks,result,clock_raw)
                change=_mobile_candidate_lkg_change(old,prior_sha,raw,digest)
                revision=_mobile_candidate_revision(expected,digest,clock_raw,change)
                db.execute("INSERT INTO snapshot VALUES (?,?,?,?,?,'CANDIDATE_ONLY')",
                           (revision,expected,digest,raw,clock_raw))
                db.execute("INSERT INTO snapshot_diff VALUES (?,?,'LIST_ONLY_REVIEW_DIFF',?)",
                           (revision,expected,change))
                require(db.execute("UPDATE candidate_head SET snapshot_sha256=? "
                                   "WHERE singleton=1 AND snapshot_sha256=?",(revision,expected)).rowcount==1,
                        "MOBILE_CANDIDATE_PRIOR_PIN_HOLD")
                if db.execute("PRAGMA user_version").fetchone()==(_MOBILE_CANDIDATE_SELECTION_DB_VERSION,):
                    generation,_,_,selector_pin=_mobile_candidate_selection_row(db,expected,parent)
                    new_pin=_mobile_candidate_selection_update(db,expected,selector_pin,revision,revision,
                                                               "CURRENT",generation+1)
                    selection_metadata=_mobile_candidate_import_selection_report(new_pin,"CURRENT",generation+1)
            # Revision was fixed from the prior CAS pin and inputs before any
            # append DML. Do not probe the target to construct this receipt.
            append_uncertainty=(_MobileCandidateAppendUncertain(revision)
                                if expected is not None and not selection_metadata else None)
            try:
                db.commit()
            except sqlite3.Error as exc:
                if append_uncertainty is not None:
                    raise append_uncertainty from exc
                if selection_metadata:
                    raise ValueError(uncertainty) from exc
                raise
            if append_uncertainty is not None or selection_metadata:
                mark_committed(append_uncertainty)
        except BaseException as exc:
            _mobile_candidate_rollback_preserving_uncertainty(db,exc,uncertainty)
            raise
        if expected is None:
            require(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()==(0,0,0),
                    "MOBILE_CANDIDATE_CHECKPOINT_HOLD")
    return {**_mobile_candidate_catalog_report(result,revision,expected,digest,"STORED"),
            **selection_metadata}


@contextlib.contextmanager
def _mobile_candidate_safe_close(db, uncertainty):
    # Preserve a confirmed commit ambiguity even if cleanup also fails. Before
    # the commit boundary, close/rollback errors retain the existing behavior.
    committed_error=None
    def mark_committed(error=None):
        nonlocal committed_error
        committed_error=error if error is not None else ValueError(uncertainty)
    try:
        yield db,mark_committed
    except BaseException as original:
        try:
            db.close()
        except sqlite3.Error:
            if not isinstance(original,ValueError) or str(original)!=uncertainty:
                raise
        raise
    else:
        try:
            db.close()
        except sqlite3.Error as exc:
            if committed_error is not None:
                raise committed_error from exc
            raise


def _mobile_candidate_rollback_preserving_uncertainty(db, original, uncertainty):
    try:
        db.rollback()
    except sqlite3.Error:
        if not isinstance(original,ValueError) or str(original)!=uncertainty:
            raise


def _mobile_candidate_import_selection_report(pin,mode,generation):
    return {"candidate_selection_sha256":pin,"candidate_selection_mode":mode,
            "candidate_selection_generation":generation}


def _mobile_candidate_selection_digest(head, selected, mode, generation):
    return _gov_od_hash(["EVENTRADAR_V3_ERC2_LOCAL_SELECTION_V1",head,selected,mode,generation])


def _mobile_candidate_selection_row(db, head, parent):
    found=db.execute("SELECT singleton,catalog_head_sha256,selected_sha256,mode,generation,selection_sha256 "
                     "FROM candidate_selection LIMIT 2").fetchall()
    require=_gov_od_require
    require(len(found)==1,"MOBILE_CANDIDATE_SELECTION_BINDING_HOLD")
    one,anchor,selected,mode,generation,pin=found[0]
    target=(head if mode in ("CURRENT","RESELECTED_CURRENT") else parent)
    require(one==1 and anchor==head and mode in ("CURRENT","PRIOR","RESELECTED_CURRENT")
            and (mode=="CURRENT" or parent is not None) and selected==target
            and _gov_od_digest(selected) and type(generation) is int and 0<=generation<=2**63-2
            and pin==_mobile_candidate_selection_digest(head,selected,mode,generation),
            "MOBILE_CANDIDATE_SELECTION_BINDING_HOLD")
    return generation,mode,selected,pin


def _mobile_candidate_selection_update(db, old_head, old_pin, head, selected, mode, generation):
    require=_gov_od_require
    require(0<=generation<=2**63-2,"MOBILE_CANDIDATE_SELECTION_GENERATION_HOLD")
    pin=_mobile_candidate_selection_digest(head,selected,mode,generation)
    require(db.execute("UPDATE candidate_selection SET catalog_head_sha256=?,selected_sha256=?,mode=?,"
                       "generation=?,selection_sha256=? WHERE singleton=1 AND catalog_head_sha256=? "
                       "AND selection_sha256=?",
                       (head,selected,mode,generation,pin,old_head,old_pin)).rowcount==1,
            "MOBILE_CANDIDATE_SELECTION_PIN_HOLD")
    return pin


def select_mobile_candidate_catalog_revision(path, expected_head, action, expected_selection):
    """Move only the local candidate selector. Verify the same catalog's complete lineage first."""
    require=_gov_od_require
    is_migration=action=="migrate"
    is_readback=action=="readback"
    require(_gov_od_digest(expected_head) and
            ((is_migration and expected_selection=="EMPTY") or
             (action in ("readback","prior","reselect-current") and _gov_od_digest(expected_selection))),
            "MOBILE_CANDIDATE_SELECTION_PIN_HOLD")
    target=_mobile_candidate_catalog_path(path,Path.cwd())
    _mobile_candidate_require_header(target)
    sqlite_mode="ro" if is_readback else "rw"
    uncertainty="MOBILE_CANDIDATE_SELECTION_COMMIT_UNCERTAIN_READBACK_REQUIRED"
    with _mobile_candidate_safe_close(sqlite3.connect(target.as_uri()+"?mode="+sqlite_mode,uri=True,
                                      timeout=0,isolation_level=None),uncertainty) as (db,mark_committed):
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        if is_readback:
            db.execute("PRAGMA query_only=ON")
        else:
            db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN" if is_readback else "BEGIN IMMEDIATE")
        try:
            _,_,parent,head_board,_,_=_mobile_candidate_catalog_head(db,expected_head)
            (version,)=db.execute("PRAGMA user_version").fetchone()
            if is_migration:
                require(version==_MOBILE_CANDIDATE_DB_VERSION,"MOBILE_CANDIDATE_SELECTION_MIGRATION_HOLD")
                generation,mode,selected=0,"CURRENT",expected_head
                pin=_mobile_candidate_selection_digest(expected_head,selected,mode,generation)
                db.execute(_MOBILE_CANDIDATE_SELECTION_SCHEMA)
                db.execute("INSERT INTO candidate_selection VALUES (1,?,?,?,?,?)",
                           (expected_head,selected,mode,generation,pin))
                db.execute(f"PRAGMA user_version={_MOBILE_CANDIDATE_SELECTION_DB_VERSION}")
            else:
                require(version==_MOBILE_CANDIDATE_SELECTION_DB_VERSION,
                        "MOBILE_CANDIDATE_SELECTION_MIGRATION_REQUIRED_HOLD")
                generation,mode,selected,pin=_mobile_candidate_selection_row(db,expected_head,parent)
                require(pin==expected_selection,"MOBILE_CANDIDATE_SELECTION_PIN_HOLD")
                if not is_readback:
                    if action=="prior":
                        require(mode=="CURRENT" and parent is not None,"MOBILE_CANDIDATE_SELECTION_PRIOR_HOLD")
                        selected,mode=parent,"PRIOR"
                    else:
                        require(mode=="PRIOR","MOBILE_CANDIDATE_SELECTION_RESELECT_HOLD")
                        selected,mode=expected_head,"RESELECTED_CURRENT"
                    generation+=1
                    pin=_mobile_candidate_selection_update(db,expected_head,expected_selection,
                                                           expected_head,selected,mode,generation)
            require(_mobile_candidate_selection_row(db,expected_head,parent)==(generation,mode,selected,pin),
                    "MOBILE_CANDIDATE_SELECTION_BINDING_HOLD")
            selected_board=head_board
            if selected!=expected_head:
                (selected_board,)=db.execute("SELECT payload_sha256 FROM snapshot WHERE snapshot_sha256=?",
                                             (selected,)).fetchone()
            if not is_readback:
                try:
                    db.commit()
                except sqlite3.Error as exc:
                    raise ValueError(uncertainty) from exc
                mark_committed()
        except BaseException as exc:
            _mobile_candidate_rollback_preserving_uncertainty(db,exc,uncertainty)
            raise
    return {"kind":"EVENTRADAR_V3_ERC2_LOCAL_SELECTION_V1","result":"LOCAL_CANDIDATE_SELECTION_"+action.upper(),
            "verified_head_revision_sha256":expected_head,"selected_revision_sha256":selected,
            "selected_board_sha256":selected_board,"selection_sha256":pin,"mode":mode,"generation":generation,
            "selection_rollback_performed":action=="prior","catalog_head_changed":False,
            "production_authority":False,"pilot":"NOT_ACTIVE","publisher":"DISABLED",
            "native_get":0,"source_claims":0,"published_delta":0,"release_state":HOLD}


def read_mobile_candidate_catalog(path, expected, *, proof_revision=None):
    """Fresh-process READBACK, with canonical board and immediate predecessor revalidation."""
    _gov_od_require(_gov_od_digest(expected),"MOBILE_CANDIDATE_PRIOR_PIN_HOLD")
    target=_mobile_candidate_catalog_path(path,Path.cwd())
    _mobile_candidate_require_header(target)
    with contextlib.closing(sqlite3.connect(target.as_uri()+"?mode=ro",uri=True,timeout=0,isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        board,_,prior,digest,_,_=_mobile_candidate_catalog_head(db,expected)
        if proof_revision is not None:
            # The currently retained pin is mandatory, including for a read
            # of the previous revision. Do not turn an ancestor into a head.
            _gov_od_require(_gov_od_digest(proof_revision) and proof_revision in (expected,prior),
                            "MOBILE_CANDIDATE_PROOF_REVISION_HOLD")
            relation="CURRENT" if proof_revision==expected else "IMMEDIATE_PREDECESSOR"
            proved_digest=digest
            diff_pin=None
            if prior is not None:
                (diff_raw,)=db.execute("SELECT change_record FROM snapshot_diff WHERE to_sha256=? AND from_sha256=?",
                                       (expected,prior)).fetchone()
                diff_pin=_mobile_export_sha(diff_raw)
                if relation=="IMMEDIATE_PREDECESSOR":
                    (proved_digest,)=db.execute("SELECT payload_sha256 FROM snapshot WHERE snapshot_sha256=?",
                                               (prior,)).fetchone()
            # Only the identity envelope leaves SQLite. The previous/current
            # activity payloads and row-level Diff stay inside the catalog.
            return {"kind":"EVENTRADAR_V3_ERC2_REVISION_PROOF_V1",
                    "decision":"MOBILE_CANDIDATE_REVISION_PROOF_READONLY",
                    "scope":_MOBILE_CANDIDATE_CONTROL[0],
                    "verified_head_revision_sha256":expected,
                    "head_board_sha256":digest,"head_parent_revision_sha256":prior,
                    "head_transition_diff_sha256":diff_pin,
                    "proved_revision_relation":relation,"proved_revision_sha256":proof_revision,
                    "proved_board_sha256":proved_digest,
                    "head_changed":False,"rollback_performed":False,
                    "production_authority":False,"pilot":"NOT_ACTIVE","publisher":"DISABLED",
                    "native_get":0,"source_claims":0,"published_delta":0,"release_state":HOLD}
    return _mobile_candidate_catalog_report(board,expected,prior,digest,"READBACK")


_MOBILE_EXPORT_SCOPE="V3_G01_SYNTHETIC_LAB"


def _mobile_export_sha(data):
    return hashlib.sha256(data).hexdigest()


def _mobile_export_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",",":"),
                       allow_nan=False)+"\n").encode()


def _mobile_export_bytes(path, limit=8*1024*1024):
    st=path.lstat()
    _gov_od_require(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode),
                    "PRIVATE_BACKUP_REQUIRED")
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as stream:
        opened=os.fstat(stream.fileno())
        _gov_od_require((opened.st_dev,opened.st_ino)==(st.st_dev,st.st_ino)
            and opened.st_uid==os.getuid() and opened.st_nlink==1
            and stat.S_IMODE(opened.st_mode)==0o600 and 0<opened.st_size<=limit,
            "PRIVATE_BACKUP_REQUIRED")
        raw=stream.read(limit+1)
    _gov_od_require(0<len(raw)<=limit,"PRIVATE_BACKUP_REQUIRED")
    return raw


_MOBILE_LAB_BATCH_KIND="SYNTHETIC_BATCH_CHANGE_V2"
_MOBILE_LAB_BATCH_MAX=12
_MOBILE_LAB_PERIOD_FIELDS=("title","location","date","period_end_date")


def _mobile_lab_batch_row(key,title,venue,start,end):
    _gov_od_require(type(key) is str and re.fullmatch(r"LAB-(?!000)[0-9]{3}",key)
        and type(title) is str and 2<len(title)<=96 and title.startswith("合成")
        and title.isprintable() and _ce_safe_text(title,96)==title
        and type(venue) is str and 2<len(venue)<=96 and venue.startswith("隔離")
        and venue.isprintable() and _ce_safe_text(venue,96)==venue,
        "LAB_BATCH_EVENT_HOLD")
    _gov_od_require(all(type(x) is str and _ce_day(x).isoformat()==x for x in (start,end)) and end>=start,
                    "INVALID_CALENDAR_PERIOD")
    return {**_mobile_fixture_feed(title),"location":venue,"date":start,"period_end_date":end,
            "source_event_id":f"SYNTHETIC-{int(key[4:])}"}


def _mobile_lab_batch_registry(db):
    rows=db.execute("select event_key,source_key,source_event_id,title,venue,start_date,end_date,detail_state "
                    "from event order by event_key limit ?",(2*_MOBILE_LAB_BATCH_MAX+1,)).fetchall()
    _gov_od_require(2<=len(rows)<=2*_MOBILE_LAB_BATCH_MAX
          and db.execute("select source_key,policy_state from source").fetchall()==[("lab","SYNTHETIC_NOT_AUTHORITY")],
          "LAB_BATCH_REGISTRY_HOLD")
    by_key={}
    for key,source,source_id,title,venue,start,end,detail in rows:
        item=_mobile_lab_batch_row(key,title,venue,start,end)
        _gov_od_require(key not in by_key and (source,source_id,detail)==("lab",key[4:].lstrip("0"),"HOLD"),
                        "LAB_BATCH_IDENTITY_HOLD")
        by_key[key]=item
    _gov_od_require(db.execute("select count(*) from performance").fetchone()==(0,) and
        db.execute("select event_key,price_minor,status from ticket order by event_key").fetchall()==
            [(key,None,"UNKNOWN") for key in by_key],"OPTIONAL_FIELD_EVIDENCE_HOLD")
    return by_key


def _mobile_lab_batch_snapshot(entries):
    expected={"activity_id","title","location","start_date","end_date","price","showtimes","detail"}
    _gov_od_require(isinstance(entries,list) and 1<=len(entries)<=_MOBILE_LAB_BATCH_MAX,
                    "LAB_BATCH_ITEMS_HOLD")
    result={}
    for row in entries:
        _gov_od_require(type(row) is dict and set(row)==expected and row["price"] is None
                        and row["showtimes"] is None and row["detail"]=="HOLD","LAB_BATCH_FIELDS_HOLD")
        k=row["activity_id"]
        item=_mobile_lab_batch_row(k,row["title"],row["location"],row["start_date"],row["end_date"])
        _gov_od_require(k not in result,"LAB_BATCH_IDENTITY_HOLD")
        result[k]=item
    return result


def _mobile_lab_batch_difference(before, after):
    changed=[]
    for key in sorted(before.keys() & after.keys()):
        fields=[k for k in _MOBILE_LAB_PERIOD_FIELDS if before[key][k]!=after[key][k]]
        if fields:
            changed.append({"id":after[key]["source_event_id"],"fields":fields})
    return {"changed":changed,
            "added":[after[k]["source_event_id"] for k in sorted(after.keys()-before.keys())],
            "removed":[before[k]["source_event_id"] for k in sorted(before.keys()-after.keys())]}


def _mobile_candidate_snapshot_pair(parent, expected):
    import tempfile
    from contextlib import closing
    path=parent/"catalog.db"
    raw=_mobile_export_bytes(path)
    _gov_od_require(_gov_od_digest(expected) and _mobile_export_sha(raw)==expected,"CATALOG_PIN_HOLD")
    def check_sidecars():
        for suffix in ("-wal","-journal"):
            f=Path(str(path)+suffix)
            if f.exists() or f.is_symlink():
                st=f.lstat()
                _gov_od_require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and
                      stat.S_IMODE(st.st_mode)==0o600 and st.st_size==0,"UNSEALED_BACKUP_HOLD")
    check_sidecars()
    with tempfile.TemporaryDirectory(prefix="eventradar-synth-copy-") as t:
        # A 0-byte WAL (created by the G01 readback) has no frames. Read a
        # pinned copy and never ask SQLite to open the input backup.
        clone=Path(t)/"catalog-copy.db"; clone.write_bytes(raw); clone.chmod(0o600)
        with closing(sqlite3.connect(clone.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
            db.execute("PRAGMA query_only=1")
            db.execute("PRAGMA trusted_schema=OFF")
            _gov_od_require(db.execute("PRAGMA quick_check").fetchall()==[("ok",)] and
                  db.execute("PRAGMA foreign_key_check").fetchone() is None and
                  db.execute("PRAGMA user_version").fetchone()==(1,),"DB_INTEGRITY_HOLD")
            _gov_od_require(db.execute("select scope,pilot,provider,publisher from control").fetchall()==
                  [(_MOBILE_EXPORT_SCOPE,"NOT_ACTIVE","UNCONFIGURED","DISABLED")],"CONTROL_SCOPE_HOLD")
            _gov_od_require(db.execute("select dataset,state from historical_reference order by dataset").fetchall()==
                 [("#123038","NEVER_RERUN"),("#7778","NEVER_RERUN"),("TAINEX","HOLD_NEVER_RERUN")],
                 "HISTORICAL_REFERENCE_HOLD")
            release=db.execute("select export_sha256,state from publish_history").fetchall()
            _gov_od_require(len(release)==1 and release[0][1]=="LOCAL_CANDIDATE_NOT_PUBLISHED","PUBLISH_STATE_HOLD")
            current=release[0][0]
            diff=db.execute("select from_sha256,change_kind,change_record from snapshot_diff where to_sha256=?",
                            (current,)).fetchall()
            _gov_od_require(len(diff)==1 and diff[0][1] in {"SYNTHETIC_FIELD_CHANGE",_MOBILE_LAB_BATCH_KIND},
                            "DIFF_CHAIN_HOLD")
            prior,kind,change_record=diff[0]
            batch=kind==_MOBILE_LAB_BATCH_KIND
            if batch:
                _gov_od_require(db.execute("select count(*) from snapshot_diff").fetchone()==(1,),"DIFF_CHAIN_HOLD")
                registry=_mobile_lab_batch_registry(db)
            else:
                one=db.execute("select event_key,source_event_id,title,venue,start_date,end_date,detail_state,policy_state "
                               "from event join source on event.source_key=source.source_key").fetchall()
                _gov_od_require(len(one)==1 and one[0][-2:]==("HOLD","SYNTHETIC_NOT_AUTHORITY"),"EVENT_SCOPE_HOLD")
                event_key,source_id,title,venue,start,end,*_=one[0]
                _gov_od_require((event_key,source_id,venue,start,end)==
                                ("LAB-001","1","隔離場地","2030-01-01","2030-01-02"), "FIXTURE_IDENTITY_HOLD")
                _gov_od_require(db.execute("select count(*) from performance").fetchone()==(0,) and
                      db.execute("select price_minor,status from ticket").fetchall()==[(None,"UNKNOWN")],
                      "OPTIONAL_FIELD_EVIDENCE_HOLD")
            rows=db.execute("select snapshot_sha256,prior_sha256,payload,status from snapshot").fetchall()
            _gov_od_require(len(rows)==2,"SNAPSHOT_COUNT_HOLD")
            snapshots={}
            for digest,parent_pin,body,status in rows:
                _gov_od_require(bool(_gov_od_digest(digest)) and _mobile_export_sha(body.encode())==digest and
                      status=="SYNTHETIC_CANDIDATE_ONLY","ROW_PIN_HOLD")
                envelope=_ce_json(body.encode())
                _gov_od_require(isinstance(envelope,dict) and envelope.get("scope")==_MOBILE_EXPORT_SCOPE and envelope.get("authority")=="HOLD" and
                      envelope.get("pilot")=="NOT_ACTIVE" and envelope.get("publisher")=="DISABLED" and
                      type(envelope.get("source_gets")) is int and envelope["source_gets"]==0 and
                      type(envelope.get("production_published")) is int and envelope["production_published"]==0,
                      "SNAPSHOT_SCOPE_HOLD")
                entries=envelope.get("data")
                if batch:
                    snapshots[digest]=(parent_pin,_mobile_lab_batch_snapshot(entries))
                    continue
                _gov_od_require(isinstance(entries,list) and len(entries)==1,"SNAPSHOT_ITEMS_HOLD")
                event=entries[0]
                _gov_od_require(isinstance(event,dict) and event.get("activity_id")==event_key and
                      (event.get("location"),event.get("start_date"),event.get("end_date"),event.get("detail"))
                      ==(venue,start,end,"HOLD") and event.get("showtimes","MISSING") is None and
                      event.get("price","MISSING") is None and isinstance(event.get("title"),str) and
                      event["title"] in {"合成活動第一版","合成活動第二版"},"SNAPSHOT_EVENT_BINDING_HOLD")
                # Only the shape is legacy-compatible. Never use formal file paths or
                # date strings as verified performance times; no URL from the fixture.
                snapshots[digest]=(parent_pin,_mobile_fixture_feed(event["title"]))
            _gov_od_require(prior in snapshots and current in snapshots and prior!=current and
                  snapshots[prior][0] is None and snapshots[current][0]==prior,"SNAPSHOT_PARENT_HOLD")
            before,after=snapshots[prior][1],snapshots[current][1]
            if batch:
                # Current canonical rows must match the newer snapshot. A removed
                # identity's final value must still match its earlier sealed row.
                _gov_od_require(registry=={**before,**after},"LAB_BATCH_REGISTRY_BINDING_HOLD")
                changes=_mobile_lab_batch_difference(before,after)
                _gov_od_require(any(changes.values()) and _ce_json(change_record.encode())==changes,
                                "DERIVED_DIFF_MISMATCH_HOLD")
                before=[before[k] for k in sorted(before)]
                after=[after[k] for k in sorted(after)]
            else:
                _gov_od_require((before["title"],after["title"],title)==("合成活動第一版","合成活動第二版","合成活動第二版") and _ce_json(diff[0][2].encode())=={"activity_id":event_key,"field":"title"} and
                      [k for k in before if before[k]!=after[k]]==["title"],"DERIVED_DIFF_MISMATCH_HOLD")
                _gov_od_require(all(_ce_day(x).isoformat()==x for x in (start,end)) and end>=start,
                      "INVALID_CALENDAR_PERIOD")
                changes={"changed":[{"id":after["source_event_id"],"fields":["title"]}]}
                before,after=[before],[after]
    check_sidecars()
    _gov_od_require(_mobile_export_sha(_mobile_export_bytes(path))==expected,"BACKUP_CHANGED_HOLD")
    return prior,current,before,after,changes

def _mobile_lab_backup_projection(backup,manifest_hash):
    """Derive the exact bundle projection from independently pinned SQLite bytes."""
    backup=Path(backup).absolute()
    _gov_od_require(backup.name=="backup" and backup.parent.name==".eventradar-v3-lab"
          and backup.resolve(strict=True)==backup, "PRIVATE_BACKUP_REQUIRED")
    for d in (backup,backup.parent):
        st=d.lstat()
        _gov_od_require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid()
              and stat.S_IMODE(st.st_mode)==0o700,"PRIVATE_BACKUP_REQUIRED")
    raw=_mobile_export_bytes(backup/"manifest.json",8192)
    _gov_od_require(_gov_od_digest(manifest_hash) and _mobile_export_sha(raw)==manifest_hash,"EXTERNAL_MANIFEST_PIN_HOLD")
    manifest=_ce_json(raw)
    _gov_od_require(type(manifest) is dict and set(manifest)=={"scope","catalog_sha256","ledger_sha256"} and
          manifest["scope"]==_MOBILE_EXPORT_SCOPE and _mobile_export_sha(_mobile_export_bytes(backup/"ledger.db"))==manifest["ledger_sha256"],
          "BACKUP_BINDING_HOLD")
    prior,current,before,after,changes=_mobile_candidate_snapshot_pair(backup,manifest["catalog_sha256"])
    files={"prior-candidate-feed.json":_mobile_export_json(before),"candidate-feed.json":_mobile_export_json(after),
           "candidate-diff.json":_mobile_export_json({"scope":_MOBILE_EXPORT_SCOPE,"previous_snapshot":prior,
                                                     "current_snapshot":current,**changes})}
    _gov_od_require(all(0<len(member)<=8192 for member in files.values()),"MOBILE_LKG_MEMBER_SET_HOLD")
    # Neither the projection nor the manifest relies on anything in the ZIP.
    _gov_od_require(_mobile_export_bytes(backup/"manifest.json",8192)==raw and
                    _mobile_export_sha(_mobile_export_bytes(backup/"ledger.db"))==manifest["ledger_sha256"],
                    "BACKUP_CHANGED_HOLD")
    return files,{"manifest_sha256":manifest_hash,"catalog_sha256":manifest["catalog_sha256"],
                  "previous_snapshot":prior,"current_snapshot":current}


def build_mobile_lab_batch_fixture(source,pin,out,repo_root):
    """Produce a new synthetic v2 carrier; never import or modify a phone ledger."""
    target=_isolated_snapshot_path(out,repo_root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    isolated=Path(repo_root).resolve()/"_isolated_review"
    lab=isolated/".eventradar-v3-lab"
    _gov_od_require(target==lab/"backup" and Path(out).absolute()==target,
                    "LAB_BATCH_OUTPUT_HOLD")
    source=Path(source).absolute()
    raw=_mobile_export_bytes(source,32*1024)
    _gov_od_require(_gov_od_digest(pin) and _mobile_export_sha(raw)==pin,"LAB_BATCH_INPUT_PIN_HOLD")
    batch=_ce_json(raw)
    _gov_od_require(type(batch) is dict and set(batch)=={"prior","current"},"LAB_BATCH_INPUT_HOLD")
    before,after=(_mobile_lab_batch_snapshot(batch[k]) for k in ("prior","current"))
    registry={**before,**after}
    changes=_mobile_lab_batch_difference(before,after)
    _gov_od_require(len(registry)>=2 and any(changes.values()),"DERIVED_DIFF_MISMATCH_HOLD")
    for projection in (before,after):
        _gov_od_require(len(_mobile_export_json([projection[k] for k in sorted(projection)]))<=8192,
                        "MOBILE_LKG_MEMBER_SET_HOLD")
    isolated.mkdir(mode=0o700,exist_ok=True)
    st=isolated.lstat()
    _gov_od_require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid()
          and stat.S_IMODE(st.st_mode)==0o700 and not lab.exists() and not lab.is_symlink(),
          "LAB_BATCH_OUTPUT_HOLD")
    lab.mkdir(mode=0o700)  # Do not reuse an interrupted or existing run.
    target.mkdir(mode=0o700)
    def exclusive(path,data=b""):
        with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    catalog,ledger=target/"catalog.db",target/"ledger.db"
    exclusive(catalog)
    with contextlib.closing(sqlite3.connect(catalog)) as db, db:
        db.executescript("""
            PRAGMA user_version=1;
            CREATE TABLE control(scope,pilot,provider,publisher);
            INSERT INTO control VALUES('V3_G01_SYNTHETIC_LAB','NOT_ACTIVE','UNCONFIGURED','DISABLED');
            CREATE TABLE historical_reference(dataset PRIMARY KEY,state);
            INSERT INTO historical_reference VALUES ('#123038','NEVER_RERUN'),('#7778','NEVER_RERUN'),
              ('TAINEX','HOLD_NEVER_RERUN');
            CREATE TABLE publish_history(export_sha256 PRIMARY KEY,state);
            CREATE TABLE snapshot_diff(to_sha256 PRIMARY KEY,from_sha256,change_kind,change_record);
            CREATE TABLE source(source_key PRIMARY KEY,policy_state);
            INSERT INTO source VALUES ('lab','SYNTHETIC_NOT_AUTHORITY');
            CREATE TABLE event(event_key PRIMARY KEY,source_key,source_event_id,title,venue,start_date,end_date,detail_state);
            CREATE TABLE performance(start_at);
            CREATE TABLE ticket(event_key PRIMARY KEY,price_minor,status);
            CREATE TABLE snapshot(snapshot_sha256 PRIMARY KEY,prior_sha256,payload,status);
        """)
        for key,item in sorted(registry.items()):
            db.execute("insert into event values(?,?,?,?,?,?,?,?)",(key,"lab",key[4:].lstrip("0"),item["title"],
                       item["location"],item["date"],item["period_end_date"],"HOLD"))
            db.execute("insert into ticket values(?,NULL,'UNKNOWN')",(key,))
        prev=None
        for revision in ("prior","current"):
            body=_mobile_export_json({"scope":_MOBILE_EXPORT_SCOPE,"authority":"HOLD","pilot":"NOT_ACTIVE",
                "publisher":"DISABLED","source_gets":0,"production_published":0,
                "data":sorted(batch[revision],key=lambda row:row["activity_id"])})
            current=_mobile_export_sha(body)
            db.execute("insert into snapshot values(?,?,?,?)",(current,prev,body.decode(),"SYNTHETIC_CANDIDATE_ONLY"))
            if prev is None:
                prev=current
        db.execute("insert into publish_history values(?,?)",(current,"LOCAL_CANDIDATE_NOT_PUBLISHED"))
        db.execute("insert into snapshot_diff values(?,?,?,?)",(current,prev,_MOBILE_LAB_BATCH_KIND,
                                                             _mobile_export_json(changes).decode()))
    exclusive(ledger)
    # This SQLite sibling is a no-authority marker, not a G01 runtime ledger.
    with contextlib.closing(sqlite3.connect(ledger)) as db, db:
        db.execute("create table fixture_only(scope,authority,source_gets,production_claims)")
        db.execute("insert into fixture_only values(?,?,0,0)",(_MOBILE_EXPORT_SCOPE,"HOLD"))
    manifest=_mobile_export_json({"scope":_MOBILE_EXPORT_SCOPE,
        "catalog_sha256":_mobile_export_sha(_mobile_export_bytes(catalog)),
        "ledger_sha256":_mobile_export_sha(_mobile_export_bytes(ledger))})
    manifest_pin=_mobile_export_sha(manifest)
    exclusive(target/"manifest.json",manifest)
    _,proof=_mobile_lab_backup_projection(target,manifest_pin)
    for folder in (target,lab,isolated):
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return {"result":"SYNTHETIC_BATCH_FIXTURE_READY","manifest_sha256":proof["manifest_sha256"],
            "prior_rows":len(before),"current_rows":len(after),"source_gets":0,"real_activities":0,
            "pilot":"NOT_ACTIVE","publish_permitted":False,"release_state":HOLD}


def export_mobile_lab_review(backup,manifest_hash,out,repo_root,*,readback_sha256=None):
    """Project the existing synthetic Toolkit backup, never the live DB."""
    import io
    import zipfile
    import tempfile
    target=_isolated_snapshot_path(out,repo_root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    allowed=Path(repo_root).resolve()/"_isolated_review"
    _gov_od_require(target.parent==allowed and Path(out).absolute()==target
          and target.name=="eventradar-v3-g03-synthetic.zip","OUTPUT_BOUNDARY_HOLD")
    _gov_od_require(not allowed.exists() or (allowed.stat().st_uid==os.getuid()
          and stat.S_IMODE(allowed.stat().st_mode)==0o700),"OUTPUT_BOUNDARY_HOLD")
    files,_proof=_mobile_lab_backup_projection(backup,manifest_hash)
    header={"scope":_MOBILE_EXPORT_SCOPE,"pilot":"NOT_ACTIVE","publisher":"DISABLED","promote":"HOLD_NO_AUTHORITY",
            "source_gets":0,"real_activities":0,"source_manifest_sha256":manifest_hash,
            "files":{name:_mobile_export_sha(data) for name,data in files.items()}}
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as z:
        for name,data in {**files,"candidate-receipt.json":_mobile_export_json(header)}.items():
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0)); info.external_attr=0o100600<<16
            z.writestr(info,data)
    candidate=stream.getvalue()
    expected=_mobile_export_sha(candidate)

    def verify():
        actual=_mobile_export_bytes(target)
        _gov_od_require(_mobile_export_sha(actual)==expected,"OUTPUT_READBACK_HOLD")
        with zipfile.ZipFile(io.BytesIO(actual)) as archive:
            _gov_od_require(archive.testzip() is None and len(archive.namelist())==4 and
                  _ce_json(archive.read("candidate-receipt.json"))==header and
                  all(_mobile_export_sha(archive.read(k))==v for k,v in header["files"].items()),
                  "INDEPENDENT_MEMBER_READBACK_HOLD")

    if readback_sha256 is not None:
        # Compare the independently retained pin against the intended exact
        # deterministic archive, not against a new hash of the uncertain file.
        _gov_od_require(_gov_od_digest(readback_sha256) and readback_sha256==expected,
                        "SYNTHETIC_EXPORT_READBACK_PIN_HOLD")
        verify()
    else:
        allowed.mkdir(mode=0o700,exist_ok=True)
        fd,name=tempfile.mkstemp(prefix=".candidate-tmp-",dir=target.parent)
        temp=Path(name)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(candidate)
                f.flush();os.fsync(f.fileno())
            os.link(temp,target,follow_symlinks=False)
        except BaseException:
            # No completed link: preserve the original cause; cleanup failure
            # must not turn a failed attempt into a success or mask no-clobber.
            try: temp.unlink()
            except OSError: pass
            raise
        try:
            temp.unlink()
            dir_fd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try: os.fsync(dir_fd)
            finally: os.close(dir_fd)
            verify()
        except (OSError,ValueError,zipfile.BadZipFile,KeyError,RuntimeError) as exc:
            # Link already happened: do not replace, remove or replay the
            # destination. A separate read-only operation can resolve it.
            raise ValueError("SYNTHETIC_EXPORT_COMMIT_UNCERTAIN_READBACK_REQUIRED") from exc
    return {"result":"SYNTHETIC_EXPORT_READBACK_PASS" if readback_sha256 is not None else "SYNTHETIC_EXPORT_PASS",
            "zip_sha256":expected,"pilot":"NOT_ACTIVE","publish_permitted":False,
            "source_gets":0,"real_activities":0,"release_state":HOLD}

def _mobile_fixture_feed(title):
    # Fixed synthetic fixture, deliberately not an importer for arbitrary activity data.
    return {"title":title,"date":"2030-01-01","location":"隔離場地",
            "platform":"合成驗收｜EventRadar V3","source_event_id":"SYNTHETIC-1",
            "type":"合成候選","price":"未確認","period_end_date":"2030-01-02","url":"",
            "published":False,"formal_field_pass":False,"golden_accepted":False,
            "_candidate":{"scope":_MOBILE_EXPORT_SCOPE,"detail":"HOLD","price":"UNKNOWN","showtimes":"UNKNOWN"}}


def _mobile_bundle_states(bundle,pin,origin=None):
    import io
    import zipfile
    _gov_od_require(bundle.name=="eventradar-v3-g03-synthetic.zip" and _gov_od_digest(pin),
                    "MOBILE_LKG_BUNDLE_PIN_HOLD")
    raw=_mobile_export_bytes(bundle,64*1024)
    _gov_od_require(_mobile_export_sha(raw)==pin,"MOBILE_LKG_BUNDLE_PIN_HOLD")
    revisions={"prior":"prior-candidate-feed.json","current":"candidate-feed.json"}
    files={*revisions.values(),"candidate-diff.json"}
    receipt_name="candidate-receipt.json"
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            _gov_od_require(len(infos)==4 and {i.filename for i in infos}==files|{receipt_name}
                and all(i.compress_type==zipfile.ZIP_STORED and 0<i.file_size<=8192
                        and i.compress_size==i.file_size and i.flag_bits==0
                        and stat.S_IFMT(i.external_attr>>16)==stat.S_IFREG for i in infos),
                "MOBILE_LKG_MEMBER_SET_HOLD")
            contents={i.filename:z.read(i) for i in infos}
    except (zipfile.BadZipFile,NotImplementedError,RuntimeError,EOFError) as exc:
        raise ValueError("MOBILE_LKG_ZIP_HOLD") from exc
    receipt=_ce_json(contents[receipt_name])
    role={"scope":_MOBILE_EXPORT_SCOPE,"pilot":"NOT_ACTIVE","publisher":"DISABLED",
          "promote":"HOLD_NO_AUTHORITY","source_gets":0,"real_activities":0}
    _gov_od_require(type(receipt) is dict and set(receipt)==set(role)|{"source_manifest_sha256","files"}
        and all(type(receipt[k]) is type(v) and receipt[k]==v for k,v in role.items())
        and _gov_od_digest(receipt["source_manifest_sha256"])
        and receipt["files"]=={name:_mobile_export_sha(contents[name]) for name in files},
        "MOBILE_LKG_RECEIPT_HOLD")
    diff=_ce_json(contents["candidate-diff.json"])
    fields={"scope","previous_snapshot","current_snapshot","changed"}
    batch=type(diff) is dict and set(diff)==fields|{"added","removed"}
    _gov_od_require(type(diff) is dict and (set(diff)==fields or (batch and origin is not None))
        and diff["scope"]==_MOBILE_EXPORT_SCOPE and _gov_od_digest(diff["previous_snapshot"])
        and _gov_od_digest(diff["current_snapshot"]) and diff["previous_snapshot"]!=diff["current_snapshot"]
        and (batch or diff["changed"]==[{"id":"SYNTHETIC-1","fields":["title"]}]),"MOBILE_LKG_DIFF_HOLD")
    origin_fields={}
    state_kind="EVENTRADAR_V3_MOBILE_CANDIDATE_LKG_V1"
    if origin is not None:
        projected,proof=origin
        _gov_od_require(receipt["source_manifest_sha256"]==proof["manifest_sha256"] and
                        projected=={name:contents[name] for name in files},
                        "MOBILE_LKG_SQLITE_PROJECTION_HOLD")
        origin_fields={"source_snapshot_proof":proof}
        state_kind="EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V2" if batch else "EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V1"

    states={}
    for selection,title,snapshot in (("current","合成活動第二版",diff["current_snapshot"]),
                                     ("prior","合成活動第一版",diff["previous_snapshot"])):
        name=revisions[selection]
        feed=_ce_json(contents[name])
        # V2 was already checked against the exact SQLite projection above.
        if not batch:
            _gov_od_require(contents[name]==_mobile_export_json([_mobile_fixture_feed(title)]),
                            "MOBILE_LKG_FEED_HOLD")
        states[selection]=_mobile_export_json({"kind":state_kind,
            **role,**origin_fields,"release_state":HOLD,"bundle_sha256":pin,"selected":selection,
            "snapshot_sha256":snapshot,"feed_sha256":receipt["files"][name],"candidate_feed":feed,
            "previous_snapshot":diff["previous_snapshot"],"current_snapshot":diff["current_snapshot"]})
    return states


_MOBILE_LKG_RESELECTED="reselected-current"


def _mobile_lkg_selectable_states(bundle, bundle_pin, origin):
    """Keep immutable originals and derive a terminal, non-ABA candidate selection."""
    states=_mobile_bundle_states(Path(bundle).absolute(),bundle_pin,origin)
    if origin is not None:
        original_current=states["current"]
        transition={"kind":"SQLITE_BOUND_RESELECT_CURRENT_V1",
                    "from_prior_state_sha256":_mobile_export_sha(states["prior"]),
                    "original_current_state_sha256":_mobile_export_sha(original_current)}
        states[_MOBILE_LKG_RESELECTED]=_mobile_export_json({
            **_ce_json(original_current),"selection_transition":transition})
    return states


def _mobile_lkg_selection_details(state):
    """Preserve the logical selection, with extra attribution only for reselection."""
    return {"selected":state["selected"],**(
        {"selection_transition":state["selection_transition"]} if "selection_transition" in state else {})}


def _mobile_lkg_read(directory_fd,name,limit=16384):
    try:
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory_fd)
    except FileNotFoundError:
        return None
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        _gov_od_require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid()
                        and st.st_nlink==1 and stat.S_IMODE(st.st_mode)==0o600 and 0<st.st_size<=limit,
                        "MOBILE_LKG_PRIVATE_STATE_HOLD")
        raw=stream.read(limit+1)
    _gov_od_require(0<len(raw)<=limit,"MOBILE_LKG_PRIVATE_STATE_HOLD")
    return raw


_MOBILE_LKG_PREVIEW_FILTER = r"""(() => {
  "use strict";
  const get = (id) => document.getElementById(id);
  const controls = get("review-filters");
  const query = get("review-query"), version = get("review-version"), source = get("review-source");
  const change = get("review-change"), count = get("review-count"), empty = get("review-empty");
  const normalize = (value) => value.normalize("NFKC").toLocaleLowerCase("zh-TW").trim();
  const rows = [...document.querySelectorAll("#review-cards > article")].map((card) => ({
    card,
    text: normalize([card.querySelector("h3").textContent, card.querySelector(".venue").textContent].join(" ")),
    version: card.dataset.version,
    source: card.dataset.source,
    change: card.dataset.change,
    event: card.dataset.event,
  }));
  const delta = [...document.querySelectorAll("#review-delta tbody > tr")];
  const table = get("review-delta"), deltaEmpty = get("review-delta-empty");
  const apply = () => {
    const words = normalize(query.value).split(/\s+/u).filter(Boolean);
    let shown = 0;
    const visibleEvents = new Set();
    for (const row of rows) {
      const match = (!version.value || row.version === version.value)
        && (!source.value || row.source === source.value)
        && (!change.value || row.change === change.value)
        && words.every((word) => row.text.includes(word));
      row.card.hidden = !match;
      if (match) {
        shown++;
        visibleEvents.add(row.event);
      }
    }
    count.textContent = `顯示 ${shown} / ${rows.length} 筆候選版本`;
    empty.hidden = shown !== 0;
    let shownDifferences = 0;
    for (const row of delta) {
      row.hidden = !visibleEvents.has(row.dataset.event);
      if (!row.hidden) shownDifferences++;
    }
    table.hidden = shownDifferences === 0;
    deltaEmpty.hidden = shownDifferences !== 0;
    deltaEmpty.textContent = shown ? "目前顯示的活動沒有欄位差異。" : "沒有符合篩選的活動可比較。";
  };
  query.addEventListener("input", apply);
  version.addEventListener("change", apply);
  source.addEventListener("change", apply);
  change.addEventListener("change", apply);
  get("review-reset").addEventListener("click", () => {
    query.value = version.value = source.value = change.value = "";
    apply();
    query.focus();
  });
  window.addEventListener("pageshow", apply);
  apply();
  controls.hidden = false;
})();"""


def _render_mobile_lkg_preview(states, selected, state_pin):
    """Show only fields derived from the exact SQLite-bound projection."""
    from html import escape

    before,current=(_ce_json(states[name]) for name in ("prior","current"))
    state=_ce_json(states[selected])
    logical_selection=state["selected"]
    reselected=selected==_MOBILE_LKG_RESELECTED
    labels={"title":"名稱","location":"場地","date":"起日","period_end_date":"迄日",
            "price":"票價","type":"類型"}
    # These values appear only between HTML tags. Keep escaping &, < and >,
    # but quote entities here only inflate valid SQLite preview rows. Every
    # attribute below uses fixed tokens or generated indexes, not these values.
    text_node=lambda value:escape(str(value),quote=False)
    left,right=({item["source_event_id"]:item for item in row["candidate_feed"]} for row in (before,current))
    batch=state["kind"]=="EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V2"
    delta=[]
    change_by_id={}
    change_labels={"added":"新增","removed":"移除","changed":"欄位變動","unchanged":"無欄位變動"}
    event_tokens={ident:str(index) for index,ident in enumerate(sorted(left.keys() | right.keys()),1)}
    for ident,token in event_tokens.items():
        previous,latest=left.get(ident),right.get(ident)
        if previous is None or latest is None:
            kind="added" if previous is None else "removed"
            change_by_id[ident]=(kind,[])
            delta.append(f'<tr data-event="{token}"><th scope="row">{text_node(ident)} · {change_labels[kind]}</th>'
                         f'<td>{text_node(previous["title"]) if previous else "—"}</td>'
                         f'<td>{text_node(latest["title"]) if latest else "—"}</td></tr>')
            continue
        changed_fields=[key for key in labels if previous[key]!=latest[key]]
        change_by_id[ident]=("changed" if changed_fields else "unchanged",changed_fields)
        prefix=f"{text_node(ident)} · " if batch else ""
        delta.extend(f'<tr data-event="{token}"><th scope="row">{prefix}{labels[k]}</th><td>{text_node(previous[k])}</td>'
                     f'<td>{text_node(latest[k])}</td></tr>'
                     for k in changed_fields)
    captions={"prior":"前版","current":"目前版"}
    entries=[(version,item) for version,row in (("current",current),("prior",before))
             for item in row["candidate_feed"]]
    sources={name:str(i) for i,name in enumerate(sorted({item["platform"] for _,item in entries}),1)}
    options="".join(f'<option value="{key}">{text_node(name)}</option>' for name,key in sources.items())
    cards=[]
    for version,item in entries:
        period=f'{text_node(item["date"])} 至 {text_node(item["period_end_date"])}（日期範圍，非演出場次）'
        ribbon=captions[version]+(" · 輸出時選取" if logical_selection==version else "")
        kind,fields=change_by_id[item["source_event_id"]]
        change_caption=change_labels[kind]+("："+"、".join(labels[key] for key in fields) if fields else "")
        cards.append(f'<article data-version="{version}" data-source="{sources[item["platform"]]}" data-change="{kind}" '
                     f'data-event="{event_tokens[item["source_event_id"]]}">'
                     f'<span class="tag">{ribbon}</span><h3>{text_node(item["title"])}</h3>'
                     f'<p class="change-caption">{text_node(change_caption)}</p>'
                     f'<dl><dt>來源</dt><dd>{text_node(item["platform"])}（{text_node(item["source_event_id"])}）</dd>'
                     f'<dt>場地</dt><dd class="venue">{text_node(item["location"])}</dd>'
                     f'<dt>活動期間</dt><dd>{period}</dd><dt>場次／票價</dt><dd>未知／未知</dd>'
                     '<dt>詳情</dt><dd>待驗（HOLD）</dd></dl></article>')
    counts={kind:0 for kind in change_labels}
    for kind,_ in change_by_id.values():
        counts[kind]+=1
    change_options="".join(f'<option value="{kind}">{label}（{counts[kind]}）</option>'
                           for kind,label in change_labels.items())
    change_summary="、".join(f"{label} {counts[kind]}" for kind,label in change_labels.items())
    proof=state["source_snapshot_proof"]
    hashes=(("選取狀態 SHA256",state_pin),("前版 SQLite 快照",proof["previous_snapshot"]),
            ("目前版 SQLite 快照",proof["current_snapshot"]),("來源備份清冊 SHA256",proof["manifest_sha256"]),
            ("選取清單 SHA256",state["feed_sha256"]))
    if reselected:
        transition=state["selection_transition"]
        hashes+=(("回復前版時的選取 SHA256",transition["from_prior_state_sha256"]),
                 ("原目前版選取 SHA256",transition["original_current_state_sha256"]))
    selected_caption=captions[logical_selection]+("（回復前版後重新選回）" if reselected else "")
    fingerprints="".join(f"<dt>{text_node(label)}</dt><dd><code>{text_node(value)}</code></dd>" for label,value in hashes)
    controller=_MOBILE_LKG_PREVIEW_FILTER
    script_pin=base64.b64encode(hashlib.sha256(controller.encode("utf-8")).digest()).decode("ascii")
    policy=("default-src 'none'; connect-src 'none'; style-src 'unsafe-inline'; "
            f"script-src 'sha256-{script_pin}'; form-action 'none'; base-uri 'none'")
    table_hidden="" if delta else " hidden"
    delta_empty_hidden=" hidden" if delta else ""
    return ('<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
            '<title>EventRadar｜SQLite 候選版本審閱</title>'
            f'<style>{_OD_BOARD_PREVIEW_STYLE} code{{overflow-wrap:anywhere}} '
            '[hidden]{display:none!important}.filter-grid{display:flex;flex-wrap:wrap;gap:.75rem;align-items:end}'
            '.filter-grid label{display:grid;gap:.25rem;min-width:0}.filter-grid input,.filter-grid select,'
            '.filter-grid button{font:inherit;padding:.4rem;min-height:2.75rem;max-width:100%;box-sizing:border-box}'
            'article h3{overflow-wrap:anywhere}'
            'table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.5rem;'
            'border-bottom:1px solid #8b9a9f}</style></head><body><main>'
            '<p class="eyebrow">EventRadar · 離線快照</p><h1>SQLite 候選版本審閱</h1>'
            '<p class="notice"><strong>合成資料・未發布（HOLD）。</strong>'
            '僅反映產生頁面時的本機選取，不是正式活動、票務或可執行回復介面。</p>'
            f'<section><h2>選取：{selected_caption}</h2>'
            '<p>這是輸出時的 LKG 選取。篩選只改變下方可見的活動與比較，不會回復或寫入資料。</p>'
            '<div id="review-filters" class="filter-grid" hidden>'
            '<label>搜尋活動名稱或場地<input id="review-query" type="search" autocomplete="off"></label>'
            '<label>版本<select id="review-version"><option value="">全部版本</option>'
            '<option value="current">目前版</option><option value="prior">前版</option></select></label>'
            '<label>來源<select id="review-source"><option value="">全部來源</option>'
            f'{options}</select></label><label>變動類別<select id="review-change">'
            f'<option value="">全部變動類別</option>{change_options}</select></label>'
            '<button id="review-reset" type="button">清除篩選</button></div>'
            f'<p>按活動識別碼計數：{change_summary}。新增／移除僅指前後快照是否收錄。</p>'
            f'<p id="review-count" role="status" aria-atomic="true">顯示 {len(cards)} / {len(cards)} 筆候選版本</p>'
            '<p id="review-empty" hidden>找不到符合的候選版本。請更換關鍵字或清除篩選。</p>'
            '<noscript><p>未啟用本機篩選，仍可查看下方兩個版本和欄位差異。</p></noscript>'
            f'<div id="review-cards" class="cards">{"".join(cards)}</div></section>'
            '<section><h2>前版與目前版的差異</h2>'
            '<p>符合篩選的活動會保留前後兩版的比較，即使只顯示其中一版。</p>'
            f'<p id="review-delta-empty" role="status"{delta_empty_hidden}>目前顯示的活動沒有欄位差異。</p>'
            f'<table id="review-delta"{table_hidden}><thead><tr><th scope="col">欄位</th>'
            '<th scope="col">前版</th><th scope="col">目前版</th></tr></thead>'
            f'<tbody>{"".join(delta)}</tbody></table></section>'
            f'<details><summary>查看版本校驗值</summary><dl>{fingerprints}</dl></details>'
            f'</main><script>{controller}</script></body></html>\n').encode("utf-8")


@contextlib.contextmanager
def _open_mobile_lkg_view(bundle,bundle_pin,output,repo_root,expected,backup,manifest_pin,names,*,role):
    import fcntl
    _gov_od_require(_gov_od_digest(expected) and backup is not None and _gov_od_digest(manifest_pin),
                    role+"_PIN_HOLD")
    allowed=Path(repo_root).resolve()/"_isolated_review"
    target=_isolated_snapshot_path(output,repo_root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    _gov_od_require(target.parent==allowed and target.name in names.values() and Path(output).absolute()==target,
                    role+"_OUTPUT_HOLD")
    origin=_mobile_lab_backup_projection(backup,manifest_pin)
    states=_mobile_lkg_selectable_states(bundle,bundle_pin,origin)
    folder=os.open(allowed,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        st=os.fstat(folder)
        _gov_od_require(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,
                        "MOBILE_LKG_PRIVATE_DIRECTORY_HOLD")
        # The selector takes the exclusive counterpart. A view cannot race
        # rollback between reading the pinned state and exporting its bytes.
        fcntl.flock(folder,fcntl.LOCK_SH|fcntl.LOCK_NB)
        live=_mobile_lkg_read(folder,"eventradar-v3-g03-sqlite-lkg.json")
        _gov_od_require(live is not None and _mobile_export_sha(live)==expected,
                        "MOBILE_LKG_PREDECESSOR_HOLD")
        selected=next((key for key,body in states.items() if body==live),None)
        _gov_od_require(selected is not None,"MOBILE_LKG_READBACK_HOLD")
        _gov_od_require(target.name==names[selected],role+"_SELECTION_NAME_HOLD")
        yield folder,target,states,selected
    finally:
        os.close(folder)


def _write_mobile_lkg_view(folder,target,report,*,prefix,role):
    limit=64*1024
    _gov_od_require(0<len(report)<=limit,role+"_SIZE_HOLD")
    pending=None
    linked=False
    try:
        name=prefix+secrets.token_hex(16)
        part=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=folder)
        pending=name
        with os.fdopen(part,"wb") as f:
            f.write(report)
            f.flush()
            os.fsync(f.fileno())
        os.link(pending,target.name,src_dir_fd=folder,dst_dir_fd=folder,follow_symlinks=False)
        linked=True
        os.unlink(pending,dir_fd=folder)
        pending=None
        os.fsync(folder)
        _gov_od_require(_mobile_lkg_read(folder,target.name,limit=limit)==report,role+"_READBACK_HOLD")
    except (OSError,ValueError) as exc:
        if linked:
            raise ValueError(role+"_WRITE_UNCERTAIN") from exc
        raise
    finally:
        if pending is not None:
            os.unlink(pending,dir_fd=folder)


def preview_mobile_lab_lkg(bundle,bundle_pin,output,repo_root,expected,*,backup,manifest_pin):
    """Render an immutable view of the current pinned selection, never roll it back."""
    role="MOBILE_LKG_PREVIEW"
    names={key:f"eventradar-v3-g03-sqlite-lkg-{key}.html"
           for key in ("current","prior",_MOBILE_LKG_RESELECTED)}
    with _open_mobile_lkg_view(bundle,bundle_pin,output,repo_root,expected,backup,manifest_pin,names,
                               role=role) as (folder,target,states,selected):
        html=_render_mobile_lkg_preview(states,selected,expected)
        _write_mobile_lkg_view(folder,target,html,prefix=".candidate-preview-",role=role)
    return {"result":"SYNTHETIC_LKG_PREVIEW_PASS",**_mobile_lkg_selection_details(_ce_json(states[selected])),
            "state_sha256":expected,"html_sha256":_mobile_export_sha(html),"source_gets":0,
            "real_activities":0,"publish_permitted":False,"release_state":HOLD}


_MOBILE_PWA_PICKER_FILE="eventradar-v3-pwa-local-candidates.json"
_MOBILE_PWA_PICKER_RECEIPT="eventradar-v3-pwa-local-receipt.json"
_MOBILE_PWA_PICKER_CONTRACT="39140da9952569901e92ffbd92221a4b6e408977"


def _mobile_pwa_picker_rows(state):
    flags={"published":False,"formal_field_pass":False,"golden_accepted":False}
    rows=[]
    for original in state["candidate_feed"]:
        ident=original["source_event_id"]
        _gov_od_require(re.fullmatch(r"SYNTHETIC-[1-9][0-9]{0,2}",ident) is not None
                        and original["title"].startswith("合成") and len(original["title"])<=160
                        and original["url"]=="" and original["platform"]=="合成驗收｜EventRadar V3"
                        and all(original.get(k) is v for k,v in flags.items()),
                        "MOBILE_PWA_SYNTHETIC_ROW_HOLD")
        # The existing local picker requires HTTPS. This reserved non-source
        # placeholder loads no asset; only an explicit modal-link click could
        # attempt navigation. Never invent source-bound field receipts.
        rows.append({**flags,"source_event_id":ident,"platform":original["platform"],
            "title":"【合成預覽】"+original["title"],"type":"合成候選",
            "url":"https://eventradar-fixture.invalid/"+ident,
            "date":"未確認","location":"未確認","price":"未確認","description":"",
            "_candidate":{**flags,"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW_WITH_HOLD",
                "hold_reasons":["合成驗收資料，不是實際活動或官方來源。連結僅為無效占位。",
                                "未驗證日期、場地、票價、場次或官方詳情；不得發布。"],
                "sources":[],"field_evidence":{}}})
    _gov_od_require(0<len(rows)<=500 and len({r["source_event_id"] for r in rows})==len(rows),
                    "MOBILE_PWA_PICKER_IDENTITY_HOLD")
    return rows


def export_mobile_lab_pwa_handoff(bundle,bundle_pin,output,repo_root,expected,*,backup,manifest_pin):
    """Export a synthetic selection for explicit local-file preview, never the formal feed."""
    import io
    import zipfile
    role="MOBILE_PWA_HANDOFF"
    names={key:f"eventradar-v3-g03-pwa-handoff-{key}.zip"
           for key in ("current","prior",_MOBILE_LKG_RESELECTED)}
    with _open_mobile_lkg_view(bundle,bundle_pin,output,repo_root,expected,backup,manifest_pin,names,
                               role=role) as (folder,target,states,selected):
        state=_ce_json(states[selected])
        _gov_od_require(state["kind"]=="EVENTRADAR_V3_MOBILE_SQLITE_BOUND_LKG_V2",
                        "MOBILE_PWA_HANDOFF_BATCH_V2_REQUIRED_HOLD")
        rows=_mobile_pwa_picker_rows(state)
        body=_mobile_export_json(rows)
        receipt={"kind":"EVENTRADAR_V3_SYNTHETIC_LOCAL_PWA_PICKER_V1",
                 "picker_contract_git_sha":_MOBILE_PWA_PICKER_CONTRACT,
                 "usage":"Unzip and select only eventradar-v3-pwa-local-candidates.json in the local candidate picker; never replace the formal feed.",
                 "scope":"CANDIDATE_PREVIEW_ONLY","release_state":HOLD,"pilot":"NOT_ACTIVE",
                 "publisher":"DISABLED","publish_permitted":False,"source_gets":0,"real_activities":0,
                 **_mobile_lkg_selection_details(state),"rows":len(rows),"bundle_sha256":bundle_pin,
                 "state_sha256":expected,"source_manifest_sha256":manifest_pin,
                 "source_snapshot_sha256":state["snapshot_sha256"],"source_feed_sha256":state["feed_sha256"],
                 "files":{_MOBILE_PWA_PICKER_FILE:_mobile_export_sha(body)}}
        members={_MOBILE_PWA_PICKER_FILE:body,_MOBILE_PWA_PICKER_RECEIPT:_mobile_export_json(receipt)}
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as z:
            for name,data in members.items():
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                info.external_attr=0o100600<<16
                z.writestr(info,data)
        content=stream.getvalue()
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            _gov_od_require(z.testzip() is None and z.namelist()==list(members)
                            and all(z.read(k)==v for k,v in members.items()),role+"_MEMBERS_HOLD")
        _write_mobile_lkg_view(folder,target,content,prefix=".candidate-pwa-",role=role)
    return {"result":"SYNTHETIC_PWA_HANDOFF_PASS",**_mobile_lkg_selection_details(state),"rows":len(rows),
            "state_sha256":expected,"portable_sha256":_mobile_export_sha(content),
            "picker_sha256":_mobile_export_sha(body),"source_gets":0,"real_activities":0,
            "publish_permitted":False,"release_state":HOLD}


def select_mobile_lab_lkg(bundle,bundle_pin,output,repo_root,action,expected,*,backup=None,manifest_pin=None):
    """Select or read back isolated LKG, optionally re-deriving it from a pinned backup.

    The backup manifest digest must come from outside the candidate ZIP. The
    SQLite-bound state is deliberately separate from the legacy bundle-only
    state; neither format implies live SQLite, phone, or release authority.
    """
    import fcntl
    _gov_od_require((action=="current" and expected=="EMPTY") or
                    (action in ("prior","reselect-current","readback") and _gov_od_digest(expected)),
                    "MOBILE_LKG_EXPECTED_STATE_HOLD")
    _gov_od_require((backup is None)==(manifest_pin is None),"MOBILE_LKG_BACKUP_PIN_REQUIRED_HOLD")
    _gov_od_require(action!="reselect-current" or backup is not None,"MOBILE_LKG_RESELECT_PROVENANCE_HOLD")
    target=_isolated_snapshot_path(output,repo_root,boundary_error="ISOLATED_OUTPUT_ONLY_HOLD")
    allowed=Path(repo_root).resolve()/"_isolated_review"
    label="eventradar-v3-g03-sqlite-lkg.json" if backup is not None else "eventradar-v3-g03-lkg.json"
    _gov_od_require(target.parent==allowed and target.name==label
        and Path(output).absolute()==target,"MOBILE_LKG_OUTPUT_HOLD")
    origin=_mobile_lab_backup_projection(backup,manifest_pin) if backup is not None else None
    states=_mobile_lkg_selectable_states(bundle,bundle_pin,origin)
    pending=None
    mutated=False
    if action=="current":
        allowed.mkdir(mode=0o700,exist_ok=True)
    folder=os.open(allowed,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        st=os.fstat(folder)
        _gov_od_require(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,
                        "MOBILE_LKG_PRIVATE_DIRECTORY_HOLD")
        # This is an advisory lock on a single isolated directory, not a formal
        # authority, a cross-host compare-and-swap, or a replacement for SQLite.
        fcntl.flock(folder,(fcntl.LOCK_SH if action=="readback" else fcntl.LOCK_EX)|fcntl.LOCK_NB)
        live=_mobile_lkg_read(folder,target.name)
        if action=="current":
            _gov_od_require(live is None,"MOBILE_LKG_ALREADY_EXISTS_HOLD")
        else:
            _gov_od_require(live is not None and _mobile_export_sha(live)==expected,
                            "MOBILE_LKG_PREDECESSOR_HOLD")
        selected=action
        if action=="readback":
            selected=next((key for key,body in states.items() if body==live),None)
            _gov_od_require(selected is not None,"MOBILE_LKG_READBACK_HOLD")
        else:
            if action=="reselect-current":
                _gov_od_require(live==states["prior"],"MOBILE_LKG_PRIOR_REQUIRED_HOLD")
                selected=_MOBILE_LKG_RESELECTED
            elif action=="prior":
                _gov_od_require(live==states["current"],"MOBILE_LKG_CURRENT_REQUIRED_HOLD")
            _gov_od_require(0<len(states[selected])<=16384,"MOBILE_LKG_PRIVATE_STATE_HOLD")
            name=".candidate-lkg-"+secrets.token_hex(16)
            part=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=folder)
            pending=name
            with os.fdopen(part,"wb") as f:
                f.write(states[selected])
                f.flush()
                os.fsync(f.fileno())
            if action=="current":
                os.link(pending,target.name,src_dir_fd=folder,dst_dir_fd=folder,follow_symlinks=False)
                mutated=True
                os.unlink(pending,dir_fd=folder)
            else:
                os.replace(pending,target.name,src_dir_fd=folder,dst_dir_fd=folder)
                mutated=True
            pending=None
            os.fsync(folder)
            _gov_od_require(_mobile_lkg_read(folder,target.name)==states[selected],"MOBILE_LKG_READBACK_HOLD")
    except (OSError,ValueError) as exc:
        if mutated:
            raise ValueError("MOBILE_LKG_COMMIT_UNCERTAIN_READBACK_REQUIRED") from exc
        raise
    finally:
        try:
            if pending is not None:
                os.unlink(pending,dir_fd=folder)
        finally:
            os.close(folder)
    result={"result":"SYNTHETIC_LKG_READBACK_PASS" if action=="readback" else "SYNTHETIC_LKG_SELECTION_PASS",
            **_mobile_lkg_selection_details(_ce_json(states[selected])),
            "state_sha256":_mobile_export_sha(states[selected]),"bundle_sha256":bundle_pin,
            "source_gets":0,"real_activities":0,"publish_permitted":False,"release_state":HOLD}
    if origin is not None:
        result["source_snapshot_proof"]=origin[1]
    return result


if __name__ == "__main__":
    raise SystemExit(main())
