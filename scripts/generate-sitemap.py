#!/usr/bin/env python3
"""마켓패치 홈페이지 sitemap.xml + robots.txt 자동 생성.

사용법: python3 scripts/generate-sitemap.py
- SITE_BASE_URL 환경변수로 기준 주소를 바꿀 수 있습니다.
  예: SITE_BASE_URL=https://marketpatch.example.com python3 scripts/generate-sitemap.py
- 기본값은 배포 전 자리표시자 https://marketpatch.pages.dev 입니다.
  실제 배포 주소나 별도 도메인이 정해지면 SITE_BASE_URL을 그 주소로 바꿔 다시 생성하세요.
- lastmod(마지막 수정 시각)는 data/*.json의 updated_at에서 가져옵니다.
  데이터가 갱신될 때마다 publish-update.sh가 이 스크립트를 다시 돌리므로,
  사이트맵의 수정 시각이 자동으로 최신 상태가 됩니다.
- robots.txt도 같은 기준 주소로 함께 다시 씁니다 (Sitemap 줄 동기화).
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("SITE_BASE_URL", "https://marketpatch.pages.dev").rstrip("/")


def data_updated_at(name):
    """data/<name>.json의 updated_at을 datetime으로 반환. 없으면 None."""
    try:
        raw = json.loads((ROOT / "data" / name).read_text(encoding="utf-8")).get("updated_at")
        return datetime.fromisoformat(raw) if raw else None
    except Exception:  # noqa: BLE001 - 데이터가 깨졌으면 check-data.py가 먼저 잡습니다
        return None


def file_mtime(rel):
    p = ROOT / rel
    if not p.exists():
        return None
    return datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)


def fmt(dt):
    return dt.isoformat(timespec="seconds") if dt else None


# 섹션별 lastmod는 해당 데이터 파일의 updated_at을 따릅니다.
market_at = data_updated_at("market.json")
videos_at = data_updated_at("videos.json")
apartments_at = data_updated_at("apartments.json")
summaries_at = data_updated_at("summaries.json")
index_at = max([d for d in (market_at, videos_at, apartments_at, summaries_at) if d],
               default=file_mtime("index.html"))

# (경로, lastmod, changefreq, priority)
# 앵커(#market 등)는 구글이 별도 페이지로 취급하지 않을 수 있는 힌트일 뿐입니다.
# 핵심은 메인 페이지의 lastmod가 데이터 갱신마다 새로워지는 것입니다.
entries = [
    ("/", index_at, "hourly", "1.0"),
    ("/#market", market_at, "daily", "0.9"),
    ("/#videos", videos_at, "hourly", "0.8"),
    ("/#apartments", apartments_at, "daily", "0.8"),
    ("/#archive", summaries_at, "daily", "0.6"),
    ("/#about", file_mtime("index.html"), "monthly", "0.5"),
    ("/privacy.html", file_mtime("privacy.html"), "yearly", "0.3"),
]

# 나중에 날짜별 요약 페이지(archive/2026-12-22.html 등)가 생기면 자동으로 포함합니다.
archive_dir = ROOT / "archive"
if archive_dir.is_dir():
    for page in sorted(archive_dir.glob("*.html")):
        entries.append((f"/archive/{page.name}", file_mtime(page.relative_to(ROOT)),
                        "monthly", "0.6"))

lines = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for path, lastmod, changefreq, priority in entries:
    lines.append("  <url>")
    lines.append(f"    <loc>{escape(BASE + path)}</loc>")
    if lastmod:
        lines.append(f"    <lastmod>{fmt(lastmod)}</lastmod>")
    lines.append(f"    <changefreq>{changefreq}</changefreq>")
    lines.append(f"    <priority>{priority}</priority>")
    lines.append("  </url>")
lines.append("</urlset>")
(ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")

(ROOT / "robots.txt").write_text(
    "User-agent: *\n"
    "Allow: /\n"
    "\n"
    f"Sitemap: {BASE}/sitemap.xml\n",
    encoding="utf-8",
)

print(f"sitemap.xml 생성 완료: {len(entries)}개 주소, 기준 주소 {BASE}")
print(f"robots.txt 갱신 완료: Sitemap: {BASE}/sitemap.xml")
