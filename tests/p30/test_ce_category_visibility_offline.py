#!/usr/bin/env python3
"""Exact-source offline CultureExpress optional Category evidence regression."""
import ast
import copy
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from itertools import permutations

def exact_env(source_text):
    const = {"HOLD", "_TOURISM_LICENSE", "_TOURISM_TZ", "_CE_CATALOGUE",
             "_CE_KIND", "_CE_CAP", "_CE_MAX_ROWS", "_CE_ID", "_CE_CONTACT"}
    funcs = {"utc", "_tourism_match_hash", "_ce_safe_text", "_ce_has_visible_label",
             "_ce_day", "_ce_json", "_mark_open_data_list_only", "cultureexpress_151940_list_review"}
    module = ast.parse(source_text)
    keep, seen = [], set()
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name in funcs:
            keep.append(node)
            seen.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in const:
            keep.append(node)
            seen.add(node.targets[0].id)
    assert seen == const | funcs, (const | funcs) - seen
    env = {"re": re, "json": json, "hashlib": hashlib, "datetime": datetime,
           "timedelta": timedelta, "timezone": timezone}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "<exact source subset>", "exec"), env)
    return env

def run_cases(src):
    stamp = src["utc"]("2026-12-12T09:00:00+00:00")
    def row(event_id, **overrides):
        return dict({"ID": event_id, "Caption": "合成展覽", "Venue": "文化場館",
                     "Category": "展覽", "StartDate": "2026/12/12", "EndDate": "2026-12-18",
                     "ContactPerson": "PRIVATE_NAME", "ContactTel": "02-1234-5678",
                     "ImageFile": "https://unsuitable.invalid/pic", "TicketPrice": 50,
                     "SessionStartDate": "2026-12-12T10:00:00"}, **overrides)
    def run(rows):
        before = copy.deepcopy(rows)
        raw = json.dumps(rows, ensure_ascii=False).encode()
        result = src["cultureexpress_151940_list_review"](
            raw=raw, list_sha256=hashlib.sha256(raw).hexdigest(),
            catalogue=src["_CE_CATALOGUE"], observed_at=stamp, as_of=stamp)
        assert rows == before
        assert result["release_state"] == src["HOLD"]
        assert result["commit_permitted"] is False and result["detail_decision"] == "HOLD"
        assert result["native_get"] == result["published_delta"] == 0
        assert all(x["price"] == "未確認" and x["_candidate"]["field_evidence"]["Price"] == "UNKNOWN"
                   and x["_candidate"]["field_evidence"]["Showtimes"] == "UNKNOWN"
                   for x in result["review_rows"])
        return result
    def check(rows, expected, count, dup=None):
        d = run(rows)
        got = {r["_candidate"]["source_event_id"]:
               (r["_candidate"]["source_category"], r["_candidate"]["field_evidence"]["Category"])
               for r in d["review_rows"]}
        assert got == {key: (val, "LIST_ONLY" if val is not None else "UNKNOWN") for key, val in expected.items()}, got
        assert d["coverage"]["category_present"] == count, d["coverage"]
        assert d["coverage"]["candidate_rows"] == len(expected)
        assert d["coverage"]["invalid_rows"] == 0 and d["coverage"]["ambiguous_ids"] == 0
        if dup is not None:
            assert d["coverage"]["duplicate_identical_rows"] == dup, d["coverage"]
    cases = []
    for name, value, expected in [
        ("normal", "展覽", "展覽"), ("padded", "  展覽  ", "展覽"),
        ("multilingual", "Sa\u0301 文化👩\u200d🎨", "Sa\u0301 文化👩\u200d🎨"),
        ("symbol", "★", "★"), ("visible with filler", "\u2800展覽", "\u2800展覽"),
        ("zero width", "\u200b\u200d", None), ("filler", "\u115f\u1160\u2800\u3164\uffa0", None),
        ("marks only", "\u0301\ufe0f", None), ("blank", "  ", None),
        ("contact shaped", "00-0000-0000", None), ("non-string", 5, None),
        ("null", None, None)]:
        cases.append((name, [row("one", Category=value)], {"one": expected},
                      int(expected is not None), 0))
    missing = row("one")
    del missing["Category"]
    cases.append(("missing", [missing], {"one": None}, 0, 0))
    cases.append(("valid and invisible distinct IDs", [row("one"), row("two", Category="\u200b")],
                  {"one": "展覽", "two": None}, 1, 0))
    cases.append(("unanimous visible duplicate", [row("one"), row("one", Category=" 展覽 ")],
                  {"one": "展覽"}, 1, 1))
    cases.append(("conflicting valid duplicate", [row("one"), row("one", Category="親子")],
                  {"one": None}, 0, 0))
    cases.append(("same invisible duplicate", [row("one", Category="\u200b"), row("one", Category="\u200b")],
                  {"one": None}, 0, 1))
    cases.append(("distinct unavailable duplicate", [row("one", Category="\u0301"), row("one", Category=None)],
                  {"one": None}, 0, 1))
    for i, order in enumerate(permutations([row("one", Category="展覽"), row("one", Category="\u2800"),
                                            row("one", Category=None)])):
        cases.append((f"unknown vs visible permutation {i+1}", list(order), {"one": None}, 0, 1))
    passed = 0
    for name, rows, expected, count, dup in cases:
        try:
            check(rows, expected, count, dup)
        except AssertionError as ex:
            print(f"FAIL {name}: {ex}")
        else:
            passed += 1
            print(f"PASS {name}")
    print(f"CE_CATEGORY_VISIBILITY {passed}/{len(cases)}")
    return passed == len(cases)

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_ce_category_visibility_offline.py <source.py>")
    with open(sys.argv[1], encoding="utf-8") as f:
        source = f.read()
    def audit(event, _args):
        if event.startswith(("socket.", "subprocess.", "sqlite3.connect")):
            raise RuntimeError("unexpected side effect " + event)
    sys.addaudithook(audit)
    return 0 if run_cases(exact_env(source)) else 1

if __name__ == "__main__":
    sys.exit(main())
