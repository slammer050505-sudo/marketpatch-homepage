#!/usr/bin/env python3
"""유튜브 전용 급등 수집기 (신문기사 사용 안 함).

- 카테고리 순서: 정치·경제, 연예, 스포츠, 기타. 각 카테고리 Top 5.
- 유튜브 검색(최근 1주)에서 카테고리별 후보를 모아 조회수·구독자수를 직접 측정.
- 배수 = 조회수 / 구독자수. 구독자 비공개, 조회수 5만 미만, 구독자 1천 미만,
  7일 초과, 미성년자 중심·미확인 폭로성 제목은 제외.
- 오늘의 급등 키워드: 카테고리 Top 5 영상 제목에서 추출한 단어 빈도·배수 가중.
사용법: python3 scripts/collect-youtube-surging.py
"""
import json
import re
import subprocess
import sys
import urllib.parse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
CATEGORIES = ["정치·경제", "연예", "스포츠", "기타"]
QUERIES = [
    ("정치·경제", q) for q in ["코스피", "주식", "정치", "경제", "환율", "금리", "대통령", "국회", "부동산", "삼성전자"]
] + [
    ("연예", q) for q in ["연예", "아이돌", "드라마", "영화", "열애", "결혼", "가수", "배우", "예능", "직캠"]
] + [
    ("스포츠", q) for q in ["축구", "야구", "농구", "배구", "골프", "손흥민", "K리그", "프로야구"]
] + [
    ("기타", q) for q in ["먹방", "여행", "브이로그", "개그", "동물", "챌린지", "쇼츠", "화제", "요리", "게임"]
]
SP_THIS_WEEK = "EgIIAw%3D%3D"
BLOCK = ["고3", "고2", "고1", "중학생", "초등학생", "미성년", "청소년", "U18", "U-18", "U17", "U-17", "U16", "U-16", "U15", "U-15", "폭로", "학폭", "자살", "극단적", "변태", "이지혜 딸", "어린이", "유아", "동요", "키즈", "Kids", "kids", "for Children"]
STOP = set("""영상 조회수 구독자 오늘 내일 진짜 이유 방법 사람 한국 대한민국 우리 이번 지난 공개 발표
공식 논란 화제 반응 댓글 하이라이트 풀영상 다시보기 숏츠 쇼츠 shorts the and for with
이유는 결국 드디어 갑자기 충격 역대 최고 최신 근황 소식 정리 총정리 입니다 합니다 했다
있는 없는 되는 하는 보고 보고싶다 만에 하지 않고 대한 통해 위해 정말 너무 그냥 이번에 그리고 하지만 그래서 때문에 대해서 관련""".split())


def ensure_ytdlp():
    for cand in ["yt-dlp", str(Path.home() / ".local/bin/yt-dlp"),
                 str(Path.home() / ".cache/marketpatch-yt/bin/yt-dlp"), "/tmp/ytvenv/bin/yt-dlp"]:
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


def keywords_from(categories):
    """제목에서 2개 이상 영상에 등장한 단어 + 유튜브 태그로 키워드 대시보드 구성."""
    counts, weight, cats = Counter(), defaultdict(float), defaultdict(set)
    tag_counts, tag_weight, tag_cats = Counter(), defaultdict(float), defaultdict(set)
    for cat in categories:
        for v in cat["items"]:
            seen = set()
            for tok in re.findall(r"[가-힣A-Za-z][가-힣A-Za-z0-9]{1,14}", v["title"]):
                t = tok.strip()
                for suf in ["에서는", "에게서", "으로", "에서", "에게", "까지", "부터", "이다", "했다", "한다", "되는", "있는", "없는", "의", "를", "을", "이", "가", "은", "는", "에", "와", "과", "도", "만"]:
                    if len(t) > len(suf) + 1 and t.endswith(suf):
                        t = t[: -len(suf)]
                        break
                if len(t) < 2 or t in STOP or t in seen:
                    continue
                seen.add(t)
                counts[t] += 1
                weight[t] += v["multiple"]
                cats[t].add(cat["label"])
            for tag in list(dict.fromkeys(v.get("tags", [])))[:6]:
                t = str(tag).strip().lstrip("#")
                if len(t) < 2 or len(t) > 20 or t in STOP or re.search(r"[0-9a-f]{8,}", t):
                    continue
                tag_counts[t] += 1
                tag_weight[t] += v["multiple"]
                tag_cats[t].add(cat["label"])
    out, used = [], set()
    # 1순위: 제목 2개 이상 등장
    for t in sorted([t for t in counts if counts[t] >= 2],
                    key=lambda t: (counts[t], weight[t]), reverse=True):
        out.append({"keyword": t, "count": counts[t], "total_multiple": round(weight[t], 2),
                    "categories": [c for c in CATEGORIES if c in cats[t]]})
        used.add(t)
    # 2순위: 유튜브 태그 (배수 가중순)
    for t in sorted(tag_counts, key=lambda t: (tag_counts[t], tag_weight[t]), reverse=True):
        if len(out) >= 12:
            break
        if t in used:
            continue
        out.append({"keyword": t, "count": tag_counts[t],
                    "total_multiple": round(tag_weight[t], 2),
                    "categories": [c for c in CATEGORIES if c in tag_cats[t]]})
        used.add(t)
    return out[:12]


def main():
    ytdlp = ensure_ytdlp()
    found = {c: {} for c in CATEGORIES}  # cat -> id -> views

    def search(entry):
        category, query = entry
        url = ("https://www.youtube.com/results?search_query="
               + urllib.parse.quote(query) + "&sp=" + SP_THIS_WEEK)
        return category, run_json_lines([ytdlp, "--flat-playlist", "--playlist-end", "15",
                                         "-j", "--no-warnings", url])

    with ThreadPoolExecutor(max_workers=8) as pool:
        for category, rows in pool.map(search, QUERIES):
            for r in rows:
                vid, views = r.get("id"), r.get("view_count") or 0
                title = r.get("title") or ""
                if vid and views >= 50000 and not any(b in title for b in BLOCK):
                    if views > found[category].get(vid, 0):
                        found[category][vid] = views
    # 카테고리별 조회수 상위 60개 상세 조회
    cand = []
    for cat in CATEGORIES:
        top = sorted(found[cat].items(), key=lambda kv: kv[1], reverse=True)[:60]
        cand += [(vid, cat) for vid, _ in top]
        print(cat, "후보", len(top))
    cutoff = (datetime.now(KST) - timedelta(days=7)).strftime("%Y%m%d")

    def fetch(entry):
        vid, category = entry
        rows = run_json_lines([ytdlp, "-j", "--no-warnings",
                               f"https://www.youtube.com/watch?v={vid}"])
        if not rows:
            return None
        d = rows[0]
        views, subs = d.get("view_count"), d.get("channel_follower_count")
        upload, title = d.get("upload_date") or "", d.get("title", "")
        if not views or not subs or subs < 1000 or views < 50000:
            return None
        if upload and upload < cutoff:
            return None
        if any(b in title for b in BLOCK):
            return None
        return {"title": title, "channel": d.get("channel", ""), "category": category,
                "views": views, "subscribers": subs, "multiple": round(views / subs, 2),
                "published_at": f"{upload[:4]}-{upload[4:6]}-{upload[6:]}" if len(upload) == 8 else upload,
                "youtube_url": f"https://www.youtube.com/watch?v={vid}", "tags": (d.get("tags") or [])[:12]}

    with ThreadPoolExecutor(max_workers=16) as pool:
        items = [x for x in pool.map(fetch, cand) if x]
    # 같은 영상이 여러 카테고리에 있으면 배수 동일하므로 첫 카테고리(순서 우선)만 유지
    seen_ids, dedup = set(), []
    order = {c: i for i, c in enumerate(CATEGORIES)}
    for v in sorted(items, key=lambda x: order[x["category"]]):
        vid = v["youtube_url"].rsplit("=", 1)[-1]
        if vid not in seen_ids:
            seen_ids.add(vid)
            dedup.append(v)
    categories = []
    for cat in CATEGORIES:
        top5 = sorted([v for v in dedup if v["category"] == cat],
                      key=lambda x: x["multiple"], reverse=True)[:5]
        if len(top5) < 5:
            print(f"오류: {cat} 조건 충족 영상이 {len(top5)}개뿐입니다. 기존 데이터를 유지합니다.")
            sys.exit(1)
        categories.append({"id": cat, "label": cat, "items": top5})
    now = datetime.now(KST).isoformat(timespec="seconds")
    data = {
        "updated_at": now, "measured_at": now,
        "method": "유튜브 전용: 정치·경제/연예/스포츠/기타 각 카테고리 최근 7일 영상 중 "
                  "조회수÷구독자수 배수가 큰 순 Top 5. 조회수 5만 미만·구독자 1천 미만·"
                  "구독자 비공개·미성년자 중심/미확인 폭로성 영상 제외. 신문기사 사용 안 함.",
        "note": "조회수와 구독자수는 측정 시각에 유튜브에서 직접 확인한 값입니다. "
                "급등 키워드는 오늘 카테고리 Top 5 영상 제목에서 추출했습니다.",
        "categories": categories,
        "items": [v for c in categories for v in c["items"]],
        "keywords": keywords_from(categories),
    }
    (ROOT / "data/videos.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in categories:
        print(f"[{c['label']}]")
        for i, v in enumerate(c["items"], 1):
            print(f" {i}. {v['multiple']}배 조회 {v['views']:,}/구독 {v['subscribers']:,} {v['channel']} | {v['title'][:45]}")
    print("키워드:", ", ".join(k["keyword"] for k in data["keywords"]))


if __name__ == "__main__":
    main()
