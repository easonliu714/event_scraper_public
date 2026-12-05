"""Fixed KKTIX / ACCUPASS offline LIST->same-ID DETAIL review adapters.

Consumes only supplied, SHA-pinned local fixture bytes. Never requests a
website, accepts a formal field, writes a snapshot, or publishes activities.
Each adapter can be reused by the shared field evidence / isolated LKG Core.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urljoin, urlsplit
from bs4 import BeautifulSoup

SOURCES = {
    "kktix": ("kktix.com", "events"),
    "accupass": ("www.accupass.com", "event"),
    "twtc": ("twtc.com.tw", "exhibition_more.aspx"),
    "cksmh": ("event.culture.tw", "mocweb/reg/CKSMH/Detail.init.ctr"),
}
LIMIT = 2_000_000
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")


def _canonical_event_url(provider, href):
    """Keep exact event IDs; reuse #236 ACCUPASS discovery-query rules."""
    host, prefix = SOURCES[provider]
    if not isinstance(href, str) or not href or href.startswith("//"):
        return None
    try:
        url = urlsplit(urljoin("https://" + host + "/", href))
        if (url.scheme != "https" or url.hostname != host or url.port is not None
                or url.username is not None or url.password is not None
                or url.fragment):
            return None
        if provider == "cksmh":
            if url.path not in ("/mocweb/reg/CKSMH/Detail.init.ctr",
                                "/CKSMH/portal/Registration/C0103MAction"):
                return None
            query = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
            if len(query) != 1 or query[0][0] != "actId" or not re.fullmatch(
                    r"[0-9]{3,9}", query[0][1]):
                return None
            sid = query[0][1]
            return sid, "https://event.culture.tw" + url.path + "?actId=" + sid
        if provider == "twtc":
            if url.path != "/exhibition_more.aspx":
                return None
            query = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
            params = dict(query)
            if (len(query) != len(params) or set(params) - {"id", "p"}
                    or not re.fullmatch(r"[0-9]{2,12}", params.get("id", ""))
                    or params.get("p", "home") != "home"):
                return None
            sid = params["id"]
            return sid, "https://twtc.com.tw/exhibition_more.aspx?id=" + sid + "&p=home"
        if url.query:
            if provider != "accupass":
                return None
            # Port the exact observed key/value allowlist from #236
            # p30_ab_kktix_fuzhong_native.exact_detail (08167a0a).
            query = parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
            allowed = {"utm_campaign": "accu_e_", "utm_medium": "search_result_",
                       "utm_source": "web"}
            if (len(query) != len(set(k for k, _ in query))
                    or any(allowed.get(k) != v for k, v in query)):
                return None
        path = url.path.split("/")
        if len(path) != 3 or path[0] != "" or path[1] != prefix:
            return None
        sid = path[2]
        if not IDENTIFIER.fullmatch(sid):
            return None
        return sid, "https://" + host + "/" + prefix + "/" + sid
    except ValueError:
        return None


def _list_url(provider, receipt):
    """Only the known public LIST endpoints; retain legacy root fixtures."""
    root = "https://" + SOURCES[provider][0] + "/"
    observed = receipt.get("source_url") if isinstance(receipt, dict) else None
    allowed = {root, root + "search"} if provider == "accupass" else {root}
    if provider == "cksmh":
        allowed = {"https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr"}
    if provider == "twtc":
        allowed = {"https://twtc.com.tw/exhibition?p=home"}
    if provider == "accupass":
        # Indexed regional/category entrances, not proof of live coverage.
        # Exact allowlist only; no guessed pagination or arbitrary query keys.
        allowed.update(root + "?area=" + area for area in ("north", "center", "south"))
        allowed.update(root + "?area=north&channel=" + channel
                       for channel in ("1", "2", "3"))
    if not isinstance(observed, str) or observed not in allowed:
        raise ValueError("SOURCE_RECEIPT_PROVENANCE_HOLD")
    return observed

def _read_fixture(root, relative):
    """Fail closed on path traversal, symlinks, directories and oversized files."""
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("SOURCE_FIXTURE_PATH_HOLD")
    base = Path(root).resolve(strict=True)
    candidate = base / relative
    if not candidate.resolve().is_relative_to(base):
        raise ValueError("SOURCE_FIXTURE_PATH_HOLD")
    segment = base
    for part in Path(relative).parts:
        if part in (".", "..") or segment.joinpath(part).is_symlink():
            raise ValueError("SOURCE_FIXTURE_PATH_HOLD")
        segment = segment / part
    if not candidate.is_file() or candidate.stat().st_size > LIMIT:
        raise ValueError("SOURCE_FIXTURE_IO_HOLD")
    return candidate.read_bytes()


def _receipt(body, receipt, url):
    if (not isinstance(receipt, dict)
            or receipt.get("evidence_class") != "SEALED_OFFLINE_FIXTURE_ONLY"
            or receipt.get("source_url") != url
            or receipt.get("body_sha256") != hashlib.sha256(body).hexdigest()):
        raise ValueError("SOURCE_RECEIPT_PROVENANCE_HOLD")
    stamp = receipt.get("observed_at")
    try:
        observed = datetime.fromisoformat(stamp)
    except (ValueError, TypeError):
        raise ValueError("SOURCE_RECEIPT_TIME_HOLD") from None
    if observed.utcoffset() is None:
        raise ValueError("SOURCE_RECEIPT_TIME_HOLD")
    return stamp


def _twtc_list(body):
    """Port the verified L3-A title-cell/table contract, without the 39-row freeze.

    L3-A #11 a63baf94 / L4-A #13 b1651e6f: preserve period text, exact
    official detail ID and title ownership; conflicting IDs fail closed.
    """
    soup = BeautifulSoup(body, "html.parser")
    found = {}
    for tr in soup.find_all("tr"):
        cols = tr.find_all("td", recursive=False)
        if len(cols) < 3:
            continue
        period = " ".join(cols[0].stripped_strings)
        if not (re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}\s*[~～-]\s*[0-9]{1,2}/[0-9]{1,2}", period)
                or period == "延期未定"):
            continue
        title = " ".join(" ".join(x for x in cols[1].stripped_strings
                                  if x.strip().casefold() not in ("more", "詳情")).split())
        edges = {}
        for link in cols[1].find_all("a", href=True):
            href = link["href"]
            parsed = _canonical_event_url("twtc", href)
            if parsed is not None:
                sid, canonical = parsed
                edges.setdefault(sid, (canonical, set()))[1].add(
                    urljoin("https://twtc.com.tw/", href))
        # Unknown rows cannot be silently dropped from a claimed LIST.
        if len(edges) != 1 or len(title) < 4:
            raise ValueError("SOURCE_TWTC_LIST_IDENTITY_HOLD")
        sid, (canonical, urls) = next(iter(edges.items()))
        previous = found.get(sid)
        if previous and (previous["title"] != title or previous["period"] != period):
            raise ValueError("SOURCE_LIST_DUPLICATE_IDENTITY_HOLD")
        found[sid] = {"id": sid, "title": title, "url": canonical, "period": period,
                      "source_link_urls": sorted(urls | set(
                          previous["source_link_urls"] if previous else []))}
        if len(found) > 100:
            raise ValueError("SOURCE_TWTC_LIST_CAP_HOLD")
    return found


def _twtc_period_fields(article, card, sid, stamp, sha):
    """Reuse L4-A exact full-year period + LIST MM/DD parity, never infer year."""
    from datetime import date
    raw = card["period"]
    if raw == "延期未定":
        reason = "SOURCE_TWTC_POSTPONED_HOLD"
    else:
        matches = re.findall(
            r"展出日期\s*[:：]\s*(20[0-9]{2}/[0-9]{1,2}/[0-9]{1,2})\s*[~～-]\s*(20[0-9]{2}/[0-9]{1,2}/[0-9]{1,2})",
            " ".join(article.stripped_strings))
        reason = "SOURCE_TWTC_PERIOD_AMBIGUOUS_HOLD"
        if len(matches) == 1:
            try:
                start, end = [date(*map(int, x.split("/"))) for x in matches[0]]
                md = [tuple(map(int, x.split("/"))) for x in re.split(r"\s*[~～-]\s*", raw)]
                if start <= end and md == [(start.month, start.day), (end.month, end.day)]:
                    return {"activity_period": _field(
                        [start.isoformat(), end.isoformat()], "EXHIBITION_PERIOD", sid,
                        card["url"], stamp, sha, "REVIEW",
                        "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE")}
                reason = "SOURCE_TWTC_LIST_DETAIL_PERIOD_CONFLICT_HOLD"
            except ValueError:
                reason = "SOURCE_TWTC_INVALID_DATE_HOLD"
    return {"activity_period": _field(None, "UNKNOWN", sid, card["url"], stamp, sha,
                                        "HOLD", reason)}


def _cksmh_list(body):
    """Reuse L2-B actId/list-anchor ownership, not its one-shot network runner."""
    listing = "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr"
    soup = BeautifulSoup(body, "html.parser")
    found = {}
    for link in soup.find_all("a", href=True):
        href = urljoin(listing, link["href"])
        parsed = _canonical_event_url("cksmh", href)
        if parsed is None:
            continue
        sid, canonical = parsed
        title = " ".join(link.get_text(" ", strip=True).split())
        attr = " ".join((link.get("title") or "").split())
        if title in ("詳內容", "報名", "立即報名", "活動詳情", "詳細內容"):
            continue
        if title and attr and title != attr:
            raise ValueError("SOURCE_LIST_CARD_TITLE_CONFLICT_HOLD")
        title = title or attr
        if len(title) < 3 or len(title) > 300:
            continue
        if sid in found and (found[sid]["title"] != title or found[sid]["url"] != canonical):
            raise ValueError("SOURCE_LIST_DUPLICATE_IDENTITY_HOLD")
        found[sid] = {"id": sid, "title": title, "url": canonical,
                      "source_link_urls": [canonical]}
        if len(found) > 60:
            raise ValueError("SOURCE_CKSMH_LIST_CAP_HOLD")
    return found


def _cksmh_semantic_roles(page, title):
    """Port pure L4-C parser from #18 2656c43f, no historical GET or frozen count."""
    import unicodedata
    def short_title(text):
        s = " ".join(text.split())
        for suffix in ("圖片說明", "圖片描述", "圖片資訊"):
            if s.endswith(suffix):
                s = s[:-len(suffix)].rstrip()
        return s
    def normalize(text):
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(text))).casefold()

    SECTION_START = re.compile(r"場\s*次\s*資\s*料")
    SESSION_MARK = re.compile(r"場\s*次\s*[:：]")
    REG_MARK = re.compile(r"報\s*名\s*期\s*間")
    INTRO_MARK = re.compile(r"活動\s*內\s*容\s*介\s*紹")
    VENUE_MARK = re.compile(r"場\s*地\s*[:：]?")
    NEXT_INFO = re.compile(r"(?:名\s*額|講\s*師|名額剩|正取剩|報\s*名\s*期\s*間|場\s*次\s*介\s*紹)")
    FULL_RANGE = re.compile(
        r"(?P<d1>20\d{2}/\d{1,2}/\d{1,2})\s+"
        r"(?P<t1>\d{2}:\d{2})\s*[～~\-]\s*"
        r"(?P<d2>20\d{2}/\d{1,2}/\d{1,2})\s+"
        r"(?P<t2>\d{2}:\d{2})")
    HEADING_RANGE = re.compile(
        r"(?P<d>20\d{2}/\d{1,2}/\d{1,2})\s*"
        r"(?:[\(（]\s*[一二三四五六日天]\s*[\)）])?\s*"
        r"(?P<t1>\d{2}:?\d{2})\s*[～~\-]\s*(?P<t2>\d{2}:?\d{2})(?![/\d:])")
    DATEISH = re.compile(r"20\d{2}/\d{1,2}/\d{1,2}")


    def iso_time(s):
        if re.fullmatch(r"\d{4}",s):return s[:2]+":"+s[2:]
        if re.fullmatch(r"\d{2}:\d{2}",s):return s
        raise ValueError("INVALID_CLOCK")


    def date_pair(d1,t1,d2,t2):
        a=datetime.fromisoformat(d1.replace("/","-")+"T"+iso_time(t1))
        b=datetime.fromisoformat(d2.replace("/","-")+"T"+iso_time(t2))
        if b<a or (b-a).days>370:
            raise ValueError("TIME_REVERSED_OR_TOO_LONG")
        return {"start":a.isoformat(timespec="minutes"),"end":b.isoformat(timespec="minutes"),
                "timeZone":"Asia/Taipei"}


    def exact_one(values):
        """Require exactly one unique occurrence, not one arbitrary date from prose."""
        seen={(x["start"],x["end"]) for x in values}
        return values[0] if len(seen)==1 else None


    def occurrence(section):
        values=[]
        for m in FULL_RANGE.finditer(section):
            try:values.append(date_pair(m["d1"],m["t1"],m["d2"],m["t2"]))
            except ValueError:pass
        for m in HEADING_RANGE.finditer(section):
            try:values.append(date_pair(m["d"],m["t1"],m["d"],m["t2"]))
            except ValueError:pass
        return exact_one(values)


    def paragraphs(page):
        soup=BeautifulSoup(page,"html.parser")
        # NFKC normalizes fullwidth digits/whitespace while keeping content literal.
        return unicodedata.normalize("NFKC"," ".join(soup.stripped_strings))


    def parse_event(page,row):
        soup=BeautifulSoup(page,"html.parser")
        title=short_title(row["title"])
        exact=[normalize(x) for x in list(soup.stripped_strings)[:65]]
        if normalize(title) not in exact:
            return {"state":"HOLD_EVENT_TITLE_IDENTITY","sessions":[],"registrationWindows":[],
                    "eventDateStart":None,"eventDateEnd":None}
        whole=paragraphs(page)
        begin=SECTION_START.search(whole)
        if not begin:
            # No sessions: retain L4B date only if the role was a separate
            # uniquely actId-bound official listing PERIOD; it is not a session.
            return {"state":"NO_SESSION_SECTION","sessions":[],"registrationWindows":[],
                    "eventDateStart":None,"eventDateEnd":None}
        segment=whole[begin.end():]
        stop=INTRO_MARK.search(segment)
        if stop:segment=segment[:stop.start()]
        chunks=SESSION_MARK.split(segment)[1:]
        if len(chunks)>20:
            return {"state":"HOLD_SESSION_CAP","sessions":[],"registrationWindows":[]}
        sessions=[]
        registrations=[]
        warnings=[]
        for index,chunk in enumerate(chunks):
            mark=REG_MARK.search(chunk)
            header=chunk[:mark.start()] if mark else chunk
            # A bare '2026/10/16 ~ ...' after '報名期間' must never be used as EVENT.
            event=occurrence(header)
            if not event:
                warnings.append({"block":index+1,"reason":"EVENT_TIME_UNPROVEN"})
                continue
            # One session per explicit '場次:' block. No duplicate acts or borrowed dates.
            label=header[:240]
            if len(label)>180:label=label[:180]
            v=VENUE_MARK.search(chunk)
            venue=None
            if v:
                next_marker=NEXT_INFO.search(chunk,v.end())
                raw=chunk[v.end():next_marker.start() if next_marker else len(chunk)]
                raw=re.sub(r"\s+"," ",raw).strip()
                raw=re.sub(r"(?:名額剩|正取剩|名單|報名|登入).*$","",raw).strip()
                if 2<=len(raw)<=160:venue=raw
            entry={"ordinal":index+1,"title":label.strip(),"start":event["start"],
                   "end":event["end"],"timeZone":"Asia/Taipei",
                   "role":"OFFICIAL_EVENT_SESSION_TIME","venue":venue}
            if mark:
                # Registration window is captured separately and only after the
                # explicit label, in this SAME session block.
                regpart=chunk[mark.end():]
                matches=list(FULL_RANGE.finditer(regpart))
                rm=matches[0] if len(matches)==1 else None
                if rm:
                    try:
                        r=date_pair(rm["d1"],rm["t1"],rm["d2"],rm["t2"])
                        entry["registration"]={**r,"role":"OFFICIAL_REGISTRATION_WINDOW"}
                        registrations.append({**r,"sessionOrdinal":index+1,
                                              "role":"OFFICIAL_REGISTRATION_WINDOW"})
                    except ValueError:
                        warnings.append({"block":index+1,"reason":"REG_WINDOW_INVALID"})
            sessions.append(entry)
        # Extra date-like values in blocks lacking an event are not proof.
        if not sessions:
            return {"state":"HOLD_NO_OFFICIAL_EVENT_SESSION","sessions":[],
                    "registrationWindows":registrations,
                    "eventDateStart":None,"eventDateEnd":None,"warnings":warnings,
                    "sessionBlocks":len(chunks)}
        dates=sorted(x["start"][:10] for x in sessions)
        ends=sorted(x["end"][:10] for x in sessions)
        return {"state":"OFFICIAL_EVENT_SESSIONS_VERIFIED",
                "sessions":sessions,"registrationWindows":registrations,
                "eventDateStart":dates[0],"eventDateEnd":ends[-1],
                "eventTimeRole":"OFFICIAL_EVENT_SESSION_BOUNDS",
                "sessionBlocks":len(chunks),"warnings":warnings}
    return parse_event(page, {"title": title})


def _cksmh_role_fields(roles, card, sid, stamp, sha):
    """Explicit session/registration roles; never turn a list period into SHOW."""
    fields = {}
    sessions = roles.get("sessions", [])
    registrations = roles.get("registrationWindows", [])
    def evidence(value, role, reason):
        return _field(value, role if value is not None else "UNKNOWN", sid,
                      card["url"], stamp, sha, "REVIEW" if value is not None else "HOLD",
                      "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE" if value is not None else reason)
    # Partial blocks cannot prove complete occurrence bounds.
    complete = (roles["state"] == "OFFICIAL_EVENT_SESSIONS_VERIFIED"
                and len(sessions) == roles.get("sessionBlocks"))
    fields["sessions"] = evidence(sessions or None, "OFFICIAL_EVENT_SESSIONS",
                                  "SOURCE_CKSMH_SESSION_UNPROVEN_HOLD")
    fields["registration_windows"] = evidence(registrations or None,
        "OFFICIAL_REGISTRATION_WINDOWS", "SOURCE_CKSMH_REGISTRATION_UNPROVEN_HOLD")
    if complete:
        fields["show_start"] = evidence(min(x["start"] for x in sessions) + "+08:00",
                                        "EVENT_SHOW_START", "")
        venues = [x.get("venue") for x in sessions]
        if venues and all(venues) and len(set(venues)) == 1:
            fields["venue"] = evidence(venues[0], "EVENT_VENUE", "")
    return fields


def _owned_list(provider, body):
    if provider == "cksmh":
        return _cksmh_list(body)
    if provider == "twtc":
        return _twtc_list(body)
    soup = BeautifulSoup(body, "html.parser")
    found = {}
    for link in soup.select("a[href]"):
        parsed = _canonical_event_url(provider, link.get("href"))
        if parsed is None:
            continue
        sid, detail_url = parsed
        if provider == "kktix":
            name_node = link.select_one(".name")
        else:
            name_node = link.select_one("h3")
        # LIST card identity must not silently prefer a stale title
        # attribute over a conflicting rendered event heading. Both are
        # source-owned assertions and disagreement makes the ID untrusted.
        attribute_title = link.get("title")
        visible_title = (name_node.get_text(" ", strip=True)
                         if name_node else link.get_text(" ", strip=True))
        attribute_title = (" ".join(attribute_title.split())
                           if isinstance(attribute_title, str) else "")
        visible_title = " ".join(visible_title.split())
        if attribute_title and visible_title and attribute_title != visible_title:
            raise ValueError("SOURCE_LIST_CARD_TITLE_CONFLICT_HOLD")
        name = attribute_title or visible_title
        if not name or len(name) > 300:
            continue
        # Duplicate event IDs with conflicting titles must not override the
        # earlier source-owned identity.
        if sid in found and found[sid]["title"] != name:
            raise ValueError("SOURCE_LIST_DUPLICATE_IDENTITY_HOLD")
        # Keep the actual LIST edge distinct from canonical identity.
        link_url = urljoin("https://" + SOURCES[provider][0] + "/", link.get("href"))
        edges = set(found.get(sid, {}).get("source_link_urls", []))
        edges.add(link_url)
        found[sid] = {"id": sid, "title": name, "url": detail_url,
                      "source_link_urls": sorted(edges)}
    return found


def _field(value, role, sid, url, stamp, sha, decision, reason):
    return {"value": value, "role": role, "event_id": sid,
            "source_url": url, "observed_at": stamp,
            "source_body_sha256": sha, "decision": decision,
            "hold_reason": reason}



def _structured_event_fields(article, provider, sid, title, detail_url, stamp, sha):
    """Extract only unambiguous same-event JSON-LD startDate and venue as REVIEW.

    JSON-LD is untrusted archived HTML: no cross-event, timezone-naive,
    multiple Event, or incomplete venue inference is allowed.
    """
    # Keep each Event bound to its own JSON-LD document. An @id from a
    # different script is not evidence that the Event owns that Place.
    matches = []
    for node in article.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(node.string or node.get_text())
        except (ValueError, TypeError):
            continue
        # Archived schema.org pages commonly wrap Event nodes in @graph.
        # Inspect only the top-level graph (never arbitrary nested objects),
        # and require a single exact same-ID event before admitting fields.
        roots = data if isinstance(data, list) else [data]
        objects = []
        for root in roots:
            if not isinstance(root, dict):
                continue
            objects.append(root)
            graph = root.get("@graph")
            if isinstance(graph, list):
                objects.extend(node for node in graph if isinstance(node, dict))
        for obj in objects:
            kinds = obj.get("@type")
            if not (kinds == "Event" or
                    isinstance(kinds, list) and kinds.count("Event") == 1):
                continue
            parsed = _canonical_event_url(provider, obj.get("url"))
            if (parsed != (sid, detail_url)
                    or " ".join(str(obj.get("name", "")).split()) != title):
                continue
            matches.append((obj, objects))
    if len(matches) != 1:
        return {}
    obj, same_document_objects = matches[0]
    # A structurally invalid Event startDate invalidates this JSON-LD event
    # as a field-evidence source; do not retain a venue REVIEW from the same
    # malformed event while show_start is HOLD.
    start = obj.get("startDate")
    if not isinstance(start, str):
        return {}
    try:
        dt = datetime.fromisoformat(start)
    except ValueError:
        return {}
    if dt.utcoffset() is None:
        return {}
    fields = {"show_start": _field(
        start, "EVENT_SHOW_START", sid, detail_url, stamp, sha,
        "REVIEW", "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE")}
    # JSON-LD may reference a Place by @id in the same local @graph.
    # Resolve only one exact graph-local Place; never dereference remote URLs
    # or infer a venue from a different event or an ambiguous graph node.
    location = obj.get("location")
    if isinstance(location, dict) and set(location) == {"@id"}:
        reference = location.get("@id")
        places = []
        if isinstance(reference, str) and reference:
            for candidate in same_document_objects:
                kinds = candidate.get("@type")
                is_place = (kinds == "Place" or
                            isinstance(kinds, list) and kinds.count("Place") == 1)
                if (candidate is not obj and candidate.get("@id") == reference
                        and is_place):
                    places.append(candidate)
        if len(places) == 1:
            location = places[0]
        else:
            location = None
    # A graph-local Place may advertise multiple schema.org types; apply
    # the same exact Place predicate used when resolving its @id.
    location_kinds = location.get("@type") if isinstance(location, dict) else None
    if isinstance(location, dict) and (
            location_kinds == "Place" or
            isinstance(location_kinds, list) and location_kinds.count("Place") == 1):
        name = location.get("name")
        if isinstance(name, str) and 0 < len(name.strip()) <= 200:
            fields["venue"] = _field(
                " ".join(name.split()), "EVENT_VENUE", sid, detail_url,
                stamp, sha, "REVIEW", "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE")
    return fields


def _detail_title_from_jsonld(article, provider, sid, title, detail_url):
    """Use a unique same-ID JSON-LD Event as title identity when H1 is absent.

    This is an offline identity fallback, not a FIELD acceptance or a network
    lookup. Ambiguous or conflicting assertions remain HOLD.
    """
    matches = 0
    for script in article.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or script.get_text())
        except (ValueError, TypeError):
            continue
        roots = data if isinstance(data, list) else [data]
        for root in roots:
            if not isinstance(root, dict):
                continue
            objects = [root]
            if isinstance(root.get("@graph"), list):
                objects.extend(item for item in root["@graph"] if isinstance(item, dict))
            for obj in objects:
                kinds = obj.get("@type")
                if not (kinds == "Event" or
                        isinstance(kinds, list) and kinds.count("Event") == 1):
                    continue
                if _canonical_event_url(provider, obj.get("url")) != (sid, detail_url):
                    continue
                name = obj.get("name")
                if not isinstance(name, str) or " ".join(name.split()) != title:
                    return False
                matches += 1
    return matches == 1


def _sealed_list_union(provider, entries, fixture_root):
    """Union verified LIST observations without claiming provider completeness.

    Per-card page lineage is retained so a DETAIL receipt cannot borrow a
    discovery link from a different page while attributing the first page SHA.
    """
    cards, pages, failures, seen_urls = {}, [], {}, set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) != {"list_file", "list_receipt"}:
            raise ValueError("SOURCE_PARTITION_SCHEMA_HOLD")
        try:
            url = _list_url(provider, entry["list_receipt"])
            if url in seen_urls:
                raise ValueError("SOURCE_PARTITION_DUPLICATE_URL_HOLD")
            seen_urls.add(url)
            raw = _read_fixture(fixture_root, entry["list_file"])
            stamp = _receipt(raw, entry["list_receipt"], url)
            found = _owned_list(provider, raw)
        except (ValueError, OSError) as exc:
            if str(exc) == "SOURCE_PARTITION_DUPLICATE_URL_HOLD":
                raise
            failures[str(index)] = str(exc)
            continue
        if not found:
            failures[str(index)] = "SOURCE_EMPTY_LIST_HOLD"
            continue
        digest = hashlib.sha256(raw).hexdigest()
        pages.append({"list_url": url, "list_observed_at": stamp,
                      "list_body_sha256": digest,
                      "event_ids": sorted(found)})
        for sid, card in found.items():
            if sid in cards and cards[sid]["title"] != card["title"]:
                raise ValueError("SOURCE_LIST_DUPLICATE_IDENTITY_HOLD")
            target = cards.setdefault(sid, {**card, "list_observations": []})
            target["source_link_urls"] = sorted(set(target["source_link_urls"])
                                                 | set(card["source_link_urls"]))
            target["list_observations"].append({
                "list_url": url, "list_observed_at": stamp,
                "list_body_sha256": digest, "list_link_urls": card["source_link_urls"],
            })
    return cards, pages, failures


def replay_offline_sources(manifest, fixture_root):
    """Replay any nonempty subset of registered providers without network or publication."""
    if (not isinstance(manifest, dict) or set(manifest) != {"mode", "sources"}
            or manifest["mode"] != "SEALED_OFFLINE_REPLAY_ONLY"
            or not isinstance(manifest["sources"], dict)
            or not manifest["sources"]
            or not set(manifest["sources"]).issubset(SOURCES)):
        raise ValueError("SOURCE_DUAL_ADAPTER_MANIFEST_HOLD")
    rows, holds, states, listed = {}, {}, {}, {provider: [] for provider in SOURCES}
    partition_inventory = {}
    twtc_list_body_sha256 = None
    cksmh_list_body_sha256 = None
    for provider in SOURCES:
        if provider not in manifest["sources"]:
            # Not scheduled is not an empty or failed official LIST.
            # Keep prior sibling snapshots intact without claiming observation.
            states[provider] = "NOT_ATTEMPTED"
            continue
        entry = manifest["sources"][provider]
        if (not isinstance(entry, dict)
                or set(entry) not in ({"list_file", "list_receipt", "details"},
                                      {"lists", "details"})
                or not isinstance(entry["details"], dict)
                or len(entry["details"]) > 20):
            raise ValueError("SOURCE_ADAPTER_INPUT_SCHEMA_HOLD")
        multi = "lists" in entry
        if multi and (provider != "accupass" or not isinstance(entry["lists"], list)
                      or not entry["lists"] or len(entry["lists"]) > 100):
            raise ValueError("SOURCE_PARTITION_SCHEMA_HOLD")
        # Legacy whole-source manifests remain compatible. Regional URL inputs
        # and explicit multi-LIST manifests never imply full provider coverage.
        try:
            if multi:
                cards, pages, failures = _sealed_list_union(
                    provider, entry["lists"], fixture_root)
                partial = True
            else:
                list_url = _list_url(provider, entry["list_receipt"])
                raw = _read_fixture(fixture_root, entry["list_file"])
                list_stamp = _receipt(raw, entry["list_receipt"], list_url)
                cards = _owned_list(provider, raw)
                partial = provider in ("twtc", "cksmh") or (provider == "accupass" and bool(urlsplit(list_url).query))
                digest = hashlib.sha256(raw).hexdigest()
                if provider == "twtc":
                    twtc_list_body_sha256 = digest
                if provider == "cksmh":
                    cksmh_list_body_sha256 = digest
                pages = [{"list_url": list_url, "list_observed_at": list_stamp,
                          "list_body_sha256": digest, "event_ids": sorted(cards)}]
                failures = {}
                for card in cards.values():
                    card["list_observations"] = [{
                        "list_url": list_url, "list_observed_at": list_stamp,
                        "list_body_sha256": digest,
                        "list_link_urls": card["source_link_urls"],
                    }]
        except (ValueError, OSError) as exc:
            holds[provider] = str(exc)
            states[provider] = "HOLD_LIST"
            continue
        if partial:
            partition_inventory[provider] = {
                "coverage": "PARTIAL_NOT_PROVIDER_COMPLETE",
                "pages": pages, "failed_pages": failures,
                "event_ids": sorted(cards),
                "detail_backlog": sorted(set(cards) - set(entry["details"])),
                "detail_attempt_ids": sorted(entry["details"]),
            }
        if not cards:
            holds[provider] = "SOURCE_EMPTY_LIST_HOLD"
            states[provider] = "HOLD_EMPTY_LIST"
            continue
        states[provider] = "REVIEW_PARTITION_ONLY" if partial else "REVIEW_IDENTITY_ONLY"
        # A DETAIL HOLD may preserve an existing identity only if the latest
        # verified LIST still explicitly contains its provider-owned ID.
        listed[provider] = [provider + ":" + sid for sid in sorted(cards)]
        for sid in entry["details"]:
            if sid not in cards:
                raise ValueError("SOURCE_DETAIL_ID_NOT_IN_LIST_HOLD")
        for sid, card in cards.items():
            identity = provider + ":" + sid
            record = entry["details"].get(sid)
            if record is None:
                holds[identity] = "SOURCE_DETAIL_NOT_PROVIDED_HOLD"
                continue
            if (not isinstance(record, dict)
                    or set(record) != {"detail_file", "receipt"}):
                raise ValueError("SOURCE_DETAIL_SCHEMA_HOLD")
            try:
                detail = _read_fixture(fixture_root, record["detail_file"])
                # Bind bytes to their original observed URL, not a rewritten
                # canonical URL. A canonical fetch is also a valid LIST edge.
                receipt = record["receipt"]
                observed_url = receipt.get("source_url") if isinstance(receipt, dict) else None
                if (observed_url not in [card["url"], *card["source_link_urls"]]
                        or _canonical_event_url(provider, observed_url) != (sid, card["url"])):
                    raise ValueError("SOURCE_RECEIPT_PROVENANCE_HOLD")
                stamp = _receipt(detail, receipt, observed_url)
                # Choose the actual page bearing the observed edge; a
                # canonical URL may use any verified page containing this ID.
                page_evidence = next(
                    page for page in card["list_observations"]
                    if observed_url == card["url"] or observed_url in page["list_link_urls"])
                article = BeautifulSoup(detail, "html.parser")
                if provider == "cksmh":
                    roles = _cksmh_semantic_roles(detail, card["title"])
                    if roles["state"] == "HOLD_EVENT_TITLE_IDENTITY":
                        raise ValueError("SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD")
                    actual = card["title"]
                else:
                    # TWTC L4-A uses exact H1/H2/H3 title parity (not page-wide text).
                    if provider == "twtc":
                        heads = [node for node in article.select("h1,h2,h3")
                                 if " ".join(node.get_text(" ", strip=True).split()) == card["title"]]
                        if len(heads) != 1:
                            raise ValueError("SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD")
                    else:
                        heads = [node for node in article.select("h1")
                                 if node.get_text(" ", strip=True)]
                    if len(heads) > 1:
                        raise ValueError("SOURCE_DETAIL_TITLE_AMBIGUOUS_HOLD")
                    if heads:
                        actual = " ".join(heads[0].get_text(" ", strip=True).split())
                        if actual != card["title"]:
                            raise ValueError("SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD")
                    else:
                        # Some archived event pages render the visible title via
                        # client JS. Only a unique same-ID Event assertion may
                        # supply offline identity; never trust arbitrary metadata.
                        if not _detail_title_from_jsonld(
                                article, provider, sid, card["title"], card["url"]):
                            raise ValueError("SOURCE_DETAIL_TITLE_AMBIGUOUS_HOLD")
                        actual = card["title"]
            except (ValueError, OSError) as exc:
                holds[identity] = str(exc)
                continue
            sha = hashlib.sha256(detail).hexdigest()
            fields = {"title": _field(
                actual, "EVENT_TITLE", sid, card["url"], stamp, sha,
                "REVIEW", "SOURCE_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE")}
            for name in ("date", "show_start", "price", "venue", "image"):
                fields[name] = _field(
                    None, "UNKNOWN", sid, card["url"], stamp, sha,
                    "HOLD", "SOURCE_FIELD_ROLE_NOT_VERIFIED")
            if provider == "twtc":
                fields.update(_twtc_period_fields(article, card, sid, stamp, sha))
            elif provider == "cksmh":
                fields.update(_cksmh_role_fields(roles, card, sid, stamp, sha))
            else:
                fields.update(_structured_event_fields(article, provider, sid, actual, card["url"], stamp, sha))
            rows[identity] = {
                "identity": identity, "source_namespace": provider,
                "event_id": sid, "detail_source_url": card["url"],
                "archive_evidence_current": False,
                "source_evidence": {
                    **page_evidence,
                    "detail_observed_url": observed_url,
                },
                "fields": fields, "decision": "REVIEW_ONLY_NO_FIELD_ACCEPTANCE",
            }
    for provider, inventory in partition_inventory.items():
        inventory["detail_backlog"] = [
            sid for sid in inventory["event_ids"] if provider + ":" + sid not in rows]
    return {
        "kind": "MULTI_SOURCE_OFFLINE_FIELD_EVIDENCE_V1",
        "scope": "SEALED_OFFLINE_REPLAY_ONLY",
        "records": rows, "holds": holds, "source_states": states,
        "listed_identities": listed,
        "counts": {"review_identities": len(rows), "sources": len(manifest["sources"])},
        "partition_inventory": partition_inventory,
        **({"twtc_list_body_sha256": twtc_list_body_sha256} if twtc_list_body_sha256 else {}),
        **({"cksmh_list_body_sha256": cksmh_list_body_sha256} if cksmh_list_body_sha256 else {}),
        "new_official_get": 0, "accepted_fields": 0, "published": 0,
        "release_state": "HARD_HOLD_NO_PUBLICATION",
    }


# Shared Candidate/Core integration: the existing provenance validator is reused
# rather than introducing a second, weaker field admission contract.
def _validate_tpac_archive_candidate(row):
    """TPAC historical archive authority, distinct from current LIVE evidence."""
    ev = row.get("tpac_archive_evidence")
    catalog, sid = row.get("source_namespace"), row.get("event_id")
    if (catalog not in ("program", "event") or not isinstance(sid, str)
            or not re.fullmatch(r"[1-9][0-9]{0,9}", sid)
            or row.get("identity") != "tpac:" + catalog + ":" + sid
            or row.get("detail_source_url") != "https://tpac.org.taipei/" + catalog + "/" + sid
            or row.get("source_current") is not False
            or not isinstance(ev, dict)
            or set(ev) != {"inventory_sha256", "list_source_url", "list_body_sha256",
                          "archive_detail_current"}
            or ev["list_source_url"] != "https://tpac.org.taipei/" + catalog
            or type(ev["archive_detail_current"]) is not bool
            or any(not isinstance(ev[k], str) or not re.fullmatch(r"[0-9a-f]{64}", ev[k])
                   for k in ("inventory_sha256", "list_body_sha256"))
            or "source_evidence" in row):
        raise ValueError("SOURCE_TPAC_ARCHIVE_AUTHORITY_HOLD")
    fields, held = row.get("fields"), row.get("held_fields")
    allowed = {"title": {"EVENT_TITLE"}, "show_start": {"EVENT_SHOW_START"},
               "show_count": {"SOURCE_SHOW_COUNT"},
               "show_times": {"SOURCE_SHOW_STARTS"},
               "open_hours": {"OPEN_HOURS"},
               "category": {"SOURCE_EVENT_CATEGORY"},
               "description": {"EVENT_DESCRIPTION"},
               "image": {"EVENT_IMAGE"},
               "activity_period": {"ACTIVITY_PERIOD", "EXHIBITION_PERIOD"},
               "venue": {"EVENT_VENUE_SPACE"},
               "price": {"EVENT_ADVERTISED_PRICE_RANGE_NTD", "EVENT_GENERAL_ADMISSION_PRICE_RANGE"}}
    if (not isinstance(fields, dict) or not isinstance(held, dict)
            or set(fields) & set(held)
            or set(fields) | set(held) not in ({"title", "date", "show_start", "show_count",
                                          "activity_period", "price", "venue", "description", "image"},
                                         {"title", "date", "show_start", "show_count", "show_times",
                                          "activity_period", "price", "venue", "description", "image"},
                                         {"title", "date", "show_start", "show_count", "show_times",
                                          "activity_period", "price", "venue", "description", "image", "open_hours"},
                                         {"title", "date", "show_start", "show_count", "show_times",
                                          "activity_period", "price", "venue", "description", "image", "open_hours", "category"})
            or (bool(fields) != ev["archive_detail_current"])
            or (fields and "title" not in fields)):
        raise ValueError("SOURCE_TPAC_ARCHIVE_FIELD_HOLD")
    from scripts.p30_tpac_multi_event_refresh import (_valid_archived_venue_price,
                                                     _validate_archived_show_times,
                                                     _validate_archived_open_hours,
                                                     _valid_archived_content)
    _validate_archived_show_times(fields)
    _validate_archived_open_hours(fields, catalog)
    for name, field in fields.items():
        if (not isinstance(field, dict) or field.get("role") not in allowed.get(name, set())
                or field.get("value") is None
                or field.get("event_id") != sid
                or field.get("source_url") != row["detail_source_url"]
                or field.get("decision") != "REVIEW_ONLY_NOT_ACCEPTED"
                or field.get("hold_reason") != "ARCHIVED_FIELD_REQUIRES_INDEPENDENT_ACCEPTANCE"
                or not isinstance(field.get("source_body_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", field["source_body_sha256"])):
            raise ValueError("SOURCE_TPAC_ARCHIVE_FIELD_HOLD")
        if name in ("venue", "price") and not _valid_archived_venue_price(
                name, field["role"], field["value"], catalog):
            raise ValueError("SOURCE_TPAC_ARCHIVE_FIELD_HOLD")
        if name in ("category", "description", "image") and not _valid_archived_content(
                name, field["role"], field["value"], catalog):
            raise ValueError("SOURCE_TPAC_ARCHIVE_CONTENT_FIELD_HOLD")
        try:
            if datetime.fromisoformat(field["observed_at"]).utcoffset() is None:
                raise ValueError("naive")
        except (TypeError, ValueError, KeyError):
            raise ValueError("SOURCE_TPAC_ARCHIVE_FIELD_HOLD") from None
    for field in held.values():
        if (not isinstance(field, dict) or field.get("role") != "UNKNOWN"
                or field.get("decision") != "HOLD" or field.get("value") is not None):
            raise ValueError("SOURCE_TPAC_ARCHIVE_FIELD_HOLD")


def _tpac_archive_rows(repo_root, expected_inventory_sha):
    """Import only an exact existing archive inventory via the established parser/Core."""
    from scripts.p30_tpac_multi_event_refresh import (
        load_detail_inventory, build_archived_field_review_export,
        build_archived_field_candidate_delta, _validate_archived_candidate_snapshot_row)
    if (not isinstance(expected_inventory_sha, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_inventory_sha)):
        raise ValueError("SOURCE_TPAC_ARCHIVE_EXPECTED_SHA_HOLD")
    archive_root = Path(repo_root).resolve() / "_isolated_archive_replay"
    if any(p.is_symlink() for p in (archive_root, archive_root / "_isolated_review",
                                    archive_root / "_isolated_review" / "tpac")):
        raise ValueError("SOURCE_TPAC_ARCHIVE_PATH_HOLD")
    inventory, actual = load_detail_inventory(archive_root)
    if actual != expected_inventory_sha or not inventory["items"]:
        raise ValueError("SOURCE_TPAC_ARCHIVE_INVENTORY_CAS_HOLD")
    ledger = build_archived_field_review_export(inventory, actual)
    delta = build_archived_field_candidate_delta(dict(ledger, records={}), ledger)
    rows = delta["candidates"]
    for identity, row in rows.items():
        original = ledger["records"][identity]
        # Current within the historical archive is NOT current official HTTP.
        row["source_current"] = False
        row["tpac_archive_evidence"] = {
            "inventory_sha256": actual,
            "list_source_url": original["list_source_url"],
            "list_body_sha256": original["list_body_sha256"],
            "archive_detail_current": original["archive_evidence_current"],
        }
        _validate_archived_candidate_snapshot_row(identity, row, "SOURCE_TPAC_ARCHIVE_CORE_HOLD")
        _validate_tpac_archive_candidate(row)
    return rows


def _validate_source_evidence(row):
    """Validate new URL lineage while retaining legacy sealed snapshots."""
    if row.get("source_namespace") in ("program", "event") or "tpac_archive_evidence" in row:
        _validate_tpac_archive_candidate(row)
        return
    if "source_evidence" not in row:
        return
    evidence = row["source_evidence"]
    provider, canonical = row["source_namespace"], row["detail_source_url"]
    expected = (row["event_id"], canonical)
    if (not isinstance(evidence, dict)
            or set(evidence) != {"list_url", "list_observed_at", "list_body_sha256",
                                 "list_link_urls", "detail_observed_url"}
            or not isinstance(evidence["list_body_sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", evidence["list_body_sha256"]) is None
            or not isinstance(evidence["list_link_urls"], list)
            or not evidence["list_link_urls"]
            or any(not isinstance(url, str) or not url.startswith("https://")
                   or _canonical_event_url(provider, url) != expected
                   for url in evidence["list_link_urls"])
            or evidence["detail_observed_url"] not in [canonical, *evidence["list_link_urls"]]
            or _canonical_event_url(provider, evidence["detail_observed_url"]) != expected):
        raise ValueError("SOURCE_CANDIDATE_SOURCE_EVIDENCE_HOLD")
    _list_url(provider, {"source_url": evidence["list_url"]})
    try:
        stamp = datetime.fromisoformat(evidence["list_observed_at"])
        if stamp.utcoffset() is None:
            raise ValueError("naive")
    except (ValueError, TypeError):
        raise ValueError("SOURCE_CANDIDATE_SOURCE_EVIDENCE_HOLD") from None


def _candidate_rows(report):
    from scripts.p30_tpac_multi_event_refresh import _validate_archived_candidate_snapshot_row
    if (not isinstance(report, dict)
            or report.get("kind") != "MULTI_SOURCE_OFFLINE_FIELD_EVIDENCE_V1"
            or report.get("scope") != "SEALED_OFFLINE_REPLAY_ONLY"
            or report.get("release_state") != "HARD_HOLD_NO_PUBLICATION"
            or report.get("new_official_get") != 0
            or report.get("accepted_fields") != 0 or report.get("published") != 0
            or not isinstance(report.get("records"), dict)
            or not isinstance(report.get("holds"), dict)
            or not isinstance(report.get("source_states"), dict)
            or set(report["source_states"]) != set(SOURCES)
            or any(state not in ("REVIEW_IDENTITY_ONLY", "REVIEW_PARTITION_ONLY", "HOLD_LIST",
                                 "HOLD_EMPTY_LIST", "NOT_ATTEMPTED")
                   for state in report["source_states"].values())
            or not isinstance(report.get("listed_identities"), dict)
            or set(report["listed_identities"]) != set(SOURCES)
            or any(not isinstance(report["listed_identities"][provider], list)
                   or len(set(report["listed_identities"][provider])) !=
                       len(report["listed_identities"][provider])
                   or any(not isinstance(identity, str)
                          or not identity.startswith(provider + ":")
                          or not IDENTIFIER.fullmatch(identity[len(provider) + 1:])
                          for identity in report["listed_identities"][provider])
                   for provider in SOURCES)
            or any(report["source_states"][provider] not in ("REVIEW_IDENTITY_ONLY", "REVIEW_PARTITION_ONLY")
                   and report["listed_identities"][provider]
                   for provider in SOURCES)):
        raise ValueError("SOURCE_CANDIDATE_AUTHORITY_HOLD")
    rows = {}
    for identity, record in sorted(report["records"].items()):
        if (not isinstance(record, dict)
                or identity != record.get("identity")
                or record.get("source_namespace") not in SOURCES
                or identity != record["source_namespace"] + ":" + str(record.get("event_id"))
                or record.get("archive_evidence_current") is not False
                or record.get("decision") != "REVIEW_ONLY_NO_FIELD_ACCEPTANCE"
                or not isinstance(record.get("fields"), dict)):
            raise ValueError("SOURCE_CANDIDATE_IDENTITY_HOLD")
        provider = record["source_namespace"]
        if (report["source_states"][provider] not in ("REVIEW_IDENTITY_ONLY", "REVIEW_PARTITION_ONLY")
                or identity not in report["listed_identities"][provider]
                or identity in report["holds"]):
            raise ValueError("SOURCE_CANDIDATE_IDENTITY_HOLD")
        url = _canonical_event_url(record["source_namespace"], record.get("detail_source_url"))
        if url is None or url[0] != record["event_id"] or url[1] != record["detail_source_url"]:
            raise ValueError("SOURCE_CANDIDATE_SOURCE_URL_HOLD")
        accepted, held = {}, {}
        for name, field in sorted(record["fields"].items()):
            if (not isinstance(field, dict) or field.get("event_id") != record["event_id"]
                    or field.get("source_url") != url[1]
                    or not isinstance(field.get("observed_at"), str)
                    or not isinstance(field.get("source_body_sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", field["source_body_sha256"]) is None
                    or not isinstance(field.get("hold_reason"), str)
                    or not field["hold_reason"]):
                raise ValueError("SOURCE_CANDIDATE_FIELD_PROVENANCE_HOLD")
            if field.get("decision") == "REVIEW" and field.get("value") is not None:
                accepted[name] = dict(field, decision="REVIEW_ONLY_NOT_ACCEPTED")
            elif field.get("decision") == "HOLD" and field.get("value") is None:
                held[name] = dict(field)
            else:
                raise ValueError("SOURCE_CANDIDATE_FIELD_AUTHORITY_HOLD")
        row = {"identity": identity, "source_namespace": record["source_namespace"],
               "event_id": record["event_id"], "detail_source_url": url[1],
               "fields": accepted, "held_fields": held, "source_current": False,
               "decision": "ISOLATED_REVIEW_CANDIDATE_ONLY"}
        # Keep observed source URL and canonical event identity separate
        # through CAS and restart, without promoting archive authority.
        if "source_evidence" in record:
            row["source_evidence"] = record["source_evidence"]
            _validate_source_evidence(row)
        _validate_archived_candidate_snapshot_row(identity, row, "SOURCE_CANDIDATE_CORE_HOLD")
        rows[identity] = row
    return rows


def _candidate_canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def _partition_page_index(pages, provider="accupass"):
    """Content-addressed page receipts, never a claim of full coverage."""
    if not isinstance(pages, list):
        raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    index = {}
    for page in pages:
        if (not isinstance(page, dict)
                or set(page) != {"list_url", "list_observed_at", "list_body_sha256", "event_ids"}
                or not isinstance(page["list_body_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", page["list_body_sha256"])
                or not isinstance(page["event_ids"], list)
                or not page["event_ids"]
                or any(not isinstance(sid, str) or not IDENTIFIER.fullmatch(sid)
                       for sid in page["event_ids"])
                or page["event_ids"] != sorted(set(page["event_ids"]))):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
        _list_url(provider, {"source_url": page["list_url"]})
        try:
            if datetime.fromisoformat(page["list_observed_at"]).utcoffset() is None:
                raise ValueError("naive")
        except (ValueError, TypeError):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD") from None
        key = hashlib.sha256(_candidate_canonical(page)).hexdigest()
        index[key] = page
    return index


def _partition_report_pages(report, provider="accupass"):
    inventories = report.get("partition_inventory", {})
    if not isinstance(inventories, dict) or set(inventories) - {"accupass", "twtc", "cksmh"}:
        raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    item = inventories.get(provider)
    if item is None:
        if report["source_states"][provider] == "REVIEW_PARTITION_ONLY":
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
        return {}
    if (not isinstance(item, dict)
            or item.get("coverage") != "PARTIAL_NOT_PROVIDER_COMPLETE"
            or not isinstance(item.get("failed_pages"), dict)):
        raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    # Empty or unreadable observations must never replace historical receipts.
    if report["source_states"][provider] != "REVIEW_PARTITION_ONLY":
        return {}
    pages = _partition_page_index(item.get("pages"), provider)
    ids = sorted({sid for page in pages.values() for sid in page["event_ids"]})
    if (not ids or item.get("event_ids") != ids
            or report["listed_identities"][provider] != [provider + ":" + sid for sid in ids]
            or item.get("detail_backlog") !=
                [sid for sid in ids if provider + ":" + sid not in report["records"]]):
        raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    attempted = item.get("detail_attempt_ids")
    if (not isinstance(attempted, list)
            or any(not isinstance(sid, str) or sid not in ids for sid in attempted)
            or attempted != sorted(set(attempted)) or len(attempted) > 20):
        raise ValueError("SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD")
    expected = [sid for sid in ids if provider + ":" + sid in report["records"]
                or report["holds"].get(provider + ":" + sid)
                    != "SOURCE_DETAIL_NOT_PROVIDED_HOLD"]
    if attempted != expected:
        raise ValueError("SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD")
    return pages


def _page_binds_row(page, row):
    evidence = row.get("source_evidence", {})
    return (row.get("event_id") in page["event_ids"]
            and all(evidence.get(k) == page[k] for k in
                    ("list_url", "list_observed_at", "list_body_sha256")))


def _partition_ledger(pages, rows, attempts=None, provider="accupass"):
    """Persist all discovered IDs, page receipts and completion in one CAS."""
    ids = sorted({sid for page in pages.values() for sid in page["event_ids"]})
    items = {}
    for sid in ids:
        refs = sorted(key for key, page in pages.items() if sid in page["event_ids"])
        row = rows.get(provider + ":" + sid, {})
        title = row.get("fields", {}).get("title")
        complete = (isinstance(title, dict)
                    and title.get("decision") == "REVIEW_ONLY_NOT_ACCEPTED"
                    and any(_page_binds_row(pages[key], row) for key in refs))
        items[sid] = {
            "page_keys": refs,
            "status": "DETAIL_REVIEW_ONLY" if complete else "PENDING_DETAIL",
            "detail_body_sha256": title["source_body_sha256"] if complete else None,
        }
    ledger = {"coverage": "PARTIAL_NOT_PROVIDER_COMPLETE",
              "pages": pages, "items": items,
              "detail_backlog": [sid for sid, item in items.items()
                                 if item["status"] == "PENDING_DETAIL"]}
    # Legacy V1 snapshots (no attempt journal) remain readable/rollbackable.
    # New snapshots count only explicitly supplied DETAIL replay attempts.
    if attempts is not None:
        if not isinstance(attempts, dict) or set(attempts) - set(items):
            raise ValueError("SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD")
        for sid, attempt in attempts.items():
            if (not isinstance(attempt, dict)
                    or set(attempt) != {"count", "last_outcome"}
                    or type(attempt["count"]) is not int or attempt["count"] < 1
                    or attempt["last_outcome"] not in _PARTITION_ATTEMPT_OUTCOMES):
                raise ValueError("SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD")
        ledger["detail_attempts"] = attempts
        ledger["detail_backlog"].sort(key=lambda sid: (
            attempts.get(sid, {}).get("count", 0), sid))
    return ledger


_PARTITION_ATTEMPT_OUTCOMES = {
    "DETAIL_REVIEW_ONLY",
    "SOURCE_FIXTURE_IO_HOLD",
    "SOURCE_FIXTURE_PATH_HOLD",
    "SOURCE_RECEIPT_PROVENANCE_HOLD",
    "SOURCE_RECEIPT_TIME_HOLD",
    "SOURCE_DETAIL_TITLE_AMBIGUOUS_HOLD",
    "SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD",
}


def _advance_partition_attempts(prior, report, incoming_pages, provider="accupass"):
    """Count committed offline attempts, not absent DETAIL or live requests."""
    attempts = dict(prior)
    if not incoming_pages:
        return attempts
    for sid in report["partition_inventory"][provider]["detail_attempt_ids"]:
        identity = provider + ":" + sid
        outcome = ("DETAIL_REVIEW_ONLY" if identity in report["records"]
                   else report["holds"].get(identity))
        if outcome not in _PARTITION_ATTEMPT_OUTCOMES:
            raise ValueError("SOURCE_PARTITION_ATTEMPT_SCHEMA_HOLD")
        attempts[sid] = {
            "count": attempts.get(sid, {}).get("count", 0) + 1,
            "last_outcome": outcome,
        }
    return attempts


def _partition_ledgers(snapshot):
    """Read legacy ACCUPASS flat ledger or source-isolated envelope."""
    if "partition_inventory" not in snapshot:
        return {}
    raw = snapshot["partition_inventory"]
    if not isinstance(raw, dict):
        raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    if set(raw) == {"providers"}:
        ledgers = raw["providers"]
        if (not isinstance(ledgers, dict) or not ledgers
                or set(ledgers) - {"accupass", "twtc", "cksmh"}):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    else:
        ledgers = {"accupass": raw}
    for provider, ledger in ledgers.items():
        if not isinstance(ledger, dict) or not isinstance(ledger.get("pages"), dict):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
        pages = _partition_page_index(list(ledger["pages"].values()), provider)
        if (not pages or pages != ledger["pages"]
                or _partition_ledger(pages, snapshot["candidates"],
                                     ledger.get("detail_attempts"), provider) != ledger):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    return ledgers


def _validate_partition_ledger(snapshot, provider="accupass"):
    return _partition_ledgers(snapshot).get(provider, {}).get("pages", {})


def select_partition_pending(snapshot, limit=20, provider="accupass"):
    """Least-attempted pending IDs per source; no cross-source ID collisions."""
    ledgers = _partition_ledgers(snapshot)
    if type(limit) is not int or not 0 <= limit <= 20:
        raise ValueError("SOURCE_PARTITION_SELECTION_LIMIT_HOLD")
    if provider not in ("accupass", "twtc", "cksmh"):
        raise ValueError("SOURCE_PARTITION_PROVIDER_HOLD")
    return ledgers.get(provider, {}).get("detail_backlog", [])[:limit]


def commit_offline_candidate_lkg(report, root, expected_sha=None, *,
                                 tpac_archive_root=None, tpac_inventory_sha=None):
    """Non-destructive, locked CAS of provider-namespaced Candidate ledgers.

    Failed source replays retain their prior candidate, never replace it with
    an empty source result. Historical versions remain available for rollback.
    """
    import os
    import tempfile
    from scripts.p30_tpac_multi_event_refresh import (
        _isolated_writer_lock, _validate_archived_candidate_snapshot_row)
    if (isinstance(report, dict)
            and isinstance(report.get("source_states"), dict)
            and isinstance(report.get("listed_identities"), dict)
            and set(report["source_states"]) == set(report["listed_identities"])
                and set(report["source_states"]) in ({"kktix", "accupass"},
                                                     {"kktix", "accupass", "twtc"})):
        missing = set(SOURCES) - set(report["source_states"])
        report = dict(report, source_states={**report["source_states"],
                                            **{p: "NOT_ATTEMPTED" for p in missing}},
                      listed_identities={**report["listed_identities"],
                                         **{p: [] for p in missing}})
    rows = _candidate_rows(report)
    incoming_by_provider = {p: _partition_report_pages(report, p)
                            for p in ("accupass", "twtc", "cksmh")}
    incoming_pages = incoming_by_provider["accupass"]
    if (tpac_archive_root is None) != (tpac_inventory_sha is None):
        raise ValueError("SOURCE_TPAC_ARCHIVE_ARGUMENT_HOLD")
    tpac_rows = (_tpac_archive_rows(tpac_archive_root, tpac_inventory_sha)
                 if tpac_archive_root is not None else {})
    rows.update(tpac_rows)
    # A successful DETAIL must point at a verified page in this partition run.
    for identity, row in rows.items():
        source_pages = incoming_by_provider.get(row["source_namespace"], {})
        if (source_pages
                and not any(_page_binds_row(page, row) for page in source_pages.values())):
            raise ValueError("SOURCE_PARTITION_LEDGER_SCHEMA_HOLD")
    if expected_sha is not None and not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        raise ValueError("SOURCE_CANDIDATE_EXPECTED_SHA_HOLD")
    root = Path(root).resolve()
    directory = root / "_isolated_multi_source_candidates"
    if directory.is_symlink():
        raise ValueError("SOURCE_CANDIDATE_SYMLINK_HOLD")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "candidate_lkg.json"
    if target.is_symlink():
        raise ValueError("SOURCE_CANDIDATE_SYMLINK_HOLD")
    with _isolated_writer_lock(directory / ".candidate.lock", "SOURCE_CANDIDATE_WRITER_HOLD"):
        prior = target.read_bytes() if target.exists() else None
        actual = hashlib.sha256(prior).hexdigest() if prior is not None else None
        if actual != expected_sha:
            raise ValueError("SOURCE_CANDIDATE_CAS_HOLD")
        prior_pages, prior_ledgers = {}, {}
        if prior is not None:
            try:
                old = json.loads(prior)
                if (_candidate_canonical(old) != prior
                        or old.get("kind") != "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1"
                        or old.get("release_state") != "HARD_HOLD_NO_PUBLICATION"
                        or old.get("accepted_fields") != 0 or old.get("published") != 0
                        or not isinstance(old.get("candidates"), dict)):
                    raise ValueError("SOURCE_CANDIDATE_PRIOR_CORRUPT_HOLD")
                prior_ledgers = _partition_ledgers(old)
                prior_pages = prior_ledgers.get("accupass", {}).get("pages", {})
                for identity, row in old["candidates"].items():
                    _validate_archived_candidate_snapshot_row(
                        identity, row, "SOURCE_CANDIDATE_PRIOR_FIELD_HOLD")
                    _validate_source_evidence(row)
                    provider = row["source_namespace"]
                    if identity in rows:
                        if any(row.get(k) != rows[identity].get(k) for k in
                               ("source_namespace", "event_id", "detail_source_url")):
                            raise ValueError("SOURCE_CANDIDATE_IDENTITY_SWAP_HOLD")
                    elif provider in ("program", "event"):
                        # A different provider's replay must not erase TPAC.
                        # An explicit TPAC import may not drop an existing ID.
                        if tpac_rows:
                            raise ValueError("SOURCE_TPAC_ARCHIVE_DESTRUCTIVE_REMOVAL_HOLD")
                        rows[identity] = row
                    elif (report["source_states"][provider] == "REVIEW_PARTITION_ONLY"
                          and identity not in report["listed_identities"][provider]):
                        # An unobserved identity is not a removed event. Prior
                        # archive authority remains historical, never current.
                        rows[identity] = row
                    elif (provider in ("twtc", "cksmh")
                          and identity in report["listed_identities"][provider]
                          and report["holds"].get(identity) == "SOURCE_DETAIL_NOT_PROVIDED_HOLD"
                          and any(_page_binds_row(page, row)
                                  for page in incoming_by_provider[provider].values())):
                        # Same sealed list, subsequent bounded DETAIL batch:
                        # absence of a supplied body is not a new failure.
                        rows[identity] = row
                    elif report["source_states"][provider] in (
                            "REVIEW_IDENTITY_ONLY", "REVIEW_PARTITION_ONLY"):
                        # A healthy LIST may include a known ID whose DETAIL
                        # is absent/invalid. It is not a deletion: retain the
                        # identity and immutable historical provenance, but
                        # withdraw *all* old REVIEW values from current use.
                        # A missing ID from the verified LIST still fails closed.
                        held_reason = report["holds"].get(identity)
                        # Replaying the identical archived LIST to drain a
                        # later batch is not a fresh failed DETAIL observation.
                        # Keep an already reviewed row only for known receipts.
                        if (provider == "accupass" and incoming_pages
                                and held_reason == "SOURCE_DETAIL_NOT_PROVIDED_HOLD"
                                and row.get("fields", {}).get("title")
                                and any(_page_binds_row(page, row) for page in prior_pages.values())
                                and {key for key, page in incoming_pages.items()
                                     if row["event_id"] in page["event_ids"]}
                                and all(key in prior_pages for key, page in incoming_pages.items()
                                        if row["event_id"] in page["event_ids"])):
                            rows[identity] = row
                            continue
                        allowed = {
                            "SOURCE_DETAIL_NOT_PROVIDED_HOLD",
                            "SOURCE_FIXTURE_IO_HOLD",
                            "SOURCE_FIXTURE_PATH_HOLD",
                            "SOURCE_RECEIPT_PROVENANCE_HOLD",
                            "SOURCE_RECEIPT_TIME_HOLD",
                            "SOURCE_DETAIL_TITLE_AMBIGUOUS_HOLD",
                            "SOURCE_LIST_DETAIL_TITLE_PARITY_HOLD",
                        }
                        if (identity not in report["listed_identities"][provider]
                                or held_reason not in allowed):
                            raise ValueError("SOURCE_CANDIDATE_DESTRUCTIVE_REMOVAL_HOLD")
                        pending = dict(row)
                        pending["fields"] = {}
                        pending["held_fields"] = {
                            name: {**field, "value": None,
                                   "role": "UNKNOWN", "decision": "HOLD",
                                   "hold_reason": held_reason}
                            for name, field in {**row["held_fields"], **row["fields"]}.items()
                        }
                        pending["detail_replay_hold_reason"] = held_reason
                        _validate_archived_candidate_snapshot_row(
                            identity, pending, "SOURCE_CANDIDATE_DETAIL_HOLD")
                        rows[identity] = pending
                    else:
                        rows[identity] = row
            except (TypeError, UnicodeError, json.JSONDecodeError) as exc:
                raise ValueError("SOURCE_CANDIDATE_PRIOR_CORRUPT_HOLD") from exc
        ledgers = {}
        for provider, new_pages in incoming_by_provider.items():
            old_ledger = prior_ledgers.get(provider, {})
            merged = {**old_ledger.get("pages", {}), **new_pages}
            if merged:
                attempts = _advance_partition_attempts(
                    old_ledger.get("detail_attempts", {}), report, new_pages, provider)
                ledgers[provider] = _partition_ledger(merged, rows, attempts, provider)
        if not rows and not ledgers:
            raise ValueError("SOURCE_CANDIDATE_EMPTY_HOLD")
        snapshot = {"kind": "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1",
                    "candidates": rows, "release_state": "HARD_HOLD_NO_PUBLICATION",
                    "accepted_fields": 0, "published": 0}
        if ledgers:
            # Preserve the legacy ACCUPASS-only wire format.
            snapshot["partition_inventory"] = (ledgers["accupass"]
                if set(ledgers) == {"accupass"} else {"providers": ledgers})
        payload = _candidate_canonical(snapshot)
        digest = hashlib.sha256(payload).hexdigest()
        versions = directory / "versions"
        if versions.is_symlink():
            raise ValueError("SOURCE_CANDIDATE_SYMLINK_HOLD")
        versions.mkdir(exist_ok=True)
        # Keep immutable version files for an explicit CAS-controlled rollback.
        version = versions / (digest + ".json")
        if version.is_symlink():
            raise ValueError("SOURCE_CANDIDATE_SYMLINK_HOLD")
        if version.exists():
            if version.read_bytes() != payload:
                raise ValueError("SOURCE_CANDIDATE_VERSION_COLLISION_HOLD")
        else:
            with version.open("xb") as out:
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=directory, prefix=".candidate-",
                                             delete=False) as out:
                temp = Path(out.name)
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, target)
            temp = None
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return {"sha256": digest, "events": len(rows),
                "decision": "ISOLATED_MULTI_SOURCE_CANDIDATE_COMMITTED_NOT_FORMAL",
                "accepted_fields": 0, "published": 0,
                **({"pending_details": len(ledgers.get("accupass", {}).get("detail_backlog", [])),
                    "next_detail_ids": select_partition_pending(snapshot),
                    **({"pending_by_provider": {p: len(l["detail_backlog"]) for p,l in ledgers.items()},
                        "next_by_provider": {p: select_partition_pending(snapshot, provider=p)
                                             for p in ledgers}}
                       if set(ledgers) - {"accupass"} else {})}
                   if ledgers else {})}


def load_offline_candidate_lkg(root, expected_sha):
    """Restart readback validates both canonical bytes and shared Core fields."""
    from scripts.p30_tpac_multi_event_refresh import _validate_archived_candidate_snapshot_row
    if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        raise ValueError("SOURCE_CANDIDATE_READ_SHA_HOLD")
    directory = Path(root).resolve() / "_isolated_multi_source_candidates"
    target = directory / "candidate_lkg.json"
    if directory.is_symlink() or target.is_symlink() or not target.is_file():
        raise ValueError("SOURCE_CANDIDATE_READ_PATH_HOLD")
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("SOURCE_CANDIDATE_READ_CAS_HOLD")
    try:
        snapshot = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise ValueError("SOURCE_CANDIDATE_READ_SCHEMA_HOLD") from exc
    if (_candidate_canonical(snapshot) != raw
            or set(snapshot) not in ({"kind", "candidates", "release_state",
                                     "accepted_fields", "published"},
                                    {"kind", "candidates", "release_state",
                                     "accepted_fields", "published", "partition_inventory"})
            or snapshot["kind"] != "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1"
            or snapshot["release_state"] != "HARD_HOLD_NO_PUBLICATION"
            or snapshot["accepted_fields"] != 0 or snapshot["published"] != 0
            or not isinstance(snapshot["candidates"], dict)):
        raise ValueError("SOURCE_CANDIDATE_READ_SCHEMA_HOLD")
    for identity, row in snapshot["candidates"].items():
        _validate_archived_candidate_snapshot_row(identity, row, "SOURCE_CANDIDATE_READ_FIELD_HOLD")
        _validate_source_evidence(row)
    _validate_partition_ledger(snapshot)
    return snapshot


def rollback_offline_candidate_lkg(root, archived_sha, expected_current_sha):
    """Restore an archived version only after exact current-state CAS."""
    directory = Path(root).resolve() / "_isolated_multi_source_candidates"
    version = directory / "versions" / (archived_sha + ".json")
    if (not isinstance(archived_sha, str)
            or not re.fullmatch(r"[0-9a-f]{64}", archived_sha)
            or directory.is_symlink() or version.is_symlink() or not version.is_file()):
        raise ValueError("SOURCE_CANDIDATE_ROLLBACK_VERSION_HOLD")
    raw = version.read_bytes()
    if hashlib.sha256(raw).hexdigest() != archived_sha:
        raise ValueError("SOURCE_CANDIDATE_ROLLBACK_HASH_HOLD")
    historical = json.loads(raw)
    # Reuse the normal admission path, without trusting historical filenames.
    report = {"kind": "MULTI_SOURCE_OFFLINE_FIELD_EVIDENCE_V1",
              "scope": "SEALED_OFFLINE_REPLAY_ONLY",
              "records": {}, "source_states": {p: "HOLD_LIST" for p in SOURCES},
              "new_official_get": 0, "accepted_fields": 0, "published": 0,
              "release_state": "HARD_HOLD_NO_PUBLICATION"}
    from scripts.p30_tpac_multi_event_refresh import _isolated_writer_lock
    import os
    import tempfile
    with _isolated_writer_lock(directory / ".candidate.lock", "SOURCE_CANDIDATE_WRITER_HOLD"):
        target = directory / "candidate_lkg.json"
        if target.is_symlink() or not target.is_file():
            raise ValueError("SOURCE_CANDIDATE_ROLLBACK_PATH_HOLD")
        current = target.read_bytes()
        if hashlib.sha256(current).hexdigest() != expected_current_sha:
            raise ValueError("SOURCE_CANDIDATE_ROLLBACK_CAS_HOLD")
        load_offline_candidate_lkg(root, expected_current_sha)
        if (_candidate_canonical(historical) != raw
                or historical.get("kind") != "MULTI_SOURCE_ISOLATED_CANDIDATE_LKG_V1"
                or historical.get("release_state") != "HARD_HOLD_NO_PUBLICATION"
                or historical.get("accepted_fields") != 0 or historical.get("published") != 0):
            raise ValueError("SOURCE_CANDIDATE_ROLLBACK_SCHEMA_HOLD")
        from scripts.p30_tpac_multi_event_refresh import _validate_archived_candidate_snapshot_row
        for identity, row in historical["candidates"].items():
            _validate_archived_candidate_snapshot_row(identity, row, "SOURCE_CANDIDATE_ROLLBACK_FIELD_HOLD")
            _validate_source_evidence(row)
        _validate_partition_ledger(historical)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=directory, prefix=".rollback-", delete=False) as out:
                temp = Path(out.name)
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, target)
            temp = None
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
    return {"sha256": archived_sha, "decision": "ISOLATED_ROLLBACK_NOT_FORMAL"}

def build_partition_archive_batch(snapshot, archive_index, fixture_root, limit=20):
    """Resolve the next fair batch from existing, SHA-pinned offline bytes.

    The index is reusable across CAS versions; the caller must load the exact
    current snapshot. It is a locator, not a source authority or permission
    to fetch. Only page receipts already present in the ledger are admitted.
    """
    kinds = {"ACCUPASS_SEALED_ARCHIVE_INDEX_V1": "accupass",
             "TWTC_SEALED_ARCHIVE_INDEX_V1": "twtc",
             "CKSMH_SEALED_ARCHIVE_INDEX_V1": "cksmh"}
    provider = kinds.get(archive_index.get("kind")) if isinstance(archive_index, dict) else None
    if provider is None:
        raise ValueError("SOURCE_ARCHIVE_INDEX_SCHEMA_HOLD")
    selected = select_partition_pending(snapshot, limit, provider)
    if not selected:
        raise ValueError("SOURCE_ARCHIVE_NO_PENDING_HOLD")
    if (not isinstance(archive_index, dict)
            or set(archive_index) != {"kind", "lists", "details"}
            or not isinstance(archive_index["lists"], list)
            or not 0 < len(archive_index["lists"]) <= 100
            or not isinstance(archive_index["details"], dict)
            or any(not isinstance(sid, str) or not IDENTIFIER.fullmatch(sid)
                   for sid in archive_index["details"])):
        raise ValueError("SOURCE_ARCHIVE_INDEX_SCHEMA_HOLD")

    ledger = _partition_ledgers(snapshot)[provider]
    ledger_pages = ledger["pages"]
    indexed, seen_urls = {}, set()
    # Verify every supplied LIST against its real bytes, parsed IDs, and the
    # exact previously admitted page receipt. A filename alone proves nothing.
    for entry in archive_index["lists"]:
        if not isinstance(entry, dict) or set(entry) != {"list_file", "list_receipt"}:
            raise ValueError("SOURCE_ARCHIVE_INDEX_SCHEMA_HOLD")
        url = _list_url(provider, entry["list_receipt"])
        raw = _read_fixture(fixture_root, entry["list_file"])
        stamp = _receipt(raw, entry["list_receipt"], url)
        cards = _owned_list(provider, raw)
        page = {"list_url": url, "list_observed_at": stamp,
                "list_body_sha256": hashlib.sha256(raw).hexdigest(),
                "event_ids": sorted(cards)}
        key = hashlib.sha256(_candidate_canonical(page)).hexdigest()
        if key not in ledger_pages or ledger_pages[key] != page:
            raise ValueError("SOURCE_ARCHIVE_PAGE_NOT_IN_LEDGER_HOLD")
        # The existing replay contract permits one observation per LIST URL.
        # A conflicting archive version cannot be silently substituted.
        if url in seen_urls:
            raise ValueError("SOURCE_ARCHIVE_DUPLICATE_PAGE_URL_HOLD")
        seen_urls.add(url)
        indexed[key] = (entry, cards)

    lists, details, used = [], {}, set()
    for sid in selected:
        record = archive_index["details"].get(sid)
        if record is None:
            raise ValueError("SOURCE_ARCHIVE_DETAIL_MISSING_HOLD:" + sid)
        if not isinstance(record, dict) or set(record) != {"detail_file", "receipt"}:
            raise ValueError("SOURCE_ARCHIVE_INDEX_SCHEMA_HOLD")
        receipt = record["receipt"]
        url = receipt.get("source_url") if isinstance(receipt, dict) else None
        parsed = _canonical_event_url(provider, url)
        if parsed is None or parsed[0] != sid:
            raise ValueError("SOURCE_RECEIPT_PROVENANCE_HOLD")
        canonical = parsed[1]
        # Select only a real archived LIST edge bearing this event and observed
        # URL. Preserve the original tracked URL rather than inventing a link.
        matching = [key for key in ledger["items"][sid]["page_keys"]
                    if key in indexed and sid in indexed[key][1]
                    and canonical == indexed[key][1][sid]["url"]
                    and url in [canonical, *indexed[key][1][sid]["source_link_urls"]]]
        if not matching:
            raise ValueError("SOURCE_ARCHIVE_LIST_MISSING_HOLD:" + sid)
        key = matching[0]
        if key not in used:
            lists.append(indexed[key][0])
            used.add(key)
        raw = _read_fixture(fixture_root, record["detail_file"])
        _receipt(raw, receipt, url)
        details[sid] = record

    # Validate cross-page identity conflicts with the established union code.
    # No second event parser, no network, and no mutation during planning.
    if provider != "accupass":
        if len(lists) != 1:
            raise ValueError("SOURCE_ARCHIVE_BATCH_LIST_HOLD")
        return {"mode": "SEALED_OFFLINE_REPLAY_ONLY", "sources": {
            provider: {**lists[0], "details": details}}}
    cards, _, failures = _sealed_list_union(provider, lists, fixture_root)
    if failures or not set(selected).issubset(cards):
        raise ValueError("SOURCE_ARCHIVE_BATCH_LIST_HOLD")
    return {"mode": "SEALED_OFFLINE_REPLAY_ONLY", "sources": {
        provider: {"lists": lists, "details": details}}}


def project_tpac_archive_preview(root, expected_sha):
    """Read exact shared CAS and reuse the existing L7 PWA REVIEW normalizer.

    Only TPAC sealed, same-ID DETAIL rows are exported; other provider fixture
    siblings and pending LIST-only rows are intentionally excluded. No writes,
    new GETs, accepted fields, or availability assertion.
    """
    from scripts.p30_candidate_review_pipeline import build_candidate_dataset
    snapshot = load_offline_candidate_lkg(root, expected_sha)
    inputs, provenance = [], {}
    for identity, row in sorted(snapshot["candidates"].items()):
        if not identity.startswith("tpac:"):
            continue
        _validate_tpac_archive_candidate(row)
        if not row["tpac_archive_evidence"]["archive_detail_current"]:
            continue
        fields = row["fields"]
        title = fields["title"]
        url, stamp, sha = row["detail_source_url"], title["observed_at"], title["source_body_sha256"]
        if any(f["observed_at"] != stamp or f["source_body_sha256"] != sha
               for f in fields.values()):
            raise ValueError("TPAC_PREVIEW_MIXED_DETAIL_RECEIPT_HOLD")
        namespace, sid = row["source_namespace"], row["event_id"]
        raw = {"title": title["value"], "url": url,
               "platform": "臺北表演藝術中心", "type": "其他", "scraped_at": stamp,
               "_candidate": {"scope": "CANDIDATE_PREVIEW_ONLY",
                   "decision": "REVIEW_WITH_HOLD", "record_id": identity,
                   "platform_id": "tpac", "source_event_id": namespace + ":" + sid,
                   "source_class": "ARCHIVED_OFFLINE_REVIEW_ONLY",
                   "sources": [url], "hold_reasons": [
                       "HISTORICAL_ARCHIVE_NOT_CURRENT_OFFICIAL_DATA",
                       "INDEPENDENT_FIELD_ACCEPTANCE_REQUIRED",
                       "NOT_TICKET_AVAILABILITY"],
                   "field_evidence": {}, "published": False,
                   "golden_accepted": False, "formal_field_pass": False}}
        meta = raw["_candidate"]
        def display(key, value, role):
            raw[key] = value
            meta["field_evidence"][key] = {"value": value, "role": role,
                "source": url, "observed_at": stamp, "decision": "REVIEW"}
        if "category" in fields:
            raw["type"] = fields["category"]["value"]
        else:
            meta["hold_reasons"].append("OFFICIAL_CATEGORY_NOT_PROVEN")
        if "description" in fields:
            display("description", fields["description"]["value"], "EVENT_DESCRIPTION")
        else:
            meta["hold_reasons"].append("OFFICIAL_DESCRIPTION_NOT_PROVEN")
        period = fields.get("activity_period")
        show = fields.get("show_start")
        if period:
            display("date", " ～ ".join(period["value"]), "VENUE_EVENT_DATE")
        elif show:
            display("date", datetime.fromisoformat(show["value"]).strftime("%Y-%m-%d %H:%M"),
                    "EVENT_DATE")
        if "venue" in fields:
            value = fields["venue"]["value"]
            display("location", value if value.startswith(raw["platform"]) else
                    raw["platform"] + "／" + value, "EVENT_VENUE")
        else:
            meta["hold_reasons"].append("EVENT_VENUE_SPACE_NOT_PROVEN")
        if "price" in fields:
            receipt = fields["price"]
            low, high = receipt["value"]
            label = "一般票：" if receipt["role"] == "EVENT_GENERAL_ADMISSION_PRICE_RANGE" else "官網票價："
            display("price", label + (f"NT${low:,}" if low == high else f"NT${low:,}–{high:,}"),
                    "EVENT_ADMISSION_PRICE")
        else:
            meta["hold_reasons"].append("OFFICIAL_PRICE_NOT_PROVEN")
        inputs.append(raw)
        provenance[identity] = {"candidate_snapshot_sha256": expected_sha,
            "historical_only": True, "source_fields": fields,
            "held_fields": row["held_fields"]}
    if not inputs or len(inputs) > 500:
        raise ValueError("TPAC_PREVIEW_EMPTY_OR_CAP_HOLD")
    preview, report = build_candidate_dataset(inputs)
    if report["rejectedRows"] or len(preview) != len(inputs):
        raise ValueError("TPAC_PREVIEW_NORMALIZER_HOLD")
    # Retain source roles/SHA alongside the existing UI-compatible receipts.
    # Detail evidence is an allowlisted projection, never arbitrary HTML.
    for raw, normalized in zip(inputs, preview):
        meta = normalized["_candidate"]
        if any(normalized[key] != raw[key] for key in ("date", "location", "price", "description", "type") if key in raw):
            raise ValueError("TPAC_PREVIEW_FIELD_LOSS_HOLD")
        source = provenance[meta["record_id"]]
        meta["archive_provenance"] = source
        original = source["source_fields"]
        # The generic L7 normalizer intentionally drops unvalidated images.
        # Restore only the exact validated TPAC hero receipt; existing L8
        # candidateReviewImage enforces same-event source and REVIEW.
        if "image" in original:
            receipt = original["image"]
            normalized["img_url"] = receipt["value"]
            meta["image_evidence"] = {"role": "EVENT_IMAGE", "image_url": receipt["value"],
                "source": normalized["url"], "observed_at": receipt["observed_at"],
                "decision": "REVIEW"}
        else:
            meta["hold_reasons"].append("OFFICIAL_HERO_NOT_PROVEN")
        detail = []
        for key, label, role in (("show_start", "首場開始（歷史）", "EVENT_DATE"),
                                  ("activity_period", "活動期間（歷史）", "VENUE_EVENT_DATE"),
                                  ("venue", "官方場地（歷史）", "EVENT_VENUE"),
                                  ("price", "官網票價（歷史）", "VENUE_ADVERTISED_PRICE")):
            if key in original:
                value = original[key]["value"]
                if key == "price":
                    value = normalized["price"]
                elif key == "activity_period":
                    value = " ～ ".join(value)
                elif key == "show_start":
                    value = datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M")
                detail.append({"label": label, "role": role, "value": value,
                    "source": normalized["url"], "observed_at": original[key]["observed_at"],
                    "decision": "REVIEW"})
        # Existing PWA detail receipts allow <=500 chars and 16 blocks.
        # Chunk the complete list without changing UI or claiming ticket inventory.
        if "show_times" in original:
            times = original["show_times"]
            values = times["value"]
            for offset in range(0, len(values), 10):
                chunk = values[offset:offset+10]
                detail.append({"label": f"官方場次（歷史） {offset+1}–{offset+len(chunk)}／{len(values)}",
                    "role": "EVENT_DATE",
                    "value": "、".join(datetime.fromisoformat(v).strftime("%Y-%m-%d %H:%M") for v in chunk),
                    "source": normalized["url"], "observed_at": times["observed_at"],
                    "decision": "REVIEW"})
        if "open_hours" in original:
            hours = original["open_hours"]
            v = hours["value"]
            detail.append({"label": "展覽開放時間（歷史）", "role": "OPEN_HOURS",
                "value": f"每日 {v['start']}～翌日 {v['end']}（休展異動依官方公告）",
                "source": normalized["url"], "observed_at": hours["observed_at"],
                "decision": "REVIEW"})
            for notice in v["source_notices"]:
                detail.append({"label": "展覽時間例外（歷史公告）", "role": "OPEN_HOURS",
                    "value": notice, "source": normalized["url"],
                    "observed_at": hours["observed_at"], "decision": "REVIEW"})
        meta["detail_evidence"] = detail
    return preview



def review_venue_native_capture(capture, fixture_root):
    """Bridge caller-supplied native response bytes into the existing REVIEW parser.

    This does NOT authenticate the executor, grant GET, or certify LIVE provenance.
    Keep the original transport receipt in the report; the legacy fixture receipt
    is merely an internal replay projection, never a replacement for it.
    """
    if (not isinstance(capture, dict) or set(capture) != {"kind", "provider", "list", "details"}
            or capture["kind"] != "VENUE_NATIVE_CAPTURE_REVIEW_V1"
            or capture["provider"] not in ("twtc", "cksmh")
            or not isinstance(capture["details"], dict) or len(capture["details"]) > 1):
        raise ValueError("VENUE_NATIVE_CAPTURE_SCHEMA_HOLD")
    provider = capture["provider"]

    def checked(record, sid=None):
        if (not isinstance(record, dict) or set(record) != {"body_file", "receipt"}
                or not isinstance(record["receipt"], dict)):
            raise ValueError("VENUE_NATIVE_CAPTURE_SCHEMA_HOLD")
        r = record["receipt"]
        if (set(r) != {"requested_url", "final_url", "http_status", "content_type",
                       "observed_at", "body_sha256", "run_id", "executor_id"}
                or type(r["http_status"]) is not int or r["http_status"] != 200
                or type(r["content_type"]) is not str
                or r["content_type"].split(";")[0].strip().lower() != "text/html"
                or any(type(r[k]) is not str or not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", r[k])
                    for k in ("run_id", "executor_id"))):
            raise ValueError("VENUE_NATIVE_TRANSPORT_RECEIPT_HOLD")
        requested, final = r["requested_url"], r["final_url"]
        # Strict no-redirect first capture: canonicalization is not evidence
        # of a response at the requested URL.
        if type(requested) is not str or requested != final:
            raise ValueError("VENUE_NATIVE_REDIRECT_HOLD")
        if sid is None:
            _list_url(provider, {"source_url": requested})
        else:
            parsed = _canonical_event_url(provider, requested)
            if parsed is None or parsed[0] != sid:
                raise ValueError("VENUE_NATIVE_DETAIL_ID_HOLD")
        raw = _read_fixture(fixture_root, record["body_file"])
        if not raw:
            raise ValueError("VENUE_NATIVE_EMPTY_BODY_HOLD")
        replay_receipt = {"evidence_class": "SEALED_OFFLINE_FIXTURE_ONLY",
                          "source_url": requested, "observed_at": r["observed_at"],
                          "body_sha256": r["body_sha256"]}
        _receipt(raw, replay_receipt, requested)
        return raw, replay_receipt

    raw_list, list_receipt = checked(capture["list"])
    cards = _owned_list(provider, raw_list)
    if not cards:
        raise ValueError("VENUE_NATIVE_EMPTY_LIST_HOLD")
    details = {}
    list_native = capture["list"]["receipt"]
    for sid, record in capture["details"].items():
        if sid not in cards:
            raise ValueError("VENUE_NATIVE_DETAIL_NOT_IN_LIST_HOLD")
        _, receipt = checked(record, sid)
        native = record["receipt"]
        if (native["run_id"] != list_native["run_id"]
                or native["executor_id"] != list_native["executor_id"]
                or datetime.fromisoformat(native["observed_at"]) <
                   datetime.fromisoformat(list_native["observed_at"])):
            raise ValueError("VENUE_NATIVE_CAPTURE_RUN_OR_TIME_HOLD")
        details[sid] = {"detail_file": record["body_file"], "receipt": receipt}
    report = replay_offline_sources({"mode": "SEALED_OFFLINE_REPLAY_ONLY", "sources": {
        provider: {"list_file": capture["list"]["body_file"],
                   "list_receipt": list_receipt, "details": details}}}, fixture_root)
    # Native receipt review cannot enter the generic fixture Candidate CAS.
    report["scope"] = "VENUE_NATIVE_CAPTURE_REVIEW_ONLY"
    report["native_capture_review"] = {
        "provider": provider, "list_receipt": dict(list_native),
        "detail_receipts": {sid: dict(record["receipt"])
                            for sid, record in capture["details"].items()},
        "executor_provenance": "UNVERIFIED_CALLER_SUPPLIED",
        "native_get_allowed": False, "formal_publish_allowed": False,
        "candidate_commit_allowed": False,
    }
    return report



# Source routing is independent of event identity and of native execution grants.
# These are documented discovery candidates, not live-verified endpoints.
CKSMH_SOURCE_ROUTES = (
    ("cksmh_moc_open_data", "OFFICIAL_JSON",
     "https://cloud.culture.tw/frontsite/trans/SearchShowAction.do?method=doFindTypeJ&category=all",
     "https://data.gov.tw/dataset/6478"),
    ("cksmh_venue_site", "OFFICIAL_VENUE_HTML",
     "https://www.cksmh.gov.tw/", "https://www.cksmh.gov.tw/"),
    ("cksmh_registration", "OFFICIAL_REGISTRATION_HTML",
     "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr",
     "https://event.culture.tw/CKSMH"),
)


def evaluate_source_admission(*, robots_status, robots_rules_allow=None,
                              terms_review=None, independent_scope=False,
                              claim_verified=False, budget_verified=False,
                              host_stop=False):
    """Policy decision only, never a transport capability or publication grant.

    RFC 9309 distinguishes unavailable robots from unreachable servers. The
    project deliberately keeps 401/403/429, redirects and ambiguous errors
    stricter than the RFC. Every new source still needs independent authority.
    """
    def result(state, reason):
        return {"decision": state, "reason": reason,
                "native_get_allowed": False, "formal_publish_allowed": False,
                "candidate_commit_allowed": False}

    if host_stop is not False or (type(robots_status) is int and
                                 robots_status in (401, 403, 429)):
        return result("STOP", "HOST_OR_HTTP_ACCESS_STOP")
    if terms_review == "DENIED" or robots_rules_allow is False:
        return result("STOP", "SOURCE_RULE_DENIED")
    if type(robots_status) is not int or robots_status not in (200, 404):
        return result("HOLD", "ROBOTS_UNREACHABLE_OR_UNVERIFIED")
    if robots_status == 200 and robots_rules_allow is not True:
        return result("HOLD", "ROBOTS_RULES_NOT_VERIFIED")
    if terms_review != "VERIFIED_COMPATIBLE":
        return result("REVIEW", "ROBOTS_UNAVAILABLE_TERMS_REVIEW_REQUIRED"
                      if robots_status == 404 else "TERMS_REVIEW_REQUIRED")
    if not all(x is True for x in (independent_scope, claim_verified, budget_verified)):
        return result("REVIEW", "INDEPENDENT_SCOPE_CLAIM_BUDGET_REQUIRED")
    return result("ELIGIBLE_FOR_CONTROLLED_ADMISSION_REVIEW",
                  "ROBOTS_UNAVAILABLE_404_NOT_DENIAL" if robots_status == 404
                  else "ROBOTS_RULES_COMPATIBLE")


def plan_cksmh_source_routes(stopped_hosts=()):
    """Select discovery priorities without carrying approval across hosts."""
    stopped = set(stopped_hosts)
    return {"kind": "CKSMH_SOURCE_ROUTING_REVIEW_V1", "routes": [
        {"source_id": sid, "format": fmt, "entry_url": url, "documentation_url": doc,
         "host": urlsplit(url).hostname, "priority": index + 1,
         "decision": "HOST_STOP" if urlsplit(url).hostname in stopped
                     else "DISCOVERY_REVIEW_REQUIRED",
         "native_get_allowed": False, "scope_authorization": "NOT_GRANTED"}
        for index, (sid, fmt, url, doc) in enumerate(CKSMH_SOURCE_ROUTES)],
        "new_official_get": 0, "published": 0,
        "release_state": "HARD_HOLD_NO_PUBLICATION"}


def replay_cksmh_open_data(raw, *, expected_sha256, observed_at):
    """Replay dataset 6478 JSON bytes, preserving UID and per-session provenance.

    Exact venue names only; an organizer/title mention is not venue evidence.
    No cross-source merge, inferred price, independent FIELD or LKG authority.
    """
    url = CKSMH_SOURCE_ROUTES[0][2]
    if (type(raw) is not bytes or not 0 < len(raw) <= 20_000_000
            or type(expected_sha256) is not str
            or hashlib.sha256(raw).hexdigest() != expected_sha256):
        raise ValueError("CKSMH_OPEN_DATA_SHA_OR_SIZE_HOLD")
    try:
        stamp = datetime.fromisoformat(observed_at)
        if stamp.utcoffset() is None:
            raise ValueError("offset")
        rows = json.loads(raw)
    except (ValueError, TypeError, UnicodeError):
        raise ValueError("CKSMH_OPEN_DATA_SCHEMA_HOLD") from None
    if type(rows) is not list or len(rows) > 100_000:
        raise ValueError("CKSMH_OPEN_DATA_SCHEMA_HOLD")
    records, holds, seen = {}, {}, set()
    venues = ("國立中正紀念堂", "中正紀念堂", "國立中正紀念堂管理處")

    def owned_venue(value):
        if type(value) is not str:
            return False
        name = value.strip()
        # Match the venue itself or explicit named hall, never arbitrary substring.
        return any(name == v or re.fullmatch(re.escape(v) +
                   r"(?:[／/・－—：: 　]|[（(])[^\r\n]{1,80}", name) for v in venues)

    def field(value, role, uid):
        return {"value": value, "role": role, "event_id": uid, "source_url": url,
                "observed_at": observed_at, "source_body_sha256": expected_sha256,
                "decision": "REVIEW", "hold_reason": "INDEPENDENT_FIELD_NOT_ACCEPTED"}

    for row in rows:
        if type(row) is not dict:
            raise ValueError("CKSMH_OPEN_DATA_ROW_HOLD")
        uid = row.get("UID")
        if type(uid) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", uid):
            raise ValueError("CKSMH_OPEN_DATA_UID_HOLD")
        if uid in seen:
            # Never silently overwrite the same UID, including conflicting venues.
            records.pop("cksmh_moc_open_data:" + uid, None)
            holds[uid] = "DUPLICATE_UID_HOLD"
            continue
        seen.add(uid)
        sessions = row.get("showInfo", row.get("showinfo"))
        if type(sessions) is not list:
            holds[uid] = "SESSION_SCHEMA_HOLD"
            continue
        matched = []
        for index, session in enumerate(sessions):
            if type(session) is not dict or not owned_venue(session.get("locationName")):
                continue
            # Keep source text and semantic roles; no invented time/price.
            fields = {}
            for key, role in (("locationName", "EVENT_VENUE_SPACE"),
                              ("location", "EVENT_ADDRESS"),
                              ("time", "EVENT_SHOW_START_SOURCE_TEXT"),
                              ("endTime", "EVENT_SHOW_END_SOURCE_TEXT"),
                              ("price", "EVENT_PRICE_SOURCE_TEXT"),
                              ("Price", "EVENT_PRICE_SOURCE_TEXT")):
                value = session.get(key)
                if type(value) is str and value.strip() and len(value) <= 2048:
                    fields[key] = field(value, role, uid)
            matched.append({"source_session_index": index, "fields": fields})
        if not matched:
            continue
        title = row.get("title", row.get("titile"))
        if type(title) is not str or not title.strip() or len(title) > 2048:
            holds[uid] = "TITLE_HOLD"
            continue
        fields = {"title": field(title, "EVENT_TITLE", uid)}
        for key, role in (("startDate", "EVENT_PERIOD_START_SOURCE_TEXT"),
                          ("endDate", "EVENT_PERIOD_END_SOURCE_TEXT")):
            value = row.get(key)
            if type(value) is str and value.strip() and len(value) <= 2048:
                fields[key] = field(value, role, uid)
        records["cksmh_moc_open_data:" + uid] = {
            "provider": "cksmh", "source_id": "cksmh_moc_open_data", "event_id": uid,
            "fields": fields, "sessions": matched,
            "cross_source_identity": "UNVERIFIED", "formal_field_pass": False,
            "published": False}
    return {"kind": "CKSMH_OPEN_DATA_OFFLINE_REVIEW_V1",
            "scope": "SEALED_OFFLINE_REPLAY_ONLY", "source_url": url,
            "source_body_sha256": expected_sha256, "records": records, "holds": holds,
            "source_rows": len(rows), "review_identities": len(records),
            "new_official_get": 0, "accepted_fields": 0, "published": 0,
            "candidate_commit_allowed": False, "formal_publish_allowed": False,
            "release_state": "HARD_HOLD_NO_PUBLICATION"}


def evaluate_list_detail(*, list_raw, list_sha, list_observed_at, detail_raw,
                         detail_sha, detail_observed_at, expected_uid):
    """MOC #6478 -> #10045 offline REVIEW; never grants GET, CAS or publication.

    Integrates the 2026-12-02 local candidate into the existing adapter and CI.
    Detail object/one-element array are provisional until actual API evidence.
    """
    limit = 20_000_000
    source_id = "cksmh_moc_open_data"
    list_catalog = "https://data.gov.tw/dataset/6478"
    detail_catalog = "https://data.gov.tw/dataset/10045"
    venues = ("國立中正紀念堂", "中正紀念堂", "國立中正紀念堂管理處")

    def require(ok, reason):
        if not ok:
            raise ValueError(reason)

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "DUPLICATE_JSON_KEY_HOLD")
            result[key] = value
        return result

    def checked_json(raw, sha, observed_at):
        require(type(raw) is bytes and 0 < len(raw) <= limit, "BODY_SIZE_HOLD")
        require(type(sha) is str and hashlib.sha256(raw).hexdigest() == sha, "BODY_SHA_HOLD")
        try:
            stamp = datetime.fromisoformat(observed_at)
            require(stamp.utcoffset() is not None, "TIME_OFFSET_HOLD")
            data = json.loads(raw, object_pairs_hook=unique_object,
                              parse_constant=lambda _: require(False, "JSON_CONSTANT_HOLD"))
        except (TypeError, UnicodeError, ValueError, RecursionError) as exc:
            raise ValueError("JSON_OR_TIME_HOLD: " + str(exc)) from exc
        return data, stamp

    def alias(row, first, second):
        if first in row and second in row:
            require(row[first] == row[second], "ALIAS_CONFLICT_HOLD")
        return row.get(first, row.get(second))

    def uid_of(row):
        require(type(row) is dict, "ROW_SCHEMA_HOLD")
        uid = row.get("UID")
        require(type(uid) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", uid), "UID_HOLD")
        return uid

    def owned(name):
        if type(name) is not str:
            return False
        name = name.strip()
        return any(name == v or re.fullmatch(re.escape(v) +
                   r"(?:[／/・－—：: 　]|[（(])[^\r\n]{1,80}", name) for v in venues)

    def sessions(row):
        data = alias(row, "showInfo", "showinfo")
        require(type(data) is list and len(data) <= 10000, "SESSION_SCHEMA_HOLD")
        require(all(type(x) is dict for x in data), "SESSION_ROW_HOLD")
        return [(i, x) for i, x in enumerate(data) if owned(x.get("locationName"))]

    def title(row):
        value = alias(row, "title", "titile")
        require(type(value) is str and 0 < len(value.strip()) <= 2048, "TITLE_HOLD")
        return value.strip()

    rows, lt = checked_json(list_raw, list_sha, list_observed_at)
    detail, dt = checked_json(detail_raw, detail_sha, detail_observed_at)
    require(dt >= lt, "DETAIL_BEFORE_LIST_HOLD")
    require(type(rows) is list and 0 < len(rows) <= 100000, "LIST_SCHEMA_OR_EMPTY_HOLD")
    require(type(expected_uid) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", expected_uid),
            "EXPECTED_UID_HOLD")
    matches = [row for row in rows if uid_of(row) == expected_uid]
    require(len(matches) == 1, "LIST_UID_MISSING_OR_DUPLICATE_HOLD")
    listing = matches[0]
    if type(detail) is list:
        require(len(detail) == 1, "DETAIL_CARDINALITY_HOLD")
        detail = detail[0]
    require(uid_of(detail) == expected_uid, "DETAIL_UID_MISMATCH_HOLD")
    require(title(listing) == title(detail), "TITLE_CONFLICT_HOLD")
    ls, ds = sessions(listing), sessions(detail)
    require(ls and ds, "VENUE_IDENTITY_HOLD")

    def session_key(row):
        values = tuple(row.get(k, "") for k in ("locationName", "location", "time", "endTime"))
        require(all(type(v) is str and len(v) <= 2048 for v in values),
                "SESSION_IDENTITY_TYPE_HOLD")
        return tuple(v.strip() for v in values)

    def index_sessions(items):
        result = {}
        for _, row in items:
            key = session_key(row)
            require(key not in result, "DUPLICATE_SESSION_IDENTITY_HOLD")
            result[key] = row
        return result

    list_sessions, detail_sessions = index_sessions(ls), index_sessions(ds)
    require(list_sessions.keys() == detail_sessions.keys(), "LIST_DETAIL_SESSION_CONFLICT_HOLD")

    def field(value, role, index=None):
        return {"value": value, "role": role, "event_id": expected_uid,
                "source_id": source_id, "source_catalog": detail_catalog,
                "source_url": None, "source_url_status": "UNVERIFIED_ACTUAL_REQUEST_URL",
                "source_body_sha256": detail_sha, "observed_at": detail_observed_at,
                "source_session_index": index, "decision": "REVIEW",
                "hold_reason": "INDEPENDENT_FIELD_NOT_ACCEPTED"}

    fields = {"title": field(title(detail), "EVENT_TITLE")}
    for key, role in (("startDate", "EVENT_PERIOD_START_SOURCE_TEXT"),
                      ("endDate", "EVENT_PERIOD_END_SOURCE_TEXT"),
                      ("descriptionFilterHtml", "EVENT_DESCRIPTION_SOURCE_TEXT"),
                      ("imageURL", "EVENT_IMAGE_URL_SOURCE_TEXT"),
                      ("webSales", "EVENT_TICKETING_URL_SOURCE_TEXT"),
                      ("sourceWebPromote", "EVENT_PROMOTION_URL_SOURCE_TEXT")):
        val = detail.get(key)
        if type(val) is str and val.strip() and len(val) <= 100000:
            if key in ("startDate", "endDate") and listing.get(key) not in (None, "", val):
                fields[key] = dict(field(None, role), decision="HOLD",
                                   hold_reason="LIST_DETAIL_PERIOD_CONFLICT")
            else:
                fields[key] = field(val, role)
    output = []
    for index, row in ds:
        values = {}
        for key, role in (("locationName", "EVENT_VENUE_SPACE"), ("location", "EVENT_ADDRESS"),
                          ("time", "EVENT_SHOW_START_SOURCE_TEXT"),
                          ("endTime", "EVENT_SHOW_END_SOURCE_TEXT"),
                          ("onSales", "EVENT_ON_SALE_SOURCE_TEXT")):
            val = row.get(key)
            if type(val) is str and val.strip() and len(val) <= 2048:
                values[key] = field(val, role, index)
        price = alias(row, "price", "Price")
        prior_price = alias(list_sessions[session_key(row)], "price", "Price")
        if type(price) is str and price.strip() and len(price) <= 2048:
            values["price"] = field(price, "EVENT_PRICE_SOURCE_TEXT", index)
            if prior_price not in (None, "", price):
                values["price"].update(value=None, decision="HOLD",
                                       hold_reason="LIST_DETAIL_PRICE_CONFLICT")
        output.append({"source_session_index": index, "fields": values})
    return {"kind": "MOC_LIST_DETAIL_OFFLINE_REVIEW_V1", "source_id": source_id,
            "identity": source_id + ":" + expected_uid, "event_id": expected_uid,
            "list_catalog": list_catalog, "detail_catalog": detail_catalog,
            "list_sha256": list_sha, "detail_sha256": detail_sha,
            "list_observed_at": list_observed_at, "detail_observed_at": detail_observed_at,
            "decision": "SAME_UID_OFFLINE_REVIEW_ONLY", "fields": fields, "sessions": output,
            "native_provenance": "UNVERIFIED_CALLER_SUPPLIED", "cross_source_identity": "UNVERIFIED",
            "native_get_allowed": False, "candidate_commit_allowed": False,
            "formal_publish_allowed": False, "new_official_get": 0, "accepted_fields": 0,
            "published": 0, "release_state": "HARD_HOLD_NO_PUBLICATION"}


def produce_venue_native_capture(*, provider, run_id, executor_id,
                                 fixture_transport, output_root, mode):
    """Offline public entry point. It never confers native source authority."""
    if mode != "ISOLATED_TRANSPORT_REPLAY_ONLY":
        raise ValueError("VENUE_CAPTURE_PREFLIGHT_HOLD")
    return _produce_venue_capture(provider=provider, run_id=run_id,
                                  executor_id=executor_id,
                                  transport=fixture_transport, output_root=output_root)


def _produce_venue_capture(*, provider, run_id, executor_id, transport, output_root,
                           native_attempts=None):
    """Shared capture protocol, called only by offline or separately admitted entry."""
    import tempfile
    from urllib.robotparser import RobotFileParser

    if (provider not in ("twtc", "cksmh")
            or not callable(transport)
            or any(type(x) is not str or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", x)
                for x in (run_id, executor_id))):
        raise ValueError("VENUE_CAPTURE_PREFLIGHT_HOLD")
    root = Path(output_root).absolute()
    if (not root.is_dir() or root.is_symlink() or root.resolve() != root
            or any(part.casefold() == "docs" for part in root.parts)):
        raise ValueError("VENUE_CAPTURE_OUTPUT_ROOT_HOLD")
    dest = Path(tempfile.mkdtemp(prefix="venue-capture-", dir=root))
    list_url = {"twtc": "https://twtc.com.tw/exhibition?p=home",
                "cksmh": "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr"}[provider]
    robots_url = "https://" + SOURCES[provider][0] + "/robots.txt"
    agent = "EventRadarTaiwan-SourceAudit/1.0"
    capture = {"kind": "VENUE_NATIVE_CAPTURE_REVIEW_V1", "provider": provider,
               "list": None, "details": {}}
    attempts = []
    last = None
    gap = 10

    def receive(url, name, mime, limit):
        nonlocal last
        attempt = {"requested_url": url, "state": "PENDING_REPLAY"}
        attempts.append(attempt)
        try:
            response = transport(url)
        except Exception:
            raise ValueError("VENUE_CAPTURE_TRANSPORT_HOLD") from None
        if (type(response) is not dict or set(response) != {
                "requested_url", "final_url", "http_status", "content_type",
                "observed_at", "body"}):
            raise ValueError("VENUE_CAPTURE_TRANSPORT_SCHEMA_HOLD")
        status = response["http_status"]
        if type(status) is not int or not 100 <= status <= 599:
            raise ValueError("VENUE_CAPTURE_TRANSPORT_SCHEMA_HOLD")
        attempt["http_status"] = status
        if status in (403, 429):
            raise ValueError("VENUE_CAPTURE_HTTP_" + str(status) + "_STOP")
        if status == 404 and url == robots_url:
            # Legacy one-shot scopes explicitly required 404 HOLD. New policy
            # distinguishes missing rules from denial, but cannot expand a grant.
            admission = evaluate_source_admission(robots_status=status)
            attempt["source_admission_review"] = admission
            raise ValueError("VENUE_CAPTURE_ROBOTS_UNAVAILABLE_404_HOLD")
        if status != 200:
            raise ValueError("VENUE_CAPTURE_HTTP_NOT_200_HOLD")
        if response["requested_url"] != url or response["final_url"] != url:
            raise ValueError("VENUE_CAPTURE_REDIRECT_HOLD")
        ct, body, observed = response["content_type"], response["body"], response["observed_at"]
        if (type(ct) is not str or ct.split(";")[0].strip().lower() != mime
                or type(body) is not bytes or not 0 < len(body) <= limit):
            raise ValueError("VENUE_CAPTURE_BODY_OR_MIME_HOLD")
        try:
            stamp = datetime.fromisoformat(observed)
            if stamp.utcoffset() is None:
                raise ValueError("offset")
        except (TypeError, ValueError):
            raise ValueError("VENUE_CAPTURE_TIME_HOLD") from None
        if last is not None and (stamp - last).total_seconds() < gap:
            raise ValueError("VENUE_CAPTURE_REQUEST_GAP_HOLD")
        last = stamp
        receipt = {k: response[k] for k in (
            "requested_url", "final_url", "http_status", "content_type", "observed_at")}
        receipt.update(body_sha256=hashlib.sha256(body).hexdigest(),
                       run_id=run_id, executor_id=executor_id)
        with (dest / name).open("xb") as out:
            out.write(body)
        attempt.update(state="SEALED_REPLAY", receipt=receipt, body_file=name)
        return body, {"body_file": name, "receipt": receipt}

    decision = "HOLD"
    reason = None
    report = None
    try:
        robots, _ = receive(robots_url, "robots.txt", "text/plain", 65536)
        lines = robots.decode("utf-8", "strict").splitlines()
        if not any(re.match(r"(?i)^\s*user-agent\s*:", line) for line in lines):
            raise ValueError("VENUE_CAPTURE_ROBOTS_SCHEMA_HOLD")
        policy = RobotFileParser()
        policy.parse(lines)
        # Strictly hold unsupported rate/delay directives rather than ignore them.
        for directive, getter in (("crawl-delay", policy.crawl_delay),
                                  ("request-rate", policy.request_rate)):
            values = [getter(agent), getter("*")]
            if any(re.match(r"(?i)^\s*" + directive + r"\s*:", line)
                   for line in lines) and not any(v is not None for v in values):
                raise ValueError("VENUE_CAPTURE_ROBOTS_RATE_HOLD")
        for who in (agent, "*"):
            delay = policy.crawl_delay(who)
            rate = policy.request_rate(who)
            if delay is not None:
                gap = max(gap, delay)
            if rate is not None:
                if rate.requests <= 0 or rate.seconds <= 0:
                    raise ValueError("VENUE_CAPTURE_ROBOTS_RATE_HOLD")
                gap = max(gap, (rate.seconds + rate.requests - 1) // rate.requests)
        if gap > 60:
            raise ValueError("VENUE_CAPTURE_ROBOTS_RATE_HOLD")
        if not policy.can_fetch(agent, list_url):
            raise ValueError("VENUE_CAPTURE_ROBOTS_LIST_DENIED_HOLD")
        raw, capture["list"] = receive(list_url, "list.html", "text/html", LIMIT)
        cards = _owned_list(provider, raw)
        if not cards:
            raise ValueError("VENUE_CAPTURE_EMPTY_LIST_HOLD")
        sid = sorted(cards)[0]
        detail_url = cards[sid]["url"]
        if _canonical_event_url(provider, detail_url) != (sid, detail_url):
            raise ValueError("VENUE_CAPTURE_DETAIL_ID_HOLD")
        if not policy.can_fetch(agent, detail_url):
            raise ValueError("VENUE_CAPTURE_ROBOTS_DETAIL_DENIED_HOLD")
        _, detail = receive(detail_url, "detail.html", "text/html", LIMIT)
        capture["details"][sid] = detail
        report = review_venue_native_capture(capture, dest)
        if provider + ":" + sid not in report["records"]:
            raise ValueError("VENUE_CAPTURE_IDENTITY_REVIEW_HOLD")
        decision = "ISOLATED_CAPTURE_REVIEW_ONLY"
    except (ValueError, OSError) as exc:
        reason = str(exc)
    if capture["list"] is not None:
        with (dest / "capture.json").open("x", encoding="utf-8") as out:
            json.dump(capture, out, ensure_ascii=False, sort_keys=True)
    diagnostics = {"kind": "VENUE_CAPTURE_TRANSPORT_REPLAY_V1",
                   "decision": decision, "hold_reason": reason,
                   "attempts": attempts, "request_gap_seconds": gap,
                   "provider": provider, "run_id": run_id, "executor_id": executor_id,
                   "transport_scope": "OFFLINE_INJECTED_UNVERIFIED",
                   "native_get_allowed": False, "formal_publish_allowed": False,
                   "new_official_get": 0, "accepted_fields": 0, "published": 0}
    if native_attempts is not None:
        # This is a native attempt, not an offline replay. Count reservations
        # separately from requests that demonstrably returned an HTTP status.
        diagnostics.update(kind="VENUE_NATIVE_CAPTURE_DIAGNOSTICS_V1",
                           transport_scope="OWNER_PINNED_SINGLE_EXECUTOR_REVIEW",
                           native_min_request_gap_seconds=60,
                           network_attempts=len(native_attempts),
                           observed_http_responses=sum("http_status" in a for a in native_attempts),
                           new_official_get=None,
                           decision="NATIVE_CAPTURE_REVIEW_ONLY" if decision ==
                           "ISOLATED_CAPTURE_REVIEW_ONLY" else "HOLD")
        if report is not None:
            # Existing parser values are REVIEW projection, not native counters.
            report["native_capture_review"]["transport_scope"] = "NATIVE_ATTEMPT_REVIEW"
    with (dest / "diagnostics.json").open("x", encoding="utf-8") as out:
        json.dump(diagnostics, out, ensure_ascii=False, sort_keys=True)
    return {"directory": str(dest), "diagnostics": diagnostics, "report": report}



# Empty by design: a new, independent Owner-approved commit must pin the
# canonical grant SHA. Neither a CLI flag nor an input file can add a pin.
# Owner-approved CKSMH Termux one-shot only, expires 2026-12-01T15:30:00+00:00.
# TWTC consumed grant remains retired. No other executor, source or publication authority.
# CKSMH one-shot reconciled: protected Claim and local consumed evidence retained.
# No active grant; never reissue the consumed authorization.
VENUE_NATIVE_OWNER_GRANT_SHA256 = frozenset()


def _venue_grant_sha(grant):
    return hashlib.sha256(json.dumps(grant, ensure_ascii=True, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()



VENUE_CLAIM_REPO = "easonliu714/event_scraper_public"
VENUE_CLAIM_RULESET = 27026973
VENUE_CLAIM_ANCHOR = "9ecc4fc572483983234aa8d2fa47b2d6470b8e5c"


def _venue_gh_call(method, path, payload=None):
    """Authenticated GitHub metadata only; never print credentials or retry."""
    import os
    import subprocess
    from datetime import timezone
    from email.utils import parsedate_to_datetime
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_PAGER="cat", NO_COLOR="1")
    env.pop("GH_DEBUG", None)
    cmd = ["gh", "api", "--hostname", "github.com", "--include",
           "--method", method, path]
    raw = None
    if payload is not None:
        cmd += ["--input", "-"]
        raw = json.dumps(payload, sort_keys=True)
    proc = subprocess.run(cmd, input=raw, capture_output=True, text=True,
                          timeout=30, env=env)
    # No second attempt on timeout, authentication failure or ambiguous output.
    if proc.returncode:
        raise ValueError("VENUE_REMOTE_CLAIM_HTTP_OR_AUTH_HOLD")
    header, separator, body = proc.stdout.replace("\r\n", "\n").partition("\n\n")
    if not separator:
        raise ValueError("VENUE_REMOTE_CLAIM_RESPONSE_HOLD")
    lines = header.splitlines()
    match = re.fullmatch(r"HTTP/[0-9.]+\s+([0-9]{3})(?:\s+.*)?", lines[0])
    dates = [line.split(":", 1)[1].strip() for line in lines[1:]
             if line.lower().startswith("date:")]
    if match is None or len(dates) != 1:
        raise ValueError("VENUE_REMOTE_CLAIM_RESPONSE_HOLD")
    stamp = parsedate_to_datetime(dates[0])
    if stamp.utcoffset() is None:
        raise ValueError("VENUE_REMOTE_CLAIM_SERVER_CLOCK_HOLD")
    return int(match.group(1)), json.loads(body), stamp.astimezone(timezone.utc)


def _acquire_venue_remote_once(grant):
    """One protected permanent ref per approved run, not a rolling host lease.

    This gate is restricted to the pinned one-shot grant. Ruleset admin changes
    are outside the trust boundary; no general TPAC or recurring authority.
    """
    from datetime import timezone
    start = datetime.fromisoformat(grant["not_before"])
    end = datetime.fromisoformat(grant["expires_at"])
    prefix = "repos/" + VENUE_CLAIM_REPO
    run_digest = hashlib.sha256(grant["run_id"].encode()).hexdigest()
    branch = "source-claims/venue-once-" + grant["provider"] + "-" + run_digest
    ref = "refs/heads/" + branch

    def call(method, path, expected, payload=None):
        status, body, server_at = _venue_gh_call(method, prefix + path, payload)
        if (status != expected or type(body) is not dict
                or not start <= server_at < end
                or abs((datetime.now(timezone.utc) - server_at).total_seconds()) > 120):
            raise ValueError("VENUE_REMOTE_CLAIM_STATUS_OR_CLOCK_HOLD")
        return body, server_at

    def verify_ruleset():
        policy, _ = call("GET", "/rulesets/" + str(VENUE_CLAIM_RULESET), 200)
        if (policy.get("id") != VENUE_CLAIM_RULESET
                or policy.get("source") != VENUE_CLAIM_REPO
                or policy.get("target") != "branch"
                or policy.get("enforcement") != "active"
                or policy.get("conditions") != {"ref_name": {
                    "include": ["refs/heads/source-claims/*"], "exclude": []}}
                or policy.get("bypass_actors") != []
                or policy.get("current_user_can_bypass") != "never"
                or {rule.get("type") for rule in policy.get("rules", [])} != {
                    "update", "deletion", "non_fast_forward"}):
            raise ValueError("VENUE_REMOTE_RULESET_HOLD")

    verify_ruleset()
    # A successful CREATE (201) is required on THIS invocation. A preexisting
    # ref, even with an identical SHA, is never a successful acquisition.
    created, server_at = call("POST", "/git/refs", 201,
                              {"ref": ref, "sha": VENUE_CLAIM_ANCHOR})

    def bind(value):
        if (value.get("ref") != ref or value.get("object", {}).get("type") != "commit"
                or value.get("object", {}).get("sha") != VENUE_CLAIM_ANCHOR):
            raise ValueError("VENUE_REMOTE_CLAIM_READBACK_HOLD")

    bind(created)
    observed, _ = call("GET", "/git/ref/heads/" + branch, 200)
    bind(observed)
    verify_ruleset()
    return {"ref": ref, "anchor_sha": VENUE_CLAIM_ANCHOR,
            "ruleset_id": VENUE_CLAIM_RULESET, "created_at": server_at.isoformat(),
            "grant_sha256": _venue_grant_sha(grant),
            "decision": "REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK"}


def run_venue_native_once(grant, output_root):
    """One-shot native HTTPS binding. Only the independently approved pin is accepted.

    The pinned grant binds a private POSIX directory on the approved executor.
    The local O_EXCL tombstone and protected GitHub create-ref must both succeed.
    This is a one-shot remote fence under the unchanged ruleset and Owner's
    sole-executor deployment; not a recurring cross-host lease. No retry, redirect, cookies or CAS.
    """
    import http.client
    import os
    import ssl
    import stat
    import time
    from datetime import timezone

    keys = {"kind", "provider", "run_id", "executor_id", "root",
            "root_dev", "root_ino", "not_before", "expires_at"}
    if (type(grant) is not dict or set(grant) != keys
            or grant["kind"] != "VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1"
            or grant["provider"] not in ("twtc", "cksmh")
            or any(type(grant[k]) is not str or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", grant[k])
                for k in ("run_id", "executor_id"))
            or type(grant["root"]) is not str
            or any(type(grant[k]) is not int or grant[k] < 0
                   for k in ("root_dev", "root_ino"))
            or len(VENUE_NATIVE_OWNER_GRANT_SHA256) != 1
            or _venue_grant_sha(grant) not in VENUE_NATIVE_OWNER_GRANT_SHA256):
        raise ValueError("VENUE_NATIVE_OWNER_PIN_HOLD")
    try:
        start = datetime.fromisoformat(grant["not_before"])
        end = datetime.fromisoformat(grant["expires_at"])
        if start.utcoffset() is None or end.utcoffset() is None:
            raise ValueError("offset")
        if not 0 < (end - start).total_seconds() <= 3600:
            raise ValueError("window")
    except (TypeError, ValueError):
        raise ValueError("VENUE_NATIVE_GRANT_TIME_HOLD") from None

    def check_window():
        now = datetime.now(timezone.utc)
        if not start <= now < end:
            raise ValueError("VENUE_NATIVE_GRANT_TIME_HOLD")
        return now

    check_window()
    root = Path(output_root).absolute()
    if (os.name != "posix" or str(root) != grant["root"] or root.resolve() != root
            or any(part.casefold() == "docs" for part in root.parts)):
        raise ValueError("VENUE_NATIVE_EXECUTOR_ROOT_HOLD")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if (st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077
                or (st.st_dev, st.st_ino) != (grant["root_dev"], grant["root_ino"])):
            raise ValueError("VENUE_NATIVE_EXECUTOR_ROOT_HOLD")
        digest = _venue_grant_sha(grant)
        # Claim is consumed even if the process dies before a response. No cleanup.
        def seal(name, payload):
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            handle = os.open(name, flags, 0o600, dir_fd=fd)
            with os.fdopen(handle, "wb") as out:
                out.write(json.dumps(payload, sort_keys=True).encode())
                out.flush()
                os.fsync(out.fileno())
            os.fsync(fd)

        check_window()
        try:
            seal("venue-native-" + digest + ".consumed.json",
                 {"grant_sha256": digest, "grant": grant, "state": "CONSUMED_BEFORE_GET"})
        except FileExistsError:
            raise ValueError("VENUE_NATIVE_GRANT_ALREADY_CONSUMED_HOLD") from None
        provider = grant["provider"]
        host = SOURCES[provider][0]
        # Do not let a different grant restart the same source in this root.
        # A later recurring service requires its own reviewed cooldown ledger.
        try:
            seal("venue-native-" + provider + ".source-consumed.json",
                 {"grant_sha256": digest, "source_host": host, "state": "SOURCE_ONCE_CONSUMED"})
        except FileExistsError:
            raise ValueError("VENUE_NATIVE_SOURCE_ALREADY_CONSUMED_HOLD") from None
        # A local rollback cannot recover the permanent remote claim. Any
        # uncertain GitHub response consumes the local grant and stops.
        remote_claim = _acquire_venue_remote_once(grant)
        seal("venue-native-" + digest + ".remote-claim.json", remote_claim)
        check_window()
        robots_url = "https://" + host + "/robots.txt"
        list_url = {"twtc": "https://twtc.com.tw/exhibition?p=home",
                    "cksmh": "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr"}[provider]
        attempts = []
        previous = None
        stopped = False

        def transport(url):
            nonlocal previous, stopped
            index = len(attempts)
            if stopped or index >= 3:
                raise ValueError("VENUE_NATIVE_REQUEST_BUDGET_HOLD")
            if index < 2:
                if url != (robots_url, list_url)[index]:
                    raise ValueError("VENUE_NATIVE_REQUEST_ORDER_HOLD")
            else:
                identity = _canonical_event_url(provider, url)
                if identity is None or identity[1] != url:
                    raise ValueError("VENUE_NATIVE_REQUEST_ID_HOLD")
            # Shared producer refuses robots delays above 60s. Waiting the
            # maximum conservative interval here ensures actual request spacing,
            # rather than relying on response timestamps after the request.
            if previous is not None:
                delay = 60 - (time.monotonic() - previous)
                if delay > 0:
                    time.sleep(delay)
            now = check_window()
            # Bind the request attempt before opening a network connection.
            current = root.stat()
            if (root.resolve() != root or
                    (current.st_dev, current.st_ino) != (st.st_dev, st.st_ino)):
                raise ValueError("VENUE_NATIVE_EXECUTOR_ROOT_HOLD")
            attempt = {"url": url, "attempted_at": now.isoformat()}
            seal("venue-native-" + digest + "-%d.pending.json" % index, attempt)
            attempts.append(attempt)
            stopped = True  # only a successful 200 can allow another call
            parts = urlsplit(url)
            target = parts.path + ("?" + parts.query if parts.query else "")
            conn = http.client.HTTPSConnection(host, timeout=20,
                                               context=ssl.create_default_context())
            try:
                conn.request("GET", target, headers={
                    "User-Agent": "EventRadarTaiwan-SourceAudit/1.0",
                    "Accept-Encoding": "identity",
                    "Connection": "close"})
                response = conn.getresponse()
                status = response.status
                mime = response.getheader("Content-Type", "")
                encoding = response.getheader("Content-Encoding", "identity")
                cap = 65536 if index == 0 else LIMIT
                body = response.read(cap + 1) if status == 200 else b""
                observed = datetime.now(timezone.utc).isoformat()
                receipt = {"http_status": status, "observed_at": observed,
                           "response_body_read": status == 200,
                           "body_sha256": hashlib.sha256(body).hexdigest() if status == 200 else None,
                           "retry_after": response.getheader("Retry-After")}
                seal("venue-native-" + digest + "-%d.response.json" % index, receipt)
                attempt.update(receipt)
                if status == 200 and (encoding.lower() != "identity" or len(body) > cap):
                    raise ValueError("VENUE_NATIVE_ENCODING_OR_SIZE_HOLD")
                stopped = status != 200
                return {"requested_url": url, "final_url": url, "http_status": status,
                        "content_type": mime, "observed_at": observed, "body": body}
            finally:
                conn.close()
                previous = time.monotonic()

        result = _produce_venue_capture(provider=provider, run_id=grant["run_id"],
                                        executor_id=grant["executor_id"],
                                        transport=transport, output_root=root,
                                        native_attempts=attempts)
        # Shared parser remains REVIEW only. Separate reserved attempts from
        # observed HTTP responses; never turn them into FIELD/PUBLISH authority.
        native = {"kind": "VENUE_NATIVE_ATTEMPT_REVIEW_V1", "grant_sha256": digest,
                  "remote_claim": remote_claim,
                  "attempts": attempts, "network_attempts": len(attempts),
                  "observed_http_responses": sum("http_status" in a for a in attempts),
                  "formal_publish_allowed": False, "candidate_commit_allowed": False,
                  "decision": "NATIVE_CAPTURE_REVIEW_ONLY" if
                  result["diagnostics"]["decision"] == "NATIVE_CAPTURE_REVIEW_ONLY"
                  else "HOLD"}
        # Bind the terminal receipt to the actual capture directory so that a
        # lost stdout or restarted reviewer cannot associate a different run's
        # files. Sync existing capture bytes before publishing the receipt.
        capture_dir = Path(result["directory"])
        if (capture_dir.parent != root or capture_dir.resolve() != capture_dir
                or not capture_dir.name.startswith("venue-capture-")):
            raise ValueError("VENUE_NATIVE_RESULT_DIRECTORY_HOLD")
        artifacts = {}
        capture_fd = os.open(capture_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for name in ("diagnostics.json", "capture.json", "robots.txt",
                         "list.html", "detail.html"):
                try:
                    member_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW,
                                        dir_fd=capture_fd)
                except FileNotFoundError:
                    if name == "diagnostics.json":
                        raise ValueError("VENUE_NATIVE_RESULT_DIAGNOSTICS_HOLD") from None
                    continue
                with os.fdopen(member_fd, "rb") as member:
                    if not stat.S_ISREG(os.fstat(member.fileno()).st_mode):
                        raise ValueError("VENUE_NATIVE_RESULT_MEMBER_HOLD")
                    raw = member.read(LIMIT + 1)
                    if len(raw) > LIMIT:
                        raise ValueError("VENUE_NATIVE_RESULT_MEMBER_SIZE_HOLD")
                    os.fsync(member.fileno())
                artifacts[name] = {"sha256": hashlib.sha256(raw).hexdigest(),
                                   "bytes": len(raw)}
            if (native["decision"] == "NATIVE_CAPTURE_REVIEW_ONLY"
                    and set(artifacts) != {"diagnostics.json", "capture.json",
                                           "robots.txt", "list.html", "detail.html"}):
                raise ValueError("VENUE_NATIVE_RESULT_INCOMPLETE_HOLD")
            os.fsync(capture_fd)
        finally:
            os.close(capture_fd)
        native["capture_directory"] = capture_dir.name
        native["capture_artifacts"] = artifacts
        seal("venue-native-" + digest + ".result.json", native)
        result["native_attempt_review"] = native
        return result
    finally:
        os.close(fd)


# New source and new authorization namespace: neither old venue pin nor
# a caller-supplied grant can authorize this independent LIST-only execution.
MOC_LIST_OWNER_GRANT_SHA256 = frozenset()
MOC_LIST_URL = CKSMH_SOURCE_ROUTES[0][2]
MOC_ROBOTS_URL = "https://cloud.culture.tw/robots.txt"
MOC_DETAIL_CONTRACT = {
    "catalog": "https://data.gov.tw/dataset/10045",
    "oas": "https://cloud.culture.tw/frontsite/opendata/activityOpenDataJsonAction.do?method=doFindActivityByIdOpenApi",
    "documented_method": "doFindActivityById", "documented_uid_parameter": "id",
    "historical_user_key_parameter": "uk", "current_authentication": "UNVERIFIED",
    "native_detail_allowed": False,
}


def moc_robots_list_allowed(raw):
    """Conservative LIST-only subset; ambiguous REP syntax requires review.

    RobotFileParser alone uses first-match rules and does not implement all
    RFC 9309 pattern/group semantics. Never use an Allow to override a
    potentially applicable Disallow in this bounded one-shot policy.
    """
    from urllib.robotparser import RobotFileParser

    lines = raw.decode("utf-8", "strict").splitlines()
    target = urlsplit(MOC_LIST_URL)
    path = target.path + ("?" + target.query if target.query else "")
    agent = "EventRadarTaiwan-SourceAudit/1.0"
    seen_agent = False
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep or not key:
            return False
        if key == "user-agent":
            if not re.fullmatch(r"[A-Za-z_-]+|[*]", value):
                return False
            seen_agent = True
        elif key in ("allow", "disallow", "crawl-delay", "request-rate"):
            if not seen_agent:
                return False
            if key in ("allow", "disallow"):
                # Encoded paths, patterns, anchors and non-ASCII need a
                # separately reviewed REP implementation; no speculative GET.
                if value and (not value.startswith("/") or
                              not re.fullmatch(r"[!-~]+", value) or
                              any(c in value for c in "*$%")):
                    return False
                # All groups are considered conservatively, including
                # duplicate groups and rules following an earlier Allow.
                if key == "disallow" and value and path.startswith(value):
                    return False
            elif key == "crawl-delay":
                if not re.fullmatch(r"[0-9]{1,9}", value) or int(value) > 60:
                    return False
            else:
                match = re.fullmatch(r"([0-9]{1,9})/([0-9]{1,9})", value)
                if not match:
                    return False
                requests, seconds = map(int, match.groups())
                # A 60-second wait cannot establish an arbitrary rolling
                # request-rate history; accept only bounded short windows.
                if requests < 1 or not 1 <= seconds <= 60:
                    return False
        elif key != "sitemap":
            # Unknown directive may express an additional access constraint.
            return False
    if not seen_agent:
        return False
    policy = RobotFileParser()
    policy.parse(lines)
    return policy.can_fetch(agent, MOC_LIST_URL) and policy.can_fetch("*", MOC_LIST_URL)


def run_moc_list_native_once(grant, output_root):
    """Independently pinned MOC LIST-only native capture; no DETAIL or CAS.

    Grant binds explicit reviewed terms, exact host/URL, 404 policy and a new
    local root; the protected Claim is per-run, not a rolling host lease.
    No live grant is present in the development baseline. No API key is used.
    """
    import http.client
    import os
    import ssl
    import stat
    import time
    from datetime import timezone
    def need(ok, reason):
        if not ok:
            raise ValueError("MOC_LIST_" + reason + "_HOLD")

    keys = {"kind", "provider", "run_id", "executor_id", "root", "root_dev",
            "root_ino", "not_before", "expires_at", "list_url", "robots_url",
            "terms_evidence_sha256", "robots404_review_approved"}
    need(type(grant) is dict and set(grant) == keys, "GRANT_SCHEMA")
    need(grant["kind"] == "MOC_LIST_OWNER_SINGLE_EXECUTOR_ONCE_V1"
         and grant["provider"] == "moc_open_data"
         and grant["list_url"] == MOC_LIST_URL and grant["robots_url"] == MOC_ROBOTS_URL
         and type(grant["robots404_review_approved"]) is bool
         and type(grant["terms_evidence_sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", grant["terms_evidence_sha256"])
         and grant["terms_evidence_sha256"] != "0" * 64
         and type(grant["root"]) is str
         and all(type(grant[k]) is int and grant[k] >= 0 for k in ("root_dev", "root_ino"))
         and all(type(grant[k]) is str and re.fullmatch(
             r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", grant[k])
                 for k in ("run_id", "executor_id"))
         and grant["run_id"].startswith("moc-list-"), "GRANT_SCOPE")
    digest = _venue_grant_sha(grant)
    need(len(MOC_LIST_OWNER_GRANT_SHA256) == 1
         and digest in MOC_LIST_OWNER_GRANT_SHA256
         and not VENUE_NATIVE_OWNER_GRANT_SHA256, "OWNER_PIN")
    try:
        start = datetime.fromisoformat(grant["not_before"])
        end = datetime.fromisoformat(grant["expires_at"])
        need(start.utcoffset() is not None and end.utcoffset() is not None
             and 0 < (end - start).total_seconds() <= 3600, "WINDOW")
    except (TypeError, ValueError):
        raise ValueError("MOC_LIST_WINDOW_HOLD") from None

    def now():
        stamp = datetime.now(timezone.utc)
        need(start <= stamp < end, "WINDOW")
        return stamp

    now()
    root = Path(output_root).absolute()
    need(os.name == "posix" and str(root) == grant["root"] and root.resolve() == root
         and not any(p.casefold() == "docs" or "twtc" in p.casefold()
                     for p in root.parts)
         and root.name.startswith("moc-list-"), "ROOT")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700
             and (st.st_dev, st.st_ino) == (grant["root_dev"], grant["root_ino"])
             and not os.listdir(fd), "ROOT_NOT_FRESH_PRIVATE")
        artifacts = {}

        def seal(name, raw):
            handle = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=fd)
            with os.fdopen(handle, "wb") as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            os.fsync(fd)
            artifacts[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

        def seal_json(name, value):
            seal(name, json.dumps(value, ensure_ascii=False, sort_keys=True,
                                  allow_nan=False).encode("utf-8"))

        def check_root():
            current = root.stat()
            need(root.resolve() == root and (current.st_dev, current.st_ino) ==
                 (st.st_dev, st.st_ino), "ROOT_CHANGED")

        check_root()
        now()
        seal_json("consumed.json", {"grant": grant, "grant_sha256": digest,
                                    "state": "CONSUMED_BEFORE_GET"})
        # Existing protected create-ref implementation supports an independent
        # provider namespace. It checks ruleset and successful 201/readback.
        claim = _acquire_venue_remote_once(grant)
        expected_ref = ("refs/heads/source-claims/venue-once-moc_open_data-" +
                        hashlib.sha256(grant["run_id"].encode()).hexdigest())
        need(claim.get("ref") == expected_ref and claim.get("grant_sha256") == digest
             and claim.get("anchor_sha") == VENUE_CLAIM_ANCHOR
             and claim.get("ruleset_id") == VENUE_CLAIM_RULESET
             and claim.get("decision") == "REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK",
             "CLAIM")
        seal_json("remote-claim.json", claim)
        attempts = []
        agent = "EventRadarTaiwan-SourceAudit/1.0"

        def receive(url, cap, allowed_mime):
            index = len(attempts)
            need(index < 2 and url == (MOC_ROBOTS_URL, MOC_LIST_URL)[index], "BUDGET")
            check_root()
            attempt = {"url": url, "attempted_at": now().isoformat()}
            seal_json("%d.pending.json" % index, attempt)
            attempts.append(attempt)
            parts = urlsplit(url)
            conn = http.client.HTTPSConnection("cloud.culture.tw", timeout=20,
                                                context=ssl.create_default_context())
            try:
                conn.request("GET", parts.path + ("?" + parts.query if parts.query else ""),
                             headers={"User-Agent": agent, "Accept-Encoding": "identity",
                                      "Connection": "close"})
                response = conn.getresponse()
                status = response.status
                mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
                encoding = response.getheader("Content-Encoding", "identity").lower()
                read = status == 200 and mime in allowed_mime and encoding == "identity"
                observed = datetime.now(timezone.utc).isoformat()
                # Persist observed status before reading potentially failing body.
                receipt = {"http_status": status, "observed_at": observed,
                           "body_read": False, "body_sha256": None,
                           "content_type": mime, "retry_after": response.getheader("Retry-After")}
                seal_json("%d.http.json" % index, receipt)
                attempt.update(receipt)
                raw = response.read(cap + 1) if read else None
                if raw is not None:
                    if len(raw) <= cap:
                        seal("robots.txt" if index == 0 else "list.json", raw)
                        receipt.update(body_read=True, body_sha256=hashlib.sha256(raw).hexdigest())
                    else:
                        receipt.update(body_read=True, body_truncated=True)
                # Seal body completion separately; verifier checks the gap from completion.
                receipt["completed_at"] = datetime.now(timezone.utc).isoformat()
                seal_json("%d.response.json" % index, receipt)
                attempt.update(receipt)
                if status == 200:
                    need(raw is not None and 0 < len(raw) <= cap, "BODY_MIME_ENCODING_SIZE")
                return status, raw, observed
            finally:
                conn.close()

        reason, report, admission = None, None, None
        try:
            status, raw, _ = receive(MOC_ROBOTS_URL, 65536, {"text/plain"})
            rules_allow = None
            if status == 200:
                rules_allow = moc_robots_list_allowed(raw)
            admission = evaluate_source_admission(
                robots_status=status, robots_rules_allow=rules_allow,
                terms_review="VERIFIED_COMPATIBLE", independent_scope=True,
                claim_verified=True, budget_verified=True)
            need(admission["decision"] == "ELIGIBLE_FOR_CONTROLLED_ADMISSION_REVIEW", "ROBOTS_ADMISSION")
            need(status != 404 or grant["robots404_review_approved"], "ROBOTS404_SCOPE")
            # Wait after completion, not after request start; no retry/redirect.
            time.sleep(60)
            status, raw, stamp = receive(MOC_LIST_URL, 20_000_000, {"application/json"})
            need(status == 200, "HTTP_" + str(status))
            report = replay_cksmh_open_data(raw, expected_sha256=hashlib.sha256(raw).hexdigest(),
                                            observed_at=stamp)
            need(report["source_rows"] > 0, "EMPTY_LIST")
            seal_json("review.json", report)
        except (ValueError, OSError, UnicodeError, http.client.HTTPException) as exc:
            # Never expose arbitrary exception text or credentials in evidence.
            reason = str(exc) if isinstance(exc, ValueError) and re.fullmatch(
                r"(?:MOC_LIST|CKSMH_OPEN_DATA)_[A-Z0-9_]+_HOLD", str(exc)) else "MOC_LIST_CAPTURE_HOLD"
        result = {"kind": "MOC_LIST_NATIVE_TERMINAL_REVIEW_V1", "grant_sha256": digest,
                  "remote_claim": claim, "attempts": attempts, "network_attempts": len(attempts),
                  "observed_http_responses": sum("http_status" in x for x in attempts),
                  "admission_review": admission, "hold_reason": reason,
                  "decision": "NATIVE_LIST_CAPTURE_REVIEW_ONLY" if reason is None else "HOLD",
                  "source_rows": report["source_rows"] if report is not None else None,
                  "cksmh_review_identities": report["review_identities"] if report is not None else None,
                  "detail_contract": MOC_DETAIL_CONTRACT, "detail_gets": 0,
                  "candidate_commit_allowed": False, "formal_publish_allowed": False,
                  "accepted_fields": 0, "published": 0, "artifacts": dict(artifacts)}
        check_root()
        seal_json("result.json", result)
        return result
    finally:
        os.close(fd)


def verify_moc_list_terminal_receipt(root, grant_sha256, expected_result_sha256):
    """Verify a complete successful MOC receipt offline; never grant GET or CAS.

    Pins must come from an independent trusted record. Integrity and replay
    do not authenticate the original device or prove the remote Claim exists.
    HOLD and incomplete captures remain unqualified and must be retained.
    """
    import os
    import stat

    def need(ok, reason):
        if not ok:
            raise ValueError("MOC_TERMINAL_" + reason + "_HOLD")

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def sha(value):
        return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None

    def obj(raw):
        value = json.loads(raw)
        need(type(value) is dict and raw == json.dumps(
            value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8"), "JSON")
        return value

    def stamp(value):
        dt = datetime.fromisoformat(value)
        need(dt.utcoffset() is not None, "TIME")
        return dt

    need(sha(grant_sha256) and sha(expected_result_sha256), "PIN")
    root = Path(root).absolute()
    need(os.name == "posix" and root.resolve() == root
         and not any(p.casefold() == "docs" for p in root.parts), "ROOT")
    fd = None
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        def read(name, cap):
            handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(handle, "rb") as stream:
                st = os.fstat(stream.fileno())
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "MEMBER")
                raw = stream.read(cap + 1)
            need(0 < len(raw) <= cap, "SIZE")
            return raw

        raw = read("result.json", LIMIT)
        need(digest(raw) == expected_result_sha256, "RESULT_SHA")
        result = obj(raw)
        need(result.get("decision") == "NATIVE_LIST_CAPTURE_REVIEW_ONLY", "NOT_SUCCESS")
        index = result.get("artifacts")
        required = {"consumed.json", "remote-claim.json", "list.json", "review.json"}
        required.update("%d.%s.json" % (i, k) for i in range(2)
                        for k in ("pending", "http", "response"))
        need(type(index) is dict and set(index) in (required, required | {"robots.txt"})
             and set(os.listdir(fd)) == set(index) | {"result.json"}, "INDEX")
        members = {}
        for name, pin in index.items():
            cap = 20_000_000 if name == "list.json" else (65536 if name == "robots.txt" else LIMIT)
            body = read(name, cap)
            need(type(pin) is dict and set(pin) == {"sha256", "bytes"}
                 and type(pin["bytes"]) is int and pin["bytes"] == len(body)
                 and pin["sha256"] == digest(body), "MEMBER_SHA")
            members[name] = body
        consumed = obj(members["consumed.json"])
        grant = consumed.get("grant")
        keys = {"kind", "provider", "run_id", "executor_id", "root", "root_dev",
                "root_ino", "not_before", "expires_at", "list_url", "robots_url",
                "terms_evidence_sha256", "robots404_review_approved"}
        need(type(grant) is dict and set(grant) == keys
             and consumed == {"grant": grant, "grant_sha256": grant_sha256,
                              "state": "CONSUMED_BEFORE_GET"}
             and _venue_grant_sha(grant) == grant_sha256
             and grant["kind"] == "MOC_LIST_OWNER_SINGLE_EXECUTOR_ONCE_V1"
             and grant["provider"] == "moc_open_data"
             and grant["list_url"] == MOC_LIST_URL and grant["robots_url"] == MOC_ROBOTS_URL
             and type(grant["robots404_review_approved"]) is bool
             and sha(grant["terms_evidence_sha256"]) and grant["terms_evidence_sha256"] != "0" * 64
             and type(grant["root"]) is str and Path(grant["root"]).is_absolute()
             and Path(grant["root"]).name.startswith("moc-list-")
             and not any(p.casefold() == "docs" or "twtc" in p.casefold()
                         for p in Path(grant["root"]).parts)
             and all(type(grant[k]) is int and grant[k] >= 0 for k in ("root_dev", "root_ino"))
             and all(type(grant[k]) is str and re.fullmatch(
                 r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", grant[k])
                     for k in ("run_id", "executor_id"))
             and grant["run_id"].startswith("moc-list-"), "GRANT")
        start, end = stamp(grant["not_before"]), stamp(grant["expires_at"])
        need(0 < (end - start).total_seconds() <= 3600, "WINDOW")
        claim = obj(members["remote-claim.json"])
        expected_claim = {"ref": "refs/heads/source-claims/venue-once-moc_open_data-" +
                          digest(grant["run_id"].encode()), "anchor_sha": VENUE_CLAIM_ANCHOR,
                          "ruleset_id": VENUE_CLAIM_RULESET, "created_at": claim.get("created_at"),
                          "grant_sha256": grant_sha256,
                          "decision": "REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK"}
        need(claim == expected_claim, "CLAIM")
        created = stamp(claim["created_at"])
        need(start <= created < end, "CLAIM_TIME")
        attempts, completed = [], None
        for i, url, name, mime in ((0, MOC_ROBOTS_URL, "robots.txt", "text/plain"),
                                   (1, MOC_LIST_URL, "list.json", "application/json")):
            pending = obj(members["%d.pending.json" % i])
            http = obj(members["%d.http.json" % i])
            response = obj(members["%d.response.json" % i])
            need(set(pending) == {"url", "attempted_at"} and pending["url"] == url, "URL")
            attempted, observed, finished = (stamp(pending["attempted_at"]),
                stamp(http.get("observed_at")), stamp(response.get("completed_at")))
            need(start <= attempted <= observed <= finished < end
                 and created <= attempted
                 and (completed is None or (attempted - completed).total_seconds() >= 60), "ORDER")
            completed = finished
            status = http.get("http_status")
            need(type(status) is int and (status == 200 or (i == 0 and status == 404
                 and grant["robots404_review_approved"])), "STATUS")
            need(set(http) == {"http_status", "observed_at", "body_read", "body_sha256",
                              "content_type", "retry_after"}
                 and http["body_read"] is False and http["body_sha256"] is None
                 and http["retry_after"] is None, "HTTP")
            expected = dict(http, completed_at=response["completed_at"])
            if status == 200:
                need(name in members and http["content_type"] == mime, "BODY")
                expected.update(body_read=True, body_sha256=digest(members[name]))
            else:
                need(name not in members, "404_BODY")
            need(response == expected, "RESPONSE")
            attempts.append(dict(pending, **response))
            if i == 0:
                allowed = moc_robots_list_allowed(members[name]) if status == 200 else None
                admission = evaluate_source_admission(robots_status=status, robots_rules_allow=allowed,
                    terms_review="VERIFIED_COMPATIBLE", independent_scope=True,
                    claim_verified=True, budget_verified=True)
                need(admission["decision"] == "ELIGIBLE_FOR_CONTROLLED_ADMISSION_REVIEW", "ROBOTS")
        report = replay_cksmh_open_data(members["list.json"],
            expected_sha256=digest(members["list.json"]), observed_at=attempts[1]["observed_at"])
        need(report["source_rows"] > 0 and obj(members["review.json"]) == report, "REPLAY")
        expected_result = {"kind": "MOC_LIST_NATIVE_TERMINAL_REVIEW_V1",
            "grant_sha256": grant_sha256, "remote_claim": claim, "attempts": attempts,
            "network_attempts": 2, "observed_http_responses": 2, "admission_review": admission,
            "hold_reason": None, "decision": "NATIVE_LIST_CAPTURE_REVIEW_ONLY",
            "source_rows": report["source_rows"], "cksmh_review_identities": report["review_identities"],
            "detail_contract": MOC_DETAIL_CONTRACT, "detail_gets": 0,
            "candidate_commit_allowed": False, "formal_publish_allowed": False,
            "accepted_fields": 0, "published": 0, "artifacts": index}
        need(result == expected_result and set(os.listdir(fd)) == set(index) | {"result.json"}, "RESULT")
        return {"decision": "MOC_TERMINAL_INTEGRITY_REVIEW_ONLY", "grant_sha256": grant_sha256,
                "result_sha256": expected_result_sha256, "source_rows": report["source_rows"],
                "cksmh_review_identities": report["review_identities"],
                "native_authentication": "UNVERIFIED", "native_get_allowed": False,
                "candidate_commit_allowed": False, "formal_publish_allowed": False}
    except (OSError, TypeError, KeyError, UnicodeError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("MOC_TERMINAL_"):
            raise
        raise ValueError("MOC_TERMINAL_INVALID_HOLD") from None
    finally:
        if fd is not None:
            os.close(fd)


def collect_cksmh_local_admission(checkout, root, *, expected_head,
                                  expected_source_blob, expected_test_blob,
                                  run_id, executor_id):
    """Observe a fresh CKSMH-only workspace. No grant, claim, GET or writes.

    Pins must be supplied independently from the reviewed engineering commit.
    Local evidence is not executor authentication or cross-host exclusion.
    """
    import os
    import stat
    import subprocess
    from datetime import timezone

    def need(ok, reason):
        if not ok:
            raise ValueError("CKSMH_ADMISSION_" + reason + "_HOLD")

    for pin in (expected_head, expected_source_blob, expected_test_blob):
        need(type(pin) is str and re.fullmatch(r"[0-9a-f]{40}", pin), "PIN")
    for label in (run_id, executor_id):
        need(type(label) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", label),
             "IDENTITY")
    need(run_id.startswith("cksmh-"), "IDENTITY")
    checkout, root = Path(checkout).absolute(), Path(root).absolute()
    need(os.name == "posix" and checkout.resolve() == checkout
         and root.resolve() == root and root != checkout
         and root not in checkout.parents and checkout not in root.parents
         and not any("twtc" in p.casefold() or p.casefold() == "docs" for p in root.parts),
         "ROOT")
    paths = ("scripts/p30_offline_source_adapters.py",
             "tests/p30/test_p30_offline_source_adapters.py")
    need(Path(__file__).resolve() == checkout / paths[0], "RUNNING_SOURCE")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", str(checkout), *args],
                                  check=True, capture_output=True, text=True,
                                  timeout=15, env=env).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            raise ValueError("CKSMH_ADMISSION_GIT_HOLD") from None

    def verify_checkout():
        need(git("rev-parse", "--show-toplevel") == str(checkout)
             and git("rev-parse", "HEAD") == expected_head, "HEAD")
        for path, pin in zip(paths, (expected_source_blob, expected_test_blob)):
            member = checkout / path
            need(member.resolve() == member and member.is_file()
                 and git("rev-parse", "HEAD:" + path) == pin
                 and git("hash-object", "--no-filters", str(member)) == pin, "BLOB")

    verify_checkout()
    need(not VENUE_NATIVE_OWNER_GRANT_SHA256, "ACTIVE_GRANT")
    fd = None
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        observed = os.fstat(fd)
        need(observed.st_uid == os.getuid() and stat.S_IMODE(observed.st_mode) == 0o700,
             "PRIVATE_ROOT")
        # Never clean or reuse a state directory. A consumed/partial marker is evidence.
        need(not os.listdir(fd), "NONEMPTY_ROOT")
        verify_checkout()
        current = root.stat()
        need(root.resolve() == root and (current.st_dev, current.st_ino) ==
             (observed.st_dev, observed.st_ino) and not os.listdir(fd), "ROOT_CHANGED")
        evidence = {
            "kind": "VENUE_LOCAL_ADMISSION_EVIDENCE_V1",
            "provider": "cksmh", "decision": "LOCAL_ADMISSION_EVIDENCE_ONLY",
            "native_get_allowed": False, "formal_publish_allowed": False,
            "candidate_commit_allowed": False, "owner_pin_active": False,
            "cross_host_exclusivity": "OWNER_ATTESTATION_REQUIRED",
            "executor_provenance": "UNVERIFIED_LOCAL_OBSERVATION",
            "source_gets": 0, "source_head": expected_head,
            "source_blob": expected_source_blob, "test_blob": expected_test_blob,
            "root": str(root), "root_dev": observed.st_dev, "root_ino": observed.st_ino,
            "run_id": run_id, "executor_id": executor_id,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "proposed_scope": {"robots": 1, "list": 1, "same_id_detail": 1,
                               "min_gap_seconds": 60, "concurrency": 1,
                               "http_403_429": "STOP", "robots_404": "HOLD",
                               "retry": 0, "redirect": False, "publication": False},
            "scope_authorization": "NOT_GRANTED",
        }
        evidence["evidence_sha256"] = _venue_grant_sha(evidence)
        return evidence
    except OSError:
        raise ValueError("CKSMH_ADMISSION_ROOT_READ_HOLD") from None
    finally:
        if fd is not None:
            os.close(fd)


def collect_moc_list_local_admission(checkout, root, *, expected_head,
                                  expected_source_blob, expected_test_blob,
                                  run_id, executor_id, terms_path, expected_terms_sha256):
    """Observe a fresh MOC LIST-only workspace and pinned local terms bytes.

    The hash identifies evidence bytes only; it does not approve terms or 404.
    No grant, claim, GET or writes.

    Pins must be supplied independently from the reviewed engineering commit.
    Local evidence is not executor authentication or cross-host exclusion.
    """
    import os
    import stat
    import subprocess
    from datetime import timezone

    def need(ok, reason):
        if not ok:
            raise ValueError("MOC_LIST_ADMISSION_" + reason + "_HOLD")

    for pin in (expected_head, expected_source_blob, expected_test_blob):
        need(type(pin) is str and re.fullmatch(r"[0-9a-f]{40}", pin), "PIN")
    for label in (run_id, executor_id):
        need(type(label) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{2,127}", label),
             "IDENTITY")
    need(run_id.startswith("moc-list-"), "IDENTITY")
    checkout, root = Path(checkout).absolute(), Path(root).absolute()
    need(os.name == "posix" and checkout.resolve() == checkout
         and root.resolve() == root and root != checkout
         and root not in checkout.parents and checkout not in root.parents
         and root.name.startswith("moc-list-")
         and not any("twtc" in p.casefold() or "cksmh" in p.casefold()
                     or p.casefold() == "docs" for p in root.parts),
         "ROOT")
    paths = ("scripts/p30_offline_source_adapters.py",
             "tests/p30/test_p30_offline_source_adapters.py")
    need(Path(__file__).resolve() == checkout / paths[0], "RUNNING_SOURCE")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", str(checkout), *args],
                                  check=True, capture_output=True, text=True,
                                  timeout=15, env=env).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            raise ValueError("MOC_LIST_ADMISSION_GIT_HOLD") from None

    def verify_checkout():
        need(git("rev-parse", "--show-toplevel") == str(checkout)
             and git("rev-parse", "HEAD") == expected_head, "HEAD")
        for path, pin in zip(paths, (expected_source_blob, expected_test_blob)):
            member = checkout / path
            need(member.resolve() == member and member.is_file()
                 and git("rev-parse", "HEAD:" + path) == pin
                 and git("hash-object", "--no-filters", str(member)) == pin, "BLOB")

    verify_checkout()
    need(not VENUE_NATIVE_OWNER_GRANT_SHA256 and not MOC_LIST_OWNER_GRANT_SHA256,
         "ACTIVE_GRANT")
    # Evidence is independently pinned and lives outside the untouched state root.
    need(type(expected_terms_sha256) is str and
         re.fullmatch(r"[0-9a-f]{64}", expected_terms_sha256) and
         expected_terms_sha256 != "0" * 64, "TERMS_PIN")
    terms = Path(terms_path).absolute()
    need(terms.resolve() == terms and terms != root and root not in terms.parents
         and checkout not in terms.parents, "TERMS_PATH")

    def verify_terms():
        try:
            handle = os.open(terms, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(handle, "rb") as stream:
                before = os.fstat(stream.fileno())
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                     and 0 < before.st_size <= 1048576, "TERMS_FILE")
                raw = stream.read(1048577)
                after = os.fstat(stream.fileno())
            current = terms.stat()
            def identity(st):
                return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
            need(identity(before) == identity(after) == identity(current)
                 and terms.resolve() == terms and len(raw) == before.st_size
                 and hashlib.sha256(raw).hexdigest() == expected_terms_sha256,
                 "TERMS_MISMATCH")
            return identity(before)
        except OSError:
            raise ValueError("MOC_LIST_ADMISSION_TERMS_READ_HOLD") from None

    terms_identity = verify_terms()
    fd = None
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        observed = os.fstat(fd)
        need(observed.st_uid == os.getuid() and stat.S_IMODE(observed.st_mode) == 0o700,
             "PRIVATE_ROOT")
        # Never clean or reuse a state directory. A consumed/partial marker is evidence.
        need(not os.listdir(fd), "NONEMPTY_ROOT")
        verify_checkout()
        current = root.stat()
        need(root.resolve() == root and (current.st_dev, current.st_ino) ==
             (observed.st_dev, observed.st_ino) and not os.listdir(fd), "ROOT_CHANGED")
        need(verify_terms() == terms_identity, "TERMS_CHANGED")
        evidence = {
            "kind": "MOC_LIST_LOCAL_ADMISSION_EVIDENCE_V1",
            "provider": "moc_open_data", "decision": "LOCAL_ADMISSION_EVIDENCE_ONLY",
            "native_get_allowed": False, "formal_publish_allowed": False,
            "candidate_commit_allowed": False, "owner_pin_active": False,
            "cross_host_exclusivity": "OWNER_ATTESTATION_REQUIRED",
            "executor_provenance": "UNVERIFIED_LOCAL_OBSERVATION",
            "source_gets": 0, "source_head": expected_head,
            "source_blob": expected_source_blob, "test_blob": expected_test_blob,
            "root": str(root), "root_dev": observed.st_dev, "root_ino": observed.st_ino,
            "run_id": run_id, "executor_id": executor_id,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "terms_evidence_sha256": expected_terms_sha256,
            "terms_evidence_bytes": terms_identity[2],
            "terms_review": "OWNER_REVIEW_REQUIRED",
            "list_url": MOC_LIST_URL, "robots_url": MOC_ROBOTS_URL,
            "robots404_review_approved": False,
            "proposed_scope": {"robots": 1, "list": 1, "same_id_detail": 0,
                               "min_gap_seconds": 60, "concurrency": 1,
                               "http_403_429": "STOP", "robots_404": "REVIEW_REQUIRED",
                               "retry": 0, "redirect": False, "publication": False},
            "scope_authorization": "NOT_GRANTED",
        }
        evidence["evidence_sha256"] = _venue_grant_sha(evidence)
        return evidence
    except OSError:
        raise ValueError("MOC_LIST_ADMISSION_ROOT_READ_HOLD") from None
    finally:
        if fd is not None:
            os.close(fd)


def verify_venue_terminal_receipt(root, grant_sha256, expected_result_sha256):
    """Offline integrity and linkage only; neither authenticates a host nor grants GET/CAS."""
    import os
    import stat

    def need(condition, reason):
        if not condition:
            raise ValueError("VENUE_TERMINAL_" + reason + "_HOLD")

    def sha(value):
        return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None

    def read_member(fd, name):
        # Descriptor-relative, bounded regular-file reads; never follow a link or block on a FIFO.
        handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(handle, "rb") as stream:
            need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "MEMBER")
            raw = stream.read(LIMIT + 1)
        need(len(raw) <= LIMIT, "SIZE")
        return raw

    def obj(raw):
        value = json.loads(raw)
        need(type(value) is dict, "SCHEMA")
        return value

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    need(sha(grant_sha256) and sha(expected_result_sha256), "PIN")
    root = Path(root).absolute()
    need(os.name == "posix" and root.resolve() == root
         and not any(p.casefold() == "docs" for p in root.parts), "ROOT")
    prefix = "venue-native-" + grant_sha256
    root_fd = None
    cap_fd = None
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        raw = read_member(root_fd, prefix + ".result.json")
        need(digest(raw) == expected_result_sha256, "RESULT_SHA")
        result = obj(raw)
        need(result.get("kind") == "VENUE_NATIVE_ATTEMPT_REVIEW_V1"
             and result.get("grant_sha256") == grant_sha256
             and result.get("formal_publish_allowed") is False
             and result.get("candidate_commit_allowed") is False
             and result.get("decision") in ("HOLD", "NATIVE_CAPTURE_REVIEW_ONLY"), "RESULT")
        directory = result.get("capture_directory")
        artifacts = result.get("capture_artifacts")
        allowed = {"diagnostics.json", "capture.json", "robots.txt", "list.html", "detail.html"}
        need(type(directory) is str and re.fullmatch(r"venue-capture-[A-Za-z0-9_-]+", directory)
             and type(artifacts) is dict and "diagnostics.json" in artifacts
             and set(artifacts) <= allowed, "INDEX")
        success = result["decision"] == "NATIVE_CAPTURE_REVIEW_ONLY"
        need(not success or set(artifacts) == allowed, "INCOMPLETE")
        consumed = obj(read_member(root_fd, prefix + ".consumed.json"))
        grant = consumed.get("grant")
        need(type(grant) is dict and _venue_grant_sha(grant) == grant_sha256
             and consumed.get("grant_sha256") == grant_sha256
             and consumed.get("state") == "CONSUMED_BEFORE_GET"
             and grant.get("kind") == "VENUE_NATIVE_OWNER_SINGLE_EXECUTOR_ONCE_V1"
             and grant.get("provider") in ("twtc", "cksmh"), "GRANT")
        provider = grant["provider"]
        marker = obj(read_member(root_fd, "venue-native-" + provider + ".source-consumed.json"))
        need(marker == {"grant_sha256": grant_sha256, "source_host": SOURCES[provider][0],
                        "state": "SOURCE_ONCE_CONSUMED"}, "SOURCE_MARKER")
        claim = obj(read_member(root_fd, prefix + ".remote-claim.json"))
        ref = "refs/heads/source-claims/venue-once-" + provider + "-" + digest(grant["run_id"].encode())
        need(claim == result.get("remote_claim")
             and claim.get("grant_sha256") == grant_sha256 and claim.get("ref") == ref
             and claim.get("anchor_sha") == VENUE_CLAIM_ANCHOR
             and claim.get("ruleset_id") == VENUE_CLAIM_RULESET
             and claim.get("decision") == "REMOTE_ONCE_CLAIM_CREATED_AND_READ_BACK", "CLAIM")
        cap_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
        need(set(os.listdir(cap_fd)) == set(artifacts), "MEMBER_SET")
        members = {}
        for name, pin in artifacts.items():
            body = read_member(cap_fd, name)
            need(type(pin) is dict and set(pin) == {"sha256", "bytes"}
                 and type(pin["bytes"]) is int and pin["bytes"] == len(body)
                 and pin["sha256"] == digest(body), "MEMBER_SHA")
            members[name] = body
        diagnostic = obj(members["diagnostics.json"])
        attempts = result.get("attempts")
        need(type(attempts) is list and 0 <= len(attempts) <= 3
             and type(result.get("network_attempts")) is int
             and result["network_attempts"] == len(attempts), "ATTEMPTS")
        need(diagnostic.get("kind") == "VENUE_NATIVE_CAPTURE_DIAGNOSTICS_V1"
             and diagnostic.get("provider") == provider
             and diagnostic.get("run_id") == grant.get("run_id")
             and diagnostic.get("executor_id") == grant.get("executor_id")
             and diagnostic.get("decision") == result["decision"]
             and diagnostic.get("native_get_allowed") is False
             and diagnostic.get("formal_publish_allowed") is False
             and diagnostic.get("network_attempts") == len(attempts), "DIAGNOSTIC")
        urls = ["https://" + SOURCES[provider][0] + "/robots.txt",
                {"twtc": "https://twtc.com.tw/exhibition?p=home",
                 "cksmh": "https://event.culture.tw/mocweb/reg/CKSMH/Query.list.ctr"}[provider]]
        names = ("robots.txt", "list.html", "detail.html")
        observed = 0
        sidecars = set()
        for index, attempt in enumerate(attempts):
            need(type(attempt) is dict and type(attempt.get("url")) is str, "ATTEMPT")
            url = attempt["url"]
            need((url == urls[index] if index < 2 else
                  _canonical_event_url(provider, url) is not None
                  and _canonical_event_url(provider, url)[1] == url), "URL")
            pending = prefix + "-%d.pending.json" % index
            response = prefix + "-%d.response.json" % index
            sidecars.add(pending)
            need(obj(read_member(root_fd, pending)) == {k: attempt[k] for k in
                 ("url", "attempted_at")}, "PENDING")
            if "http_status" in attempt:
                sidecars.add(response)
                observed += 1
                receipt = obj(read_member(root_fd, response))
                need(receipt == {k: v for k, v in attempt.items()
                                 if k not in ("url", "attempted_at")}, "RESPONSE")
                status = receipt.get("http_status")
                need(type(status) is int and 100 <= status <= 599
                     and (status == 200 or index == len(attempts) - 1), "STATUS")
                need(receipt.get("response_body_read") is (status == 200)
                     and (sha(receipt.get("body_sha256")) if status == 200
                          else receipt.get("body_sha256") is None), "BODY")
                if names[index] in members:
                    need(status == 200 and digest(members[names[index]]) ==
                         receipt["body_sha256"], "BODY_SHA")
            else:
                need(index == len(attempts) - 1 and names[index] not in members, "PENDING")
        need({n for n in os.listdir(root_fd) if n.startswith(prefix + "-")
              and n.endswith((".pending.json", ".response.json"))} == sidecars, "SIDECAR_SET")
        need(result.get("observed_http_responses") == observed
             and diagnostic.get("observed_http_responses") == observed, "COUNT")
        for index, name in enumerate(names):
            if name in members:
                need(index < len(attempts) and attempts[index].get("http_status") == 200,
                     "UNBOUND_BODY")
        if "capture.json" in members:
            capture = obj(members["capture.json"])
            need(capture.get("provider") == provider and type(capture.get("details")) is dict
                 and len(capture["details"]) <= 1, "CAPTURE")
            records = [(1, capture.get("list"))] + [(2, r) for r in capture["details"].values()]
            for index, record in records:
                need(type(record) is dict and record.get("body_file") == names[index]
                     and names[index] in members and index < len(attempts), "CAPTURE_MEMBER")
                receipt = record.get("receipt")
                need(type(receipt) is dict and receipt.get("run_id") == grant.get("run_id")
                     and receipt.get("executor_id") == grant.get("executor_id")
                     and receipt.get("requested_url") == attempts[index]["url"]
                     and receipt.get("final_url") == attempts[index]["url"]
                     and receipt.get("body_sha256") == digest(members[names[index]])
                     and receipt.get("observed_at") == attempts[index].get("observed_at")
                     and receipt.get("http_status") == 200, "CAPTURE_BINDING")
        if success:
            need(len(attempts) == observed == 3 and len(capture["details"]) == 1
                 and all(a.get("http_status") == 200 for a in attempts), "SUCCESS")
        return {"kind": "VENUE_TERMINAL_OFFLINE_VERIFICATION_V1",
                "decision": "INTEGRITY_MATCH_REVIEW_ONLY", "native_decision": result["decision"],
                "grant_sha256": grant_sha256, "result_sha256": expected_result_sha256,
                "provider": provider, "run_id": grant["run_id"], "capture_directory": directory,
                "verified_members": sorted(members), "network_attempts": len(attempts),
                "observed_http_responses": observed, "executor_provenance": "UNVERIFIED_OFFLINE",
                "new_official_get": 0, "accepted_fields": 0, "published": 0,
                "native_get_allowed": False, "candidate_commit_allowed": False,
                "formal_publish_allowed": False}
    except (OSError, KeyError, TypeError, AttributeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("VENUE_TERMINAL_READ_OR_SCHEMA_HOLD") from exc
    finally:
        if cap_fd is not None:
            os.close(cap_fd)
        if root_fd is not None:
            os.close(root_fd)


def replay_venue_transcript(transcript, output_root):
    """Replay a bounded, hash-pinned transcript; never grant native access."""
    import base64
    import binascii

    if (type(transcript) is not dict or set(transcript) != {
            "kind", "provider", "run_id", "executor_id", "responses"}
            or transcript["kind"] != "VENUE_OFFLINE_TRANSCRIPT_V1"
            or type(transcript["responses"]) is not list
            or not 1 <= len(transcript["responses"]) <= 3):
        raise ValueError("VENUE_TRANSCRIPT_SCHEMA_HOLD")
    responses = []
    for row in transcript["responses"]:
        if type(row) is not dict or set(row) != {
                "requested_url", "final_url", "http_status", "content_type",
                "observed_at", "body_base64", "body_sha256"}:
            raise ValueError("VENUE_TRANSCRIPT_RESPONSE_HOLD")
        encoded = row["body_base64"]
        if type(encoded) is not str or len(encoded) > 4 * ((LIMIT + 2) // 3):
            raise ValueError("VENUE_TRANSCRIPT_BODY_HOLD")
        try:
            body = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("VENUE_TRANSCRIPT_BODY_HOLD") from None
        if hashlib.sha256(body).hexdigest() != row["body_sha256"]:
            raise ValueError("VENUE_TRANSCRIPT_SHA_HOLD")
        responses.append({**{k: v for k, v in row.items()
                            if k not in ("body_base64", "body_sha256")}, "body": body})
    consumed = 0

    def transport(url):
        nonlocal consumed
        if consumed >= len(responses) or responses[consumed]["requested_url"] != url:
            raise ValueError("VENUE_TRANSCRIPT_SEQUENCE_HOLD")
        response = responses[consumed]
        consumed += 1
        return response

    result = produce_venue_native_capture(
        provider=transcript["provider"], run_id=transcript["run_id"],
        executor_id=transcript["executor_id"], fixture_transport=transport,
        output_root=output_root, mode="ISOLATED_TRANSPORT_REPLAY_ONLY")
    result["transcript_consumed"] = consumed
    result["transcript_total"] = len(responses)
    if consumed != len(responses):
        result["transcript_decision"] = "HOLD_UNUSED_TRANSCRIPT_RESPONSES"
    else:
        result["transcript_decision"] = result["diagnostics"]["decision"]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline selected-source LIST+DETAIL; no GET/publish")
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--manifest", type=Path)
    inputs.add_argument("--venue-native-transcript", type=Path,
                        help="Offline hash-pinned transcript; no native GET or CAS")
    inputs.add_argument("--venue-native-once", type=Path,
                        help="One-shot Owner-pinned native grant; disabled without independent pin")
    parser.add_argument("--native-output-root", type=Path)
    parser.add_argument("--transcript-output-root", type=Path)
    inputs.add_argument("--cksmh-source-routes", action="store_true")
    inputs.add_argument("--cksmh-open-data-replay", type=Path)
    inputs.add_argument("--moc-list-native-once", type=Path,
                        help="Separate Owner-pinned MOC LIST-only capture")
    parser.add_argument("--moc-native-root", type=Path)
    inputs.add_argument("--moc-terminal-root", type=Path,
                        help="Offline complete MOC terminal receipt verification; no GET/CAS")
    inputs.add_argument("--moc-list-detail-review", type=Path,
                        help="Offline pinned LIST/DETAIL review, no GET or CAS")
    parser.add_argument("--moc-detail", type=Path)
    parser.add_argument("--moc-list-sha")
    parser.add_argument("--moc-detail-sha")
    parser.add_argument("--moc-list-observed-at")
    parser.add_argument("--moc-detail-observed-at")
    parser.add_argument("--moc-uid")
    parser.add_argument("--open-data-sha")
    parser.add_argument("--open-data-observed-at")
    inputs.add_argument("--cksmh-local-admission-root", type=Path,
                        help="Read-only CKSMH local admission; no grant, claim or GET")
    inputs.add_argument("--moc-local-admission-root", type=Path,
                        help="Read-only MOC LIST root/terms evidence; never GET/Claim/CAS")
    parser.add_argument("--moc-terms-file", type=Path)
    parser.add_argument("--moc-terms-sha")
    parser.add_argument("--admission-checkout", type=Path)
    parser.add_argument("--admission-head")
    parser.add_argument("--admission-source-blob")
    parser.add_argument("--admission-test-blob")
    parser.add_argument("--admission-run-id")
    parser.add_argument("--admission-executor-id")
    inputs.add_argument("--venue-terminal-root", type=Path,
                        help="Verify sealed terminal result offline; never GET/CAS")
    parser.add_argument("--terminal-grant-sha")
    parser.add_argument("--terminal-result-sha")
    inputs.add_argument("--venue-native-capture", type=Path,
                        help="Verify caller-supplied TWTC/CKSMH native receipts; REVIEW only")
    inputs.add_argument("--export-tpac-preview", action="store_true",
                        help="Read exact CAS and print historical TPAC PWA REVIEW array only")
    inputs.add_argument("--archive-index", type=Path,
                        help="Resolve next pending batch from sealed local archive")
    inputs.add_argument("--tpac-archive-root", type=Path,
                        help="Import existing TPAC archive inventory into shared isolated CAS")
    parser.add_argument("--tpac-inventory-sha",
                        help="Exact existing TPAC archive inventory SHA256")
    parser.add_argument("--batch-limit", type=int, default=20,
                        help="Archive batch size, 1-20")
    parser.add_argument("--fixture-root", type=Path)
    parser.add_argument("--candidate-root", type=Path,
                        help="Explicit isolated Candidate CAS destination; default is read-only")
    parser.add_argument("--expected-sha",
                        help="Current Candidate SHA for CAS; omit only for first creation")
    args = parser.parse_args(argv)
    if args.moc_local_admission_root is not None:
        required = (args.admission_checkout, args.admission_head, args.admission_source_blob,
                    args.admission_test_blob, args.admission_run_id, args.admission_executor_id,
                    args.moc_terms_file, args.moc_terms_sha)
        forbidden = (args.moc_native_root, args.fixture_root, args.candidate_root, args.expected_sha,
                     args.native_output_root, args.transcript_output_root, args.tpac_inventory_sha,
                     args.terminal_grant_sha, args.terminal_result_sha, args.open_data_sha,
                     args.open_data_observed_at, args.moc_detail, args.moc_list_sha,
                     args.moc_detail_sha, args.moc_list_observed_at, args.moc_detail_observed_at,
                     args.moc_uid)
        if any(v is None for v in required) or any(v is not None for v in forbidden) or args.batch_limit != 20:
            parser.error("MOC admission requires exact pins and terms; native, DETAIL and CAS forbidden")
        report = collect_moc_list_local_admission(args.admission_checkout,
            args.moc_local_admission_root, expected_head=args.admission_head,
            expected_source_blob=args.admission_source_blob, expected_test_blob=args.admission_test_blob,
            run_id=args.admission_run_id, executor_id=args.admission_executor_id,
            terms_path=args.moc_terms_file, expected_terms_sha256=args.moc_terms_sha)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
        return 0
    if args.moc_terms_file is not None or args.moc_terms_sha is not None:
        parser.error("MOC terms options require --moc-local-admission-root")
    if args.moc_terminal_root is not None:
        if (not args.terminal_grant_sha or not args.terminal_result_sha or args.batch_limit != 20
                or any(v is not None for v in (
                    args.moc_native_root, args.fixture_root, args.candidate_root, args.expected_sha,
                    args.native_output_root, args.transcript_output_root, args.tpac_inventory_sha,
                    args.open_data_sha, args.open_data_observed_at, args.admission_checkout,
                    args.admission_head, args.admission_source_blob, args.admission_test_blob,
                    args.admission_run_id, args.admission_executor_id, args.moc_detail,
                    args.moc_list_sha, args.moc_detail_sha, args.moc_list_observed_at,
                    args.moc_detail_observed_at, args.moc_uid))):
            parser.error("MOC terminal requires exact pins; native and CAS options forbidden")
        report = verify_moc_list_terminal_receipt(args.moc_terminal_root,
            args.terminal_grant_sha, args.terminal_result_sha)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
        return 0
    if args.moc_list_native_once is not None:
        if args.moc_native_root is None or any(v is not None for v in (
                args.fixture_root, args.candidate_root, args.expected_sha, args.native_output_root,
                args.transcript_output_root, args.tpac_inventory_sha, args.terminal_grant_sha,
                args.terminal_result_sha, args.open_data_sha, args.open_data_observed_at,
                args.admission_checkout, args.admission_head, args.admission_source_blob,
                args.admission_test_blob, args.admission_run_id, args.admission_executor_id,
                args.moc_detail, args.moc_list_sha, args.moc_detail_sha,
                args.moc_list_observed_at, args.moc_detail_observed_at, args.moc_uid)):
            parser.error("MOC native LIST requires independent grant/root; no CAS or DETAIL")
        with args.moc_list_native_once.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("MOC_LIST_GRANT_SIZE_HOLD")
        result = run_moc_list_native_once(json.loads(raw), args.moc_native_root)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result["decision"] == "NATIVE_LIST_CAPTURE_REVIEW_ONLY" else 2
    if args.moc_native_root is not None:
        parser.error("MOC native root requires --moc-list-native-once")
    moc_args = (args.moc_detail, args.moc_list_sha, args.moc_detail_sha,
                args.moc_list_observed_at, args.moc_detail_observed_at, args.moc_uid)
    if args.moc_list_detail_review is not None:
        if any(v is None for v in moc_args) or any(v is not None for v in (
                args.fixture_root, args.candidate_root, args.expected_sha,
                args.native_output_root, args.transcript_output_root, args.tpac_inventory_sha,
                args.terminal_grant_sha, args.terminal_result_sha, args.open_data_sha,
                args.open_data_observed_at, args.admission_checkout, args.admission_head,
                args.admission_source_blob, args.admission_test_blob, args.admission_run_id,
                args.admission_executor_id)) or args.batch_limit != 20:
            parser.error("MOC offline review requires exact pins; native and CAS options forbidden")
        with args.moc_list_detail_review.open("rb") as stream:
            list_raw = stream.read(20_000_001)
        with args.moc_detail.open("rb") as stream:
            detail_raw = stream.read(20_000_001)
        result = evaluate_list_detail(
            list_raw=list_raw, list_sha=args.moc_list_sha,
            list_observed_at=args.moc_list_observed_at, detail_raw=detail_raw,
            detail_sha=args.moc_detail_sha, detail_observed_at=args.moc_detail_observed_at,
            expected_uid=args.moc_uid)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    if any(v is not None for v in moc_args):
        parser.error("MOC pins require --moc-list-detail-review")
    if args.cksmh_source_routes or args.cksmh_open_data_replay is not None:
        if any(v is not None for v in (args.fixture_root, args.candidate_root,
                args.expected_sha, args.native_output_root, args.transcript_output_root,
                args.tpac_inventory_sha, args.terminal_grant_sha, args.terminal_result_sha,
                args.admission_checkout, args.admission_head, args.admission_source_blob,
                args.admission_test_blob, args.admission_run_id, args.admission_executor_id)):
            parser.error("source discovery/replay is read-only; CAS and native options forbidden")
        if args.cksmh_source_routes:
            if args.open_data_sha is not None or args.open_data_observed_at is not None:
                parser.error("route discovery accepts no replay pins")
            result = plan_cksmh_source_routes()
        else:
            if args.open_data_sha is None or args.open_data_observed_at is None:
                parser.error("open data replay requires independent SHA and observation time")
            with args.cksmh_open_data_replay.open("rb") as stream:
                raw = stream.read(20_000_001)
            result = replay_cksmh_open_data(raw, expected_sha256=args.open_data_sha,
                                           observed_at=args.open_data_observed_at)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    if args.open_data_sha is not None or args.open_data_observed_at is not None:
        parser.error("open data pins require --cksmh-open-data-replay")
    admission_args = (args.admission_checkout, args.admission_head,
                      args.admission_source_blob, args.admission_test_blob,
                      args.admission_run_id, args.admission_executor_id)
    if args.cksmh_local_admission_root is not None:
        if (any(v is None for v in admission_args)
                or any(v is not None for v in (args.fixture_root, args.candidate_root,
                   args.expected_sha, args.native_output_root, args.transcript_output_root,
                   args.tpac_inventory_sha, args.terminal_grant_sha, args.terminal_result_sha))):
            parser.error("CKSMH admission requires exact pins and isolated root; CAS is forbidden")
        result = collect_cksmh_local_admission(args.admission_checkout,
                 args.cksmh_local_admission_root, expected_head=args.admission_head,
                 expected_source_blob=args.admission_source_blob,
                 expected_test_blob=args.admission_test_blob,
                 run_id=args.admission_run_id, executor_id=args.admission_executor_id)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    if any(v is not None for v in admission_args):
        parser.error("admission arguments require --cksmh-local-admission-root")
    if args.venue_terminal_root is not None:
        if (args.terminal_grant_sha is None or args.terminal_result_sha is None
                or any(v is not None for v in (args.fixture_root, args.candidate_root,
                   args.expected_sha, args.native_output_root, args.transcript_output_root,
                   args.tpac_inventory_sha))):
            parser.error("terminal verification requires independent pins; CAS is forbidden")
        print(json.dumps(verify_venue_terminal_receipt(args.venue_terminal_root,
              args.terminal_grant_sha, args.terminal_result_sha), sort_keys=True))
        return 0
    if args.terminal_grant_sha is not None or args.terminal_result_sha is not None:
        parser.error("terminal pins require --venue-terminal-root")
    if args.expected_sha is not None and args.candidate_root is None:
        parser.error("--expected-sha requires --candidate-root")
    if args.venue_native_once is not None:
        if (args.native_output_root is None or args.fixture_root is not None
                or args.candidate_root is not None or args.expected_sha is not None
                or args.tpac_inventory_sha is not None or args.transcript_output_root is not None):
            parser.error("native once requires isolated native output root; CAS is forbidden")
        with args.venue_native_once.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("VENUE_NATIVE_GRANT_SIZE_HOLD")
        result = run_venue_native_once(json.loads(raw), args.native_output_root)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result["native_attempt_review"]["decision"] == "NATIVE_CAPTURE_REVIEW_ONLY" else 2
    if args.native_output_root is not None:
        parser.error("--native-output-root requires --venue-native-once")
    if args.venue_native_transcript is not None:
        if (args.transcript_output_root is None or args.fixture_root is not None
                or args.candidate_root is not None or args.expected_sha is not None
                or args.tpac_inventory_sha is not None):
            parser.error("transcript requires isolated output root; CAS is forbidden")
        with args.venue_native_transcript.open("rb") as stream:
            raw = stream.read(4 * LIMIT + 65537)
        if len(raw) > 4 * LIMIT + 65536:
            raise ValueError("VENUE_TRANSCRIPT_SIZE_HOLD")
        result = replay_venue_transcript(json.loads(raw), args.transcript_output_root)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result["transcript_decision"] == "ISOLATED_CAPTURE_REVIEW_ONLY" else 2
    if args.transcript_output_root is not None:
        parser.error("--transcript-output-root requires --venue-native-transcript")
    if args.venue_native_capture is not None:
        if (args.fixture_root is None or args.candidate_root is not None
                or args.expected_sha is not None or args.tpac_inventory_sha is not None):
            parser.error("--venue-native-capture requires --fixture-root; CAS is forbidden")
        capture = json.loads(args.venue_native_capture.read_text(encoding="utf-8"))
        print(json.dumps(review_venue_native_capture(capture, args.fixture_root),
                         ensure_ascii=False, sort_keys=True))
        return 0
    if args.export_tpac_preview:
        if args.candidate_root is None or args.expected_sha is None or args.tpac_inventory_sha is not None:
            parser.error("--export-tpac-preview requires --candidate-root and --expected-sha only")
        print(json.dumps(project_tpac_archive_preview(args.candidate_root, args.expected_sha),
                         ensure_ascii=False, sort_keys=True))
        return 0
    if args.tpac_archive_root is not None:
        if args.candidate_root is None or args.tpac_inventory_sha is None:
            parser.error("--tpac-archive-root requires --candidate-root and --tpac-inventory-sha")
        report = {"kind": "MULTI_SOURCE_OFFLINE_FIELD_EVIDENCE_V1",
                  "scope": "SEALED_OFFLINE_REPLAY_ONLY",
                  "records": {}, "holds": {},
                  "source_states": {p: "NOT_ATTEMPTED" for p in SOURCES},
                  "listed_identities": {p: [] for p in SOURCES},
                  "new_official_get": 0, "accepted_fields": 0, "published": 0,
                  "release_state": "HARD_HOLD_NO_PUBLICATION"}
        result = commit_offline_candidate_lkg(
            report, args.candidate_root, args.expected_sha,
            tpac_archive_root=args.tpac_archive_root,
            tpac_inventory_sha=args.tpac_inventory_sha)
        snapshot = load_offline_candidate_lkg(args.candidate_root, result["sha256"])
        result["tpac_archive_identities"] = sum(
            key.startswith("tpac:") for key in snapshot["candidates"])
        print(json.dumps({"candidate_commit": result, "new_official_get": 0,
                          "accepted_fields": 0, "published": 0}, sort_keys=True))
        return 0
    if args.tpac_inventory_sha is not None:
        parser.error("--tpac-inventory-sha requires --tpac-archive-root")
    if args.fixture_root is None:
        parser.error("--fixture-root is required for manifest or archive index")
    if args.archive_index is not None:
        if args.candidate_root is None or args.expected_sha is None:
            parser.error("--archive-index requires --candidate-root and --expected-sha")
        if not 1 <= args.batch_limit <= 20:
            parser.error("--batch-limit must be 1-20")
        prior = load_offline_candidate_lkg(args.candidate_root, args.expected_sha)
        archive = json.loads(args.archive_index.read_text(encoding="utf-8"))
        data = build_partition_archive_batch(prior, archive, args.fixture_root,
                                             args.batch_limit)
    else:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = replay_offline_sources(data, args.fixture_root)
    if args.archive_index is not None:
        # Reuse the normal DETAIL parser and CAS path; ensure planning and
        # replay did not diverge before admitting any mutation.
        provider = next(iter(data["sources"]))
        intended = set(data["sources"][provider]["details"])
        inv = report["partition_inventory"].get(provider, {})
        if (report["source_states"][provider] != "REVIEW_PARTITION_ONLY"
                or set(inv.get("detail_attempt_ids", [])) != intended
                or inv.get("failed_pages")):
            raise ValueError("SOURCE_ARCHIVE_BATCH_REPLAY_HOLD")
        report["archive_batch"] = {"snapshot_sha256": args.expected_sha,
                                   "event_ids": sorted(intended),
                                   "new_official_get": 0}
    if args.candidate_root is not None:
        result = commit_offline_candidate_lkg(report, args.candidate_root, args.expected_sha)
        # Verify the persisted canonical bytes with the existing restart reader.
        load_offline_candidate_lkg(args.candidate_root, result["sha256"])
        report["candidate_commit"] = result
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
