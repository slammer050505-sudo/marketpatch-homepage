#!/usr/bin/env python3
"""마켓패치 홈페이지 데이터 JSON 검사.

사용법: python3 scripts/check-data.py
- 네 개 JSON 파일이 올바른 형식인지
- 필수 항목과 출처·기준 시각이 들어 있는지 확인합니다.
하나라도 문제가 있으면 오류를 출력하고 종료 코드 1을 반환합니다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors = []


def load(name):
    path = ROOT / "data" / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"{name}: JSON 읽기 실패 - {e}")
        return None


def need(obj, keys, where):
    for k in keys:
        if not obj.get(k):
            errors.append(f"{where}: '{k}' 항목이 비어 있습니다")


market = load("market.json")
if market:
    need(market, ["updated_at", "date_label", "headline", "indices", "issues"], "market.json")
    for i, idx in enumerate(market.get("indices", [])):
        need(idx, ["name", "value", "rate", "as_of"], f"market.json indices[{i}]")
    for i, issue in enumerate(market.get("issues", [])):
        need(issue, ["title", "what", "why", "impact", "source", "url"], f"market.json issues[{i}]")

videos = load("videos.json")
if videos:
    need(videos, ["updated_at", "measured_at", "method", "items"], "videos.json")
    if len(videos.get("items", [])) != 5:
        errors.append(f"videos.json: Top 5가 아닙니다 (현재 {len(videos.get('items', []))}개)")
    for i, item in enumerate(videos.get("items", [])):
        need(item, ["title", "channel", "category", "views", "subscribers", "multiple",
                    "published_at", "youtube_url"], f"videos.json items[{i}]")

apts = load("apartments.json")
if apts:
    need(apts, ["updated_at", "check_date", "note", "items"], "apartments.json")
    for i, item in enumerate(apts.get("items", [])):
        need(item, ["name", "lowest_eok", "reference_eok", "discount_pct", "source", "url"],
             f"apartments.json items[{i}]")

summaries = load("summaries.json")
if summaries:
    need(summaries, ["updated_at", "items"], "summaries.json")
    for i, item in enumerate(summaries.get("items", [])):
        need(item, ["date", "headline", "url"], f"summaries.json items[{i}]")

if errors:
    print("데이터 검사 실패:")
    for e in errors:
        print(" -", e)
    sys.exit(1)

print("데이터 검사 통과: market / videos / apartments / summaries 모두 정상입니다.")
