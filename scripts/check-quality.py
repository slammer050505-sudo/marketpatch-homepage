#!/usr/bin/env python3
"""마켓패치 홈페이지 품질·신뢰도 검사.

Google이 저품질로 볼 만한 요소를 배포 전에 막습니다.
- 증시 이슈: 숫자 복붙이 아니라 무슨 일/왜 중요한지/투자 영향 해설이 있는지
- 모든 항목: 출처와 원문 링크가 있는지, 중복 제목·링크가 없는지
- 아파트: 할인율이 호가·기준가 계산과 맞는지 (틀린 숫자 방지)
- 홈페이지: 운영자 소개, 투자 권유 아님 문구, 블로그·유튜브 연결이 있는지
- 없는 평점(aggregateRating) 같은 지어낸 신뢰 신호가 없는지

사용법: python3 scripts/check-quality.py
문제가 있으면 오류를 출력하고 종료 코드 1을 반환합니다.
오래된 데이터는 경고만 하고 배포는 막지 않습니다.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors, warnings = [], []


def load(name):
    try:
        return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"{name}: JSON 읽기 실패 - {e}")
        return None


def stale(name, data, max_hours):
    raw = (data or {}).get("updated_at", "")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        errors.append(f"{name}: updated_at 형식이 잘못됐습니다 ({raw!r})")
        return
    age_h = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600
    if age_h > max_hours:
        warnings.append(f"{name}: 마지막 갱신이 {age_h:.0f}시간 전입니다 (기준 {max_hours}시간)")


market = load("market.json")
if market:
    stale("market.json", market, 72)
    for i, issue in enumerate(market.get("issues", [])):
        where = f"market.json issues[{i}] '{issue.get('title', '')[:20]}'"
        for field, label in [("what", "무슨 일"), ("why", "왜 중요한지"), ("impact", "투자 영향")]:
            text = (issue.get(field) or "").strip()
            if len(text) < 20:
                errors.append(f"{where}: '{label}' 해설이 너무 짧습니다 ({len(text)}자, 최소 20자)")
            if text == (issue.get("title") or "").strip():
                errors.append(f"{where}: '{label}'이 제목 복붙입니다")
        if not re.search(r"20\d\d", issue.get("source", "")):
            warnings.append(f"{where}: 출처에 날짜가 없습니다 ({issue.get('source', '')!r})")
        if not str(issue.get("url", "")).startswith("https://"):
            errors.append(f"{where}: 원문 링크가 https가 아닙니다")

videos = load("videos.json")
if videos:
    stale("videos.json", videos, 24)
    labels = [c.get("label") for c in videos.get("categories", [])]
    if labels != ["정치·경제", "연예", "스포츠", "기타"]:
        errors.append(f"videos.json: 카테고리 순서가 다릅니다 ({labels})")
    seen_urls = set()
    for cat in videos.get("categories", []):
        items = cat.get("items", [])
        if len(items) != 5:
            errors.append(f"videos.json {cat.get('label')}: Top 5가 아닙니다 (현재 {len(items)}개)")
        multiples = []
        for item in items:
            yt = item.get("youtube_url", "")
            if not re.match(r"https://www\.youtube\.com/watch\?v=[\w-]+$", yt):
                errors.append(f"videos.json '{item.get('title')}': 유튜브 영상 링크가 아닙니다 ({yt})")
            if yt in seen_urls:
                errors.append(f"videos.json '{item.get('title')}': 중복 영상입니다")
            seen_urls.add(yt)
            if item.get("url") or item.get("source"):
                errors.append(f"videos.json '{item.get('title')}': 신문/외부 출처 필드가 남아 있습니다. 유튜브 전용이어야 합니다")
            if item.get("category") != cat.get("label"):
                errors.append(f"videos.json '{item.get('title')}': 카테고리가 {cat.get('label')}와 다릅니다")
            views, subs, mult = item.get("views"), item.get("subscribers"), item.get("multiple")
            if not isinstance(views, int) or not isinstance(subs, int) or subs <= 0:
                errors.append(f"videos.json '{item.get('title')}': 조회수/구독자수가 숫자가 아닙니다")
            else:
                if views < 50000 or subs < 1000:
                    errors.append(f"videos.json '{item.get('title')}': 제외 기준(조회 5만/구독 1천) 미만입니다")
                calc = round(views / subs, 2)
                if abs(calc - mult) > 0.01:
                    errors.append(f"videos.json '{item.get('title')}': 배수 {mult}가 계산값 {calc}와 다릅니다")
                multiples.append(mult)
        if multiples != sorted(multiples, reverse=True):
            errors.append(f"videos.json {cat.get('label')}: 배수 큰 순으로 정렬되지 않았습니다")
    kws = videos.get("keywords", [])
    if not 8 <= len(kws) <= 15:
        errors.append(f"videos.json: 키워드가 8~15개가 아닙니다 (현재 {len(kws)}개)")

apts = load("apartments.json")
if apts:
    stale("apartments.json", apts, 72)
    for item in apts.get("items", []):
        low, ref, pct = item.get("lowest_eok"), item.get("reference_eok"), item.get("discount_pct")
        if low and ref and pct is not None:
            calc = round((low / ref - 1) * 100, 1)
            if abs(calc - pct) > 0.6:
                errors.append(
                    f"apartments.json '{item.get('name')}': 할인율 {pct}%가 계산값 {calc}%와 다릅니다"
                )

index = (ROOT / "index.html").read_text(encoding="utf-8")
for needle, label in [
    ("알렉스 오", "운영자 실명 소개"),
    ("투자 권유가 아닙니다", "투자 권유 아님 문구"),
    ("blog.naver.com/slammer5", "네이버 블로그 링크"),
    ("youtube.com/@alex-y2j-t5q", "유튜브 채널 링크"),
    ("출처", "출처 표시"),
]:
    if needle not in index:
        errors.append(f"index.html: {label}({needle})가 없습니다")
if "aggregateRating" in index:
    errors.append("index.html: 근거 없는 평점(aggregateRating)이 있습니다. 지어낸 신뢰 신호는 넣지 않습니다")

for w in warnings:
    print("경고:", w)
if errors:
    print("품질 검사 실패:")
    for e in errors:
        print(" -", e)
    sys.exit(1)
print("품질 검사 통과: 해설·출처·중복·할인율 계산·운영자/면책/채널 연결 모두 정상입니다.")
