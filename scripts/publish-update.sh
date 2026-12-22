#!/usr/bin/env bash
# 데이터 JSON을 고친 뒤 실행하면 검사 → 커밋 → 푸시까지 합니다.
# 푸시가 되면 Cloudflare Pages가 자동으로 홈페이지를 다시 배포합니다.
#
# 사용법: bash scripts/publish-update.sh "급등 영상 업데이트"
set -euo pipefail
cd "$(dirname "$0")/.."

MSG="${1:-데이터 업데이트 $(date '+%Y-%m-%d %H:%M KST')}"

python3 scripts/check-data.py
python3 scripts/check-quality.py

# 데이터 updated_at 기준으로 sitemap.xml의 lastmod와 robots.txt를 새로 만듭니다.
# 실제 주소가 정해지면 SITE_BASE_URL 환경변수로 기준 주소를 바꿉니다.
python3 scripts/generate-sitemap.py

if git diff --quiet && git diff --cached --quiet; then
  echo "바뀐 내용이 없어서 배포를 건너뜁니다."
  exit 0
fi

git add -A
git commit -m "$MSG"

# GitHub 저장소 slammer050505-sudo/marketpatch-homepage 에 API로 푸시합니다.
# 토큰은 보안 저장소에 있고, 헬퍼가 대리 자격증명으로 호출합니다. 수동 ZIP 업로드 없음.
# 배포 주기: 급등 영상 3시간, 아파트 하루 2회, 증시 하루 1회 (하루 최대 9회, 월 약 279회)
python3 ~/workspace/custom-connectors/custom.github/bin/github_publish.py push "$PWD" "$MSG"
echo "푸시 완료. Cloudflare Pages가 연결되면 자동으로 다시 배포합니다 (보통 1~2분)."
