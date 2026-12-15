injectSharedModals();

function ratingLine(k, big) {
  const ri = ratingInfo(k);
  if (!ri.show) return '';
  const stars = starsStr(ri.avg);
  return big
    ? `<div><div class="cst-num" style="font-size:1.55rem" aria-hidden="true">${stars}</div><div class="cst-lbl">⭐ ${ri.avg.toFixed(1)} / ৫ (${ri.count} রিভিউ)</div></div>`
    : `<div class="stars" style="margin-bottom:.55rem"><span aria-hidden="true">${stars}</span> <span class="rating-txt">${ri.avg.toFixed(1)} / ৫ (${ri.count} রিভিউ)</span></div>`;
}

const chief = KAZIS.find(k => k.isChief);
if (chief) {
  const si = statusInfo(chief.status);
  document.getElementById('chiefCard').innerHTML = `
    <div class="chief-photo-col">
      <div class="chief-crown">☪ প্রধান কাজী ও প্রতিষ্ঠাতা</div>
      <div class="chief-photo-ph">${kaziAvatar(chief, 'chief-photo')}</div>
    </div>
    <div class="chief-info">
      <div class="chief-role">${escH(chief.role)}</div>
      <h2 class="chief-name">${escH(chief.name)}</h2>
      <div class="chief-edu">${escH(chief.education)}</div>
      <div style="display:flex;align-items:center;gap:.75rem;flex-wrap:wrap;margin-bottom:.85rem">
        <div class="avail-badge"><div class="dot ${si.dot}" aria-hidden="true"></div>${si.label}</div>
        <div class="level-badge">${chief.levelBadge} ${escH(chief.level)}</div>
      </div>
      <div class="chief-stats">
        <div><div class="cst-num">${chief.totalNikah.toLocaleString('bn-BD')}+</div><div class="cst-lbl">সফল নিকাহ</div></div>
        <div><div class="cst-num">${chief.experience.toLocaleString('bn-BD')}+</div><div class="cst-lbl">বছরের অভিজ্ঞতা</div></div>
        ${ratingLine(chief, true)}
      </div>
      <p class="chief-bio">${escH(chief.bio)}</p>
      <div class="chief-tags">${chief.specialties.map(s => `<span class="ctag">${escH(s)}</span>`).join('')}</div>
      <div class="achievement-list" style="margin-bottom:1.3rem">${(chief.achievements || []).map(a => `<span class="achievement-tag">✓ ${escH(a)}</span>`).join('')}</div>
      <div class="chief-actions">
        <button type="button" class="btn btn-primary" data-book="${escH(chief.id)}">📅 বুকিং করুন</button>
        <a href="kazi-profile.html?id=${encodeURIComponent(chief.id)}" class="btn btn-outline">👤 পূর্ণ প্রোফাইল</a>
        <button type="button" class="btn btn-ghost btn-sm" data-review="${escH(chief.id)}">✍️ ফিডব্যাক</button>
      </div>
    </div>`;
}

document.getElementById('teamGrid').innerHTML = KAZIS.filter(k => !k.isChief)
  .map(k => {
    const si = statusInfo(k.status);
    return `
  <article class="kazi-card reveal">
    <div class="kc-photo-wrap"><div class="kc-photo-ph">${kaziAvatar(k, 'kc-photo')}</div></div>
    <div class="kc-body">
      <div class="kc-role">${escH(k.role)}</div>
      <h3 class="kc-name">${escH(k.name)}</h3>
      <div style="display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin-bottom:.55rem">
        <div class="avail-badge"><div class="dot ${si.dot}" aria-hidden="true"></div>${si.label}</div>
        <div class="level-badge" style="font-size:.68rem;padding:.2rem .65rem">${k.levelBadge} ${escH(k.level)}</div>
      </div>
      ${ratingLine(k, false)}
      <div class="kc-stats">
        <div class="kstat">🕌 ${k.totalNikah.toLocaleString('bn-BD')}+ নিকাহ</div>
        <div class="kstat">📅 ${k.experience.toLocaleString('bn-BD')} বছর</div>
        <div class="kstat">📍 ${escH(k.area.split(',')[0])}</div>
      </div>
      <p class="kc-bio">${escH(k.bio)}</p>
      <div class="achievement-list" style="margin-bottom:.9rem">${(k.achievements || [])
        .slice(0, 2)
        .map(a => `<span class="achievement-tag">✓ ${escH(a)}</span>`)
        .join('')}</div>
      <div class="kc-footer">
        <button type="button" class="btn btn-primary btn-sm" data-book="${escH(k.id)}">📅 বুকিং</button>
        <a href="kazi-profile.html?id=${encodeURIComponent(k.id)}" class="btn btn-outline btn-sm">👤 প্রোফাইল</a>
        <button type="button" class="btn btn-ghost btn-sm" data-review="${escH(k.id)}">✍️ ফিডব্যাক</button>
      </div>
    </div>
  </article>`;
  })
  .join('');

document.addEventListener('click', e => {
  const b = e.target.closest('[data-book]'),
    r = e.target.closest('[data-review]');
  if (b) {
    const k = KAZIS.find(x => x.id === b.dataset.book);
    if (k) bookKazi(k.id, k.name);
  }
  if (r) openReviewModal(r.dataset.review);
});
document
  .querySelectorAll('.reveal')
  .forEach(el => (_reduceMotion ? el.classList.add('revealed') : _revObs.observe(el)));
