#!/usr/bin/env python3
"""유튜브 전용 급등 Top 5 수집기 (신문기사 사용 안 함).

방법:
- 유튜브 검색(최근 1주 필터)에서 카테고리별 후보를 모은다.
- 각 영상의 조회수와 채널 구독자수를 유튜브 페이지 메타데이터에서 직접 읽는다.
- 배수 = 조회수 / 구독자수. 배수 큰 순 Top 5를 data/videos.json에 쓴다.
- 구독자 비공개/0, 조회수 5만 미만, 구독자 1천 미만, 7일 초과 영상은 제외한다.

yt-dlp가 없으면 ~/.cache/marketpatch-yt venv를 만들어 설치한다.
사용법: python3 scripts/collect-youtube-surging.py
"""
import json
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
QUERIES = [
    ("연애", "연애"), ("연애", "결혼"), ("연애", "열애"),
    ("정치·경제", "코스피"), ("정치·경제", "주식"), ("정치·경제", "정치"),
    ("스포츠", "축구"), ("스포츠", "야구"), ("스포츠", "농구"),
    ("기타 일반", "쇼츠"), ("기타 일반", "챌린지"), ("기타 일반", "직캠"),
    ("기타 일반", "먹방"), ("기타 일반", "브이로그"), ("기타 일반", "개그"),
    ("기타 일반", "동물"), ("기타 일반", "여행"), ("기타 일반", "화제"),
]
# 유튜브 검색 필터: 최근 1주 (sp=EgIIAw==)
SP_THIS_WEEK = "EgIIAw%3D%3D"


def ensure_ytdlp() -> str:
    for cand in ["yt-dlp", str(Path.home() / ".local/bin/yt-dlp"), "/tmp/ytvenv/bin/yt-dlp"]:
        try:
            subprocess.run([cand, "--version"], capture_output=True, check=True)
            return cand
        except Exception:
            pass
    venv = Path.home() / ".cache/marketpatch-yt"
    if not (venv / "bin/yt-dlp").exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        subprocess.run([str(venv / "bin/pip"), "install", "-q", "yt-dlp"], check=True)
    return str(venv / "bin/yt-dlp")


def run_json_lines(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    except subprocess.TimeoutExpired:
        return []
    rows = []
    for line in out.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def main():
    ytdlp = ensure_ytdlp()
    found = {}  # id -> (category, flat views)

    def search(entry):
        category, query = entry
        url = ("https://www.youtube.com/results?search_query="
               + urllib.parse.quote(query) + "&sp=" + SP_THIS_WEEK)
        rows = run_json_lines([ytdlp, "--flat-playlist", "--playlist-end", "15",
                               "-j", "--no-warnings", url])
        return category, rows

    with ThreadPoolExecutor(max_workers=6) as pool:
        for category, rows in pool.map(search, QUERIES):
            for r in rows:
                vid, views = r.get("id"), r.get("view_count") or 0
                if vid and views >= 50000 and vid not in found:
                    found[vid] = (category, views)
    # 조회수 상위 100개만 상세 조회 (실행 시간 제한)
    candidates = {vid: cat for vid, (cat, _) in
                  sorted(found.items(), key=lambda kv: kv[1][1], reverse=True)[:100]}
    print(f"후보 {len(candidates)}개")

    cutoff = (datetime.now(KST) - timedelta(days=7)).strftime("%Y%m%d")

    def fetch(entry):
        vid, category = entry
        rows = run_json_lines([ytdlp, "-j", "--no-warnings",
                               f"https://www.youtube.com/watch?v={vid}"])
        if not rows:
            return None
        d = rows[0]
        views, subs = d.get("view_count"), d.get("channel_follower_count")
        upload = d.get("upload_date") or ""
        if not views or not subs or subs < 1000 or views < 50000:
            return None
        if upload and upload < cutoff:
            return None
        return {
            "title": d.get("title", ""),
            "channel": d.get("channel", ""),
            "category": category,
            "views": views,
            "subscribers": subs,
            "multiple": round(views / subs, 2),
            "published_at": f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if len(upload) == 8 else upload,
            "youtube_url": f"https://www.youtube.com/watch?v={vid}",
        }

    with ThreadPoolExecutor(max_workers=12) as pool:
        items = [x for x in pool.map(fetch, candidates.items()) if x]
    items.sort(key=lambda x: x["multiple"], reverse=True)
    top5 = items[:5]
    if len(top5) < 5:
        print(f"오류: 조건을만족하는 영상이 {len(top5)}개뿐입니다. 기존 데이터를 유지합니다.")
        sys.exit(1)
    now = datetime.now(KST).isoformat(timespec="seconds")
    data = {
        "updated_at": now,
        "measured_at": now,
        "method": "유튜브 전용: 최근 7일 영상 중 조회수÷구독자수 배수가 큰 순 Top 5. "
                  "조회수 5만 미만·구독자 1천 미만·구독자 비공개 채널 제외. 신문기사 사용 안 함.",
        "note": "조회수와 구독자수는 측정 시각에 유튜브에서 직접 확인한 값입니다.",
        "items": top5,
    }
    (ROOT / "data/videos.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for i, v in enumerate(top5, 1):
        print(f"{i}. {v['multiple']}배 | 조회 {v['views']:,} / 구독 {v['subscribers']:,} | "
              f"{v['channel']} | {v['title'][:50]}")


if __name__ == "__main__":
    main()
