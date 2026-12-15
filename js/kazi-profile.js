injectSharedModals();

const k = KAZIS.find(x => x.id === new URLSearchParams(location.search).get('id')) || KAZIS[0];
document.title = k.name + ' — ইউনুস কাজী অফিস';
const si = statusInfo(k.status),
  ri = ratingInfo(k),
  revs = getKaziReviews(k.id),
  lic = licenseOf(k);

document.getElementById('profilePhotoCol').innerHTML = kaziAvatar(k, 'profile-photo');

document.getElementById('profileInfo').innerHTML = `
  <nav class="breadcrumb" aria-label="পথ" style="justify-content:flex-start;margin-bottom:.9rem">
    <a href="index.html">হোম</a><span class="sep" aria-hidden="true">›</span><a href="kazis.html">কাজীরা</a><span class="sep" aria-hidden="true">›</span><span aria-current="page">${escH(k.name)}</span>
  </nav>
  ${k.isChief ? '<div class="profile-chief-crown">☪ প্রধান কাজী ও প্রতিষ্ঠাতা</div>' : ''}
  <div class="profile-role-lbl">${escH(k.role)}</div>
  <h1 class="profile-name">${escH(k.name)}</h1>
  <div class="profile-sub">${escH(k.education)}${lic ? ' | লাইসেন্স: ' + escH(lic) : ''}</div>
  <div class="profile-avail"><div class="dot ${si.dot}" style="display:inline-block" aria-hidden="true"></div>${si.label}</div>
  ${
    ri.show
      ? `<div class="profile-rating-row">
    <div><div class="big-rating">${ri.avg.toFixed(1)}</div><div class="rating-cnt">${ri.count} রিভিউ</div></div>
    <div class="rating-stars-lg" aria-hidden="true">${starsStr(ri.avg)}</div></div>`
      : ''
  }
  <div style="display:flex;align-items:center;gap:.75rem;flex-wrap:wrap;margin-bottom:.85rem">
    <div class="level-badge">${k.levelBadge || '🏅'} ${escH(k.level || k.role)}</div>
  </div>
  <div class="profile-stats-row">
    <div><div class="pst-num">${k.totalNikah.toLocaleString('bn-BD')}+</div><div class="pst-lbl">সফল নিকাহ</div></div>
    <div><div class="pst-num">${k.experience.toLocaleString('bn-BD')}+</div><div class="pst-lbl">বছরের অভিজ্ঞতা</div></div>
  </div>
  <div class="achievement-list" style="margin-bottom:1rem">${(k.achievements || []).map(a => `<span class="achievement-tag" style="background:rgba(232,197,71,.12);border-color:rgba(232,197,71,.3);color:var(--gl)">✓ ${escH(a)}</span>`).join('')}</div>
  <div class="profile-actions">
    <button type="button" class="btn btn-inv btn-lg" data-book="${escH(k.id)}">📅 বুকিং করুন</button>
    <button type="button" class="btn btn-lg" style="background:rgba(255,255,255,.12);color:#fff;border:1.5px solid rgba(232,197,71,.4)" data-review="${escH(k.id)}">✍️ ফিডব্যাক দিন</button>
  </div>`;

function ratingBars() {
  const counts = [0, 0, 0, 0, 0];
  revs.forEach(r => {
    if (r.rating >= 1 && r.rating <= 5) counts[r.rating - 1]++;
  });
  const total = revs.length || 1;
  return [5, 4, 3, 2, 1]
    .map(i => {
      const pct = Math.round((counts[i - 1] / total) * 100);
      return `<div class="rbar-row"><div class="rbar-lbl">${i}★</div><div class="rbar-track"><div class="rbar-fill" style="width:${pct}%"></div></div><div class="rbar-cnt">${counts[i - 1]}</div></div>`;
    })
    .join('');
}
const infoRow = (icon, lbl, val) =>
  `<div class="info-row"><span class="info-icon" aria-hidden="true">${icon}</span><div><span class="info-lbl">${lbl}</span><span class="info-val">${val}</span></div></div>`;

document.getElementById('profileSide').innerHTML = `
  <div class="book-side">
    <h2 class="side-h">📅 এখনই বুকিং দিন</h2>
    <p>${escH(k.name)}-এর সাথে আপনার বিশেষ দিনটির অনুরোধ পাঠান।</p>
    <button type="button" class="btn btn-inv" style="width:100%;justify-content:center" data-book="${escH(k.id)}">বুকিং করুন</button>
  </div>
  <div class="side-card">
    <h2 class="side-h">📋 তথ্যাদি</h2>
    ${lic ? infoRow('🪪', 'লাইসেন্স নং', escH(lic)) : ''}
    ${infoRow('🎓', 'শিক্ষাগত যোগ্যতা', escH(k.education))}
    ${infoRow('📍', 'সেবা এলাকা', escH(k.area))}
    ${infoRow('📅', 'অভিজ্ঞতা', k.experience.toLocaleString('bn-BD') + '+ বছর')}
    ${infoRow('🕌', 'সম্পন্ন নিকাহ', k.totalNikah.toLocaleString('bn-BD') + '+')}
    ${k.phone ? infoRow('📞', 'যোগাযোগ', `<a href="tel:${escH(k.phone)}" style="color:var(--gr-text)">${escH(k.phone)}</a>`) : ''}
  </div>
  ${
    ri.show
      ? `<div class="side-card" id="ratingBarSide">
    <h2 class="side-h">⭐ রেটিং বিশ্লেষণ</h2>
    <div style="text-align:center;margin-bottom:1rem">
      <div style="font-family:'Noto Serif Bengali',serif;font-size:2.4rem;font-weight:900;color:var(--gd)">${ri.avg.toFixed(1)}</div>
      <div style="color:var(--gr-text);font-size:1.1rem;letter-spacing:2px" aria-hidden="true">${starsStr(ri.avg)}</div>
      <div style="font-size:.76rem;color:var(--ts)">${ri.count} রিভিউ</div>
    </div>${ratingBars()}</div>`
      : ''
  }
  <div class="side-card">
    <h2 class="side-h">অন্যান্য কাজীরা</h2>
    ${KAZIS.filter(x => x.id !== k.id)
      .map(
        x => `
      <a href="kazi-profile.html?id=${encodeURIComponent(x.id)}" class="other-kazi-link">
        <div class="ok-avatar" aria-hidden="true">${kaziThumb(x)}</div>
        <div><div class="ok-name">${escH(x.name)}</div><div class="ok-role">${escH(x.role)}</div></div>
      </a>`
      )
      .join('')}
  </div>`;

const reviewsBlock = revs.length
  ? `<div class="rv-list">${revs
      .slice()
      .sort((x, y) => y.id - x.id)
      .map(r => reviewCardHTML({ ...r, kaziId: k.id }))
      .join('')}</div>`
  : '<div class="no-reviews">এখনও কোনো প্রকাশিত ফিডব্যাক নেই। আপনার অভিজ্ঞতা জানাতে নিচের বোতামে ক্লিক করুন।</div>';

document.getElementById('profileMain').innerHTML = `
  <div class="psec"><h2 class="psec-title">👤 পরিচিতি ও বায়ো</h2><p class="bio-text">${escH(k.bio)}</p></div>
  <div class="psec"><h2 class="psec-title">✦ বিশেষত্ব</h2>
    <div class="spec-tags">${k.specialties.map(s => `<span class="spec-tag">${escH(s)}</span>`).join('')}</div></div>
  <div class="psec"><h2 class="psec-title">🕐 সাপ্তাহিক সময়সূচি</h2>
    <div class="avail-table">${k.availability
      .map(
        a => `
      <div class="avail-row"><span class="avail-day">${escH(a.day)}</span>
      ${a.time === 'বন্ধ' ? '<span class="avail-off">বন্ধ</span>' : `<span class="avail-time">${escH(a.time)}</span>`}</div>`
      )
      .join('')}
    </div></div>
  <div class="psec"><h2 class="psec-title">⭐ গ্রাহকদের ফিডব্যাক</h2>
    <div id="reviewsWall">${reviewsBlock}</div>
    <button type="button" class="btn btn-ghost btn-sm" style="margin-top:1rem" data-review="${escH(k.id)}">✍️ আপনার মন্তব্য দিন</button></div>`;

document.addEventListener('click', e => {
  const b = e.target.closest('[data-book]'),
    r = e.target.closest('[data-review]');
  if (b) bookKazi(k.id, k.name);
  if (r) openReviewModal(k.id);
});
