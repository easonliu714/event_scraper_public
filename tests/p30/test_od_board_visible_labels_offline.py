#!/usr/bin/env python3
"""Offline exact-function Board consumer regression; no acquisition or file writes."""
import ast
import re
from datetime import datetime, timedelta, timezone

import copy
import hashlib
import json
import sys

def run_board_visible_label_cases(src):
    stamp = src["utc"]("2026-12-12T10:00:00+00:00")
    row = {"ID": "board-1", "Caption": "合成展覽", "Venue": "示範展覽室",
           "Category": "展覽", "StartDate": "2026-12-01", "EndDate": "2026-12-30"}
    raw = json.dumps([row], ensure_ascii=False).encode()
    packet = src["cultureexpress_151940_list_review"](
        raw=raw, list_sha256=hashlib.sha256(raw).hexdigest(),
        catalogue=src["_CE_CATALOGUE"], observed_at=stamp, as_of=stamp)

    def board_from(doc):
        raw = json.dumps(doc, ensure_ascii=False).encode()
        return src["_build_open_data_review_board"]([(raw, hashlib.sha256(raw).hexdigest())], stamp)

    cases = [
        ("title", "合成展覽", True, "existing original title"),
        ("location", "示範展覽室", True, "existing original location"),
        ("title", "台北 Cafe\u0301 👩\u200d🎨", True, "multilingual title"),
        ("location", "★", True, "visible symbol"),
        ("title", "\u2800展覽", True, "visible with filler retained"),
        ("title", "\u200b\u200d", False, "zero width title"),
        ("location", "\u2800\u3164", False, "blank glyph location"),
        ("title", "\u0301\ufe0f", False, "marks title"),
        ("location", "\u200b\u200d", False, "zero width location"),
        ("title", "\u115f\u1160\uffa0", False, "blank glyph title"),
        ("location", "\u0301\ufe0f", False, "marks location"),
        ("title", "", False, "empty title existing guard"),
        ("location", "   ", False, "space location existing guard"),
    ]
    passed = 0
    for field, value, accepted, label in cases:
        damaged = copy.deepcopy(packet)
        damaged["review_rows"][0][field] = value
        before = copy.deepcopy(damaged)
        try:
            board = board_from(damaged)
            if not accepted:
                raise AssertionError("accepted invisible label")
            card, = board["cards"]
            assert card[field] == value, "visible label was altered"
            assert card["members"][0]["observed_labels"][field] == value
            assert board["release_state"] == src["HOLD"]
            assert board["commit_permitted"] is False and board["native_get"] == 0
            assert board["published_delta"] == 0 and board["identity_merges"] == 0
        except ValueError as exc:
            ok = not accepted and str(exc) == "OD_BOARD_ROW_BINDING_HOLD"
        except AssertionError as exc:
            ok = False
        else:
            ok = accepted
        ok = ok and damaged == before
        passed += ok
        print(("PASS" if ok else "FAIL") + " " + label)
    # A mixed snapshot must fail admission, not return partial valid cards.
    mixed = copy.deepcopy(packet)
    invalid = copy.deepcopy(mixed["review_rows"][0])
    invalid["_candidate"]["source_event_id"] = "board-2"
    invalid["_candidate"]["record_id"] = "TAIPEI151940:board-2"
    invalid["title"] = "\u200b"
    mixed["review_rows"].append(invalid)
    try:
        board_from(mixed)
        ok = False
    except ValueError as exc:
        ok = str(exc) == "OD_BOARD_ROW_BINDING_HOLD"
    passed += ok
    print(("PASS" if ok else "FAIL") + " mixed snapshot fail-closed")
    # Input packet remains intact and accepted after a rejected candidate.
    card, = board_from(packet)["cards"]
    ok = card["title"] == row["Caption"] and card["location"] == row["Venue"]
    passed += ok
    print(("PASS" if ok else "FAIL") + " original synthetic packet unchanged")
    total = len(cases) + 2
    print(f"BOARD_VISIBLE_LABEL {passed}/{total}")
    return passed == total


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_od_board_visible_labels_offline.py <source.py>")
    with open(sys.argv[1], encoding="utf-8") as stream:
        module = ast.parse(stream.read())
    def audit(event, args):
        if event.startswith(("socket.", "subprocess.", "sqlite3.connect")):
            raise RuntimeError("unexpected side effect " + event)
    sys.addaudithook(audit)
    constants = {"HOLD", "_TOURISM_7778", "_TOURISM_LICENSE", "_TOURISM_ID",
                 "_TOURISM_TZ", "_NTPC_CATALOGUE", "_NTPC_ID", "_CE_CATALOGUE",
                 "_CE_KIND", "_CE_CAP", "_CE_MAX_ROWS", "_CE_ID", "_CE_CONTACT",
                 "_CITY121340_CATALOGUE", "_CITY121340_KIND","_MOC6478_CATALOGUE", "_MOC6478_KIND", "_MOC6478_UID",  "_OD_BOARD_KIND", "_OD_CLOCK"}
    functions = {"utc", "_mark_open_data_list_only", "_tourism_match_hash",
                 "_ce_safe_text", "_ce_has_visible_label", "_ce_day", "_ce_json",
                 "cultureexpress_151940_list_review", "_od_board_catalogues",
                 "_od_period_has_ended", "_od_label_key", "_od_board_row",
                 "_build_open_data_review_board", "_od_review_clock", "_gov_od_hash"}
    kept = []
    seen = set()
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name in functions:
            kept.append(node)
            seen.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in constants:
            kept.append(node)
            seen.add(node.targets[0].id)
    assert seen == constants | functions, (constants | functions) - seen
    env = {"re": re, "json": json, "hashlib": hashlib, "datetime": datetime,
           "timedelta": timedelta, "timezone": timezone}
    exec(compile(ast.Module(body=kept, type_ignores=[]), "<exact source subset>", "exec"), env)
    return 0 if run_board_visible_label_cases(env) else 1

if __name__ == "__main__":
    sys.exit(main())
