const $ = s => document.querySelector(s);
const fmtDate = iso => {
  try {
    return new Intl.DateTimeFormat('ko-KR', { month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Seoul' }).format(new Date(iso)) + ' 기준';
  } catch (e) { return iso; }
};
async function load(p) {
  const r = await fetch(p, { cache: 'no-cache' });
  if (!r.ok) throw new Error(p + ' ' + r.status);
  return r.json();
}
function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function showError(el, msg) {
  if (el) el.innerHTML = '<p class="empty-state">' + esc(msg) + '</p>';
}
const num = s => parseFloat(String(s).replace(/[^0-9.\-]/g, ''));

/* 오늘 날짜 (한국시간) */
try {
  $('#cover-date').textContent = new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric', month: 'long', day: 'numeric', weekday: 'long', timeZone: 'Asia/Seoul'
  }).format(new Date());
} catch (e) { /* 날짜 표시 생략 */ }

/* 스크롤 등장 애니메이션 */
const io = ('IntersectionObserver' in window) ? new IntersectionObserver(es => {
  es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
}, { threshold: 0.08 }) : null;
function reveal(scope) {
  (scope || document).querySelectorAll('.issue,.rank-item,.card,.index-card,.apt-stat,.summary-row').forEach(el => {
    el.classList.add('reveal');
    const r = el.getBoundingClientRect();
    if (!io || r.top < window.innerHeight * 0.92) { el.classList.add('in'); return; }
    el.classList.add('pre');
    io.observe(el);
  });
}

/* 지수 미니 차트: 전일 종가(종가-등락폭, 계산값)와 종가 두 점만 표시 */
function indexChart(i) {
  const v = num(i.value), ch = num(i.change), prev = v - ch;
  const up = i.direction === 'up';
  const color = up ? '#d92d20' : '#175cd3';
  const lo = Math.min(v, prev), hi = Math.max(v, prev), pad = (hi - lo) * 0.55 || 1;
  const y = x => 46 - ((x - (lo - pad)) / ((hi + pad) - (lo - pad))) * 38;
  const y1 = y(prev).toFixed(1), y2 = y(v).toFixed(1);
  return `<svg class="index-chart" width="118" height="56" viewBox="0 0 118 56" role="img" aria-label="${esc(i.name)} 전일 대비 ${esc(i.rate)}">
    <defs><linearGradient id="g-${esc(i.name)}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity="0"/>
    </linearGradient></defs>
    <path d="M8 ${y1} L110 ${y2} L110 54 L8 54 Z" fill="url(#g-${esc(i.name)})"/>
    <line x1="8" y1="${y1}" x2="110" y2="${y2}" stroke="${color}" stroke-width="3" stroke-linecap="round"/>
    <circle cx="8" cy="${y1}" r="4" fill="#fff" stroke="${color}" stroke-width="2.5"/>
    <circle cx="110" cy="${y2}" r="4.5" fill="${color}"/>
  </svg>`;
}

async function initMarket() {
  const d = await load('data/market.json');
  $('#market-updated').textContent = d.date_label + ' · ' + fmtDate(d.updated_at);
  $('#hero-updated').textContent = d.headline;
  $('#market-headline').textContent = d.headline;
  $('#ticker').innerHTML = '<span class="ticker-label">MARKET</span>' + d.indices.map(i =>
    `<span class="ticker-item"><b>${esc(i.name)}</b> ${esc(i.value)} <span class="${esc(i.direction)}">${i.direction === 'up' ? '▲' : '▼'} ${esc(i.rate)}</span></span>`
  ).join('') + `<span class="ticker-asof">${esc(d.date_label)}</span>`;
  $('#indices').innerHTML = d.indices.map(i => {
    const prev = (num(i.value) - num(i.change)).toLocaleString('ko-KR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return `
    <div class="index-card">
      <div class="index-top"><span>${esc(i.name)}</span><span class="as-of">${esc(i.as_of)}</span></div>
      <div class="index-body">
        <div>
          <div class="index-value">${esc(i.value)}</div>
          <div class="index-change ${esc(i.direction)}">${i.direction === 'up' ? '▲' : '▼'} ${esc(i.change)} (${esc(i.rate)})</div>
          <div class="index-prev">전일 종가 ${prev}</div>
        </div>
        ${indexChart(i)}
      </div>
    </div>`;
  }).join('');
  $('#issues').innerHTML = d.issues.map((x, n) => `
    <article class="issue">
      <div class="issue-rank" aria-hidden="true">${n + 1}</div>
      <div>
        <h3>${esc(x.title)}</h3>
        <div class="issue-rows">
          <div class="issue-row"><span class="label">무슨 일</span><span>${esc(x.what)}</span></div>
          <div class="issue-row"><span class="label">왜 중요</span><span>${esc(x.why)}</span></div>
          <div class="issue-row impact-row"><span class="label">내 투자</span><span>${esc(x.impact)}</span></div>
        </div>
        <p class="source">출처: <a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.source)}</a></p>
      </div>
    </article>`).join('');
  reveal($('#market'));
}

let videoData = null;
const playSvg = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5-11-6.5Z"/></svg>';
const fmtNum = n => Number(n).toLocaleString('ko-KR');
const thumbClass = c => ({'정치·경제':'thumb-politics-economy','연예':'thumb-romance','스포츠':'thumb-sports','기타':'thumb-general'}[c] || 'thumb-general');
async function initVideos() {
  videoData = await load('data/videos.json');
  const measured = fmtDate(videoData.measured_at || videoData.updated_at);
  $('#videos-updated').textContent = measured + ' 측정';
  const cats = videoData.categories || [];
  const kws = videoData.keywords || [];
  $('#keyword-dashboard').innerHTML = kws.length ? `
    <div class="keyword-head"><h3>오늘의 급등 키워드</h3><span>${esc(measured)} 측정 · 카테고리 Top 5 제목에서 추출</span></div>
    <div class="keyword-grid">${kws.map((k, n) => `
      <div class="keyword-card"><span class="keyword-rank">${n + 1}</span><strong>${esc(k.keyword)}</strong>
      <small>${esc((k.categories || []).join(' · '))} · 영상 ${k.count}개 · 합산 ${fmtNum(k.total_multiple)}배</small></div>`).join('')}
    </div>` : '';
  const tabs = $('#video-tabs');
  const render = idx => {
    tabs.querySelectorAll('button').forEach((b, i) => {
      b.classList.toggle('active', i === idx);
      b.setAttribute('aria-pressed', String(i === idx));
    });
    const items = (cats[idx] && cats[idx].items) || [];
    $('#video-cards').innerHTML = items.length ? items.map((v, n) => `
    <article class="rank-item">
      <span class="rank-num" aria-hidden="true">${n + 1}</span>
      <a class="thumb ${thumbClass(v.category)}" href="${esc(v.youtube_url)}" target="_blank" rel="noopener" aria-label="${esc(v.title)} 유튜브 바로가기">${playSvg}<small>${esc(v.category || '유튜브')}</small></a>
      <span class="rank-body">
        <h3>${esc(v.title)}</h3>
        <span class="rank-meta">${esc(v.channel)} · ${esc(v.category || '')} · ${esc(v.published_at || '')} 게시</span>
        <span class="rank-foot"><span>조회수 <b>${fmtNum(v.views)}</b> · 구독자 ${fmtNum(v.subscribers)}</span><b>구독자 대비 ${Number(v.multiple).toLocaleString('ko-KR')}배</b></span>
        <span class="rank-links">
          <a class="rank-link rank-link-youtube" href="${esc(v.youtube_url)}" target="_blank" rel="noopener">${playSvg}유튜브 바로가기</a>
        </span>
      </span>
    </article>`).join('') : '<p class="empty-state">아직 수집된 영상이 없습니다. 다음 갱신에서 채워집니다.</p>';
    reveal($('#video-cards'));
  };
  tabs.innerHTML = cats.map((c, i) => `<button type="button" data-cat="${i}" aria-pressed="${i === 0}">${esc(c.label)} Top 5</button>`).join('');
  tabs.querySelectorAll('button').forEach(b => b.addEventListener('click', () => render(Number(b.dataset.cat))));
  render(0);
}

let aptData = null;
function spark(item) {
  const ref = item.reference_eok, low = item.lowest_eok;
  const max = Math.max(ref, low) * 1.04, min = Math.min(ref, low) * 0.94;
  const y = v => 56 - ((v - min) / (max - min)) * 38;
  const gid = 'apt-' + item.name.replace(/[^a-zA-Z0-9]/g, '') + Math.round(low * 100);
  return `<svg class="spark" viewBox="0 0 300 72" preserveAspectRatio="none" role="img" aria-label="기준가 ${ref}억 대비 최저 호가 ${low}억 그래프">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#175cd3" stop-opacity=".18"/><stop offset="1" stop-color="#175cd3" stop-opacity="0"/>
    </linearGradient></defs>
    <line x1="16" y1="${y(ref)}" x2="284" y2="${y(ref)}" stroke="#d9e0e7" stroke-width="1" stroke-dasharray="4 4"/>
    <path d="M16 ${y(ref)} Q150 ${y((ref + low) / 2)} 284 ${y(low)} L284 70 L16 70 Z" fill="url(#${gid})"/>
    <path d="M16 ${y(ref)} Q150 ${y((ref + low) / 2)} 284 ${y(low)}" fill="none" stroke="#16324f" stroke-width="3" stroke-linecap="round"/>
    <circle cx="16" cy="${y(ref)}" r="4.5" fill="#fff" stroke="#9aa3ad" stroke-width="2.5"/>
    <circle cx="284" cy="${y(low)}" r="5.5" fill="#e85d04" stroke="#fff" stroke-width="2"/>
    <text x="16" y="13" font-size="11.5" font-weight="700" fill="#6b7280">기준가 ${ref}억</text>
    <text x="228" y="13" font-size="11.5" font-weight="900" fill="#b84a03">최저 ${low}억</text>
  </svg>`;
}
function renderApts(filter) {
  const items = aptData.items
    .filter(i => filter === 'all' || i.group === filter)
    .slice().sort((a, b) => a.discount_pct - b.discount_pct);
  $('#apt-cards').innerHTML = items.length ? items.map(i => {
    const gap = (i.reference_eok - i.lowest_eok).toFixed(2).replace(/\.?0+$/, '');
    return `
    <a class="card" href="${esc(i.url)}" target="_blank" rel="noopener">
      <div class="card-top"><span class="pill ${i.group === 'hangang' ? 'pill-navy' : 'pill-soft'}">${i.group === 'hangang' ? '한강변' : '대단지 신축'}</span><span class="card-area">${esc(i.area)}</span></div>
      <h3>${esc(i.name)}</h3>
      <div class="meta">${Number(i.households).toLocaleString('ko-KR')}세대 · ${esc(i.moved_in)} 입주 · ${esc(i.size)} · ${esc(i.floor)}</div>
      <div class="price-row">
        <span class="price">${esc(i.lowest_eok)}<small>억 원</small></span>
        <span class="discount-badge">▼ ${esc(Math.abs(i.discount_pct))}%</span>
      </div>
      <div class="ref-line">기준가 <b>${esc(i.reference_eok)}억</b> 대비 <b>${gap}억</b> 낮음 (근사)</div>
      ${spark(i)}
      <div class="card-foot"><span>출처 ${esc(i.source)}</span><span>${esc(aptData.check_date)} 확인</span></div>
    </a>`;
  }).join('') : '<p class="empty-state">해당 분류 매물이 없습니다.</p>';
  reveal($('#apt-cards'));
}
async function initApts() {
  aptData = await load('data/apartments.json');
  $('#apartments-updated').textContent = aptData.check_date + ' 확인 · ' + fmtDate(aptData.updated_at);
  const items = aptData.items;
  const best = items.slice().sort((a, b) => a.discount_pct - b.discount_pct)[0];
  const avg = (items.reduce((s, i) => s + i.discount_pct, 0) / items.length).toFixed(1);
  $('#apt-summary').innerHTML = `
    <dl class="apt-stat"><dt>모니터링 단지</dt><dd>${items.length}곳<small>30~35평</small></dd></dl>
    <dl class="apt-stat"><dt>가장 큰 할인 (근사)</dt><dd>${esc(best.discount_pct)}%<small>${esc(best.name)}</small></dd></dl>
    <dl class="apt-stat"><dt>평균 할인율 (근사)</dt><dd>${avg}%<small>${esc(aptData.check_date)} 확인</small></dd></dl>`;
  document.querySelectorAll('#apt-filters button').forEach(b => b.addEventListener('click', () => {
    document.querySelectorAll('#apt-filters button').forEach(x => { x.classList.remove('active'); x.setAttribute('aria-pressed', 'false'); });
    b.classList.add('active'); b.setAttribute('aria-pressed', 'true');
    renderApts(b.dataset.filter);
  }));
  renderApts('all');
  reveal($('#apartments'));
}

async function initSummaries() {
  const d = await load('data/summaries.json');
  $('#summary-list').innerHTML = (d.items.length ? d.items.map(s => `
    <a class="summary-row" href="${esc(s.url)}" target="_blank" rel="noopener">
      <span class="summary-date">${esc(s.date)}</span>
      <span class="summary-headline">${esc(s.headline)}</span>
    </a>`).join('') : '')
    + '<p class="timeline-note">새 요약은 거래일 장 마감 후 하루 한 페이지씩 쌓입니다. 자세한 해설은 블로그와 유튜브에서 확인하세요.</p>';
  reveal($('#summary-list'));
}

const jobs = [
  [initMarket, '#issues', '증시 요약을 불러오지 못했습니다. 잠시 후 다시 확인해 주세요.'],
  [initVideos, '#video-cards', '급등 영상을 불러오지 못했습니다. 잠시 후 다시 확인해 주세요.'],
  [initApts, '#apt-cards', '아파트 급매물을 불러오지 못했습니다. 잠시 후 다시 확인해 주세요.'],
  [initSummaries, '#summary-list', '지난 요약을 불러오지 못했습니다.']
];
jobs.forEach(([fn, sel, msg]) => fn().catch(err => { console.error(err); showError($(sel), msg); }));
