injectSharedModals();

document.getElementById('teamMiniGrid').innerHTML = KAZIS.map(k => {
  const si = statusInfo(k.status),
    ri = ratingInfo(k);
  return `
  <article class="team-mini-card reveal" style="position:relative">
    ${k.isChief ? '<div class="chief-pill">প্রধান</div>' : ''}
    <div class="team-mini-photo" aria-hidden="true">${kaziThumb(k)}</div>
    <div class="team-mini-role">${escH(k.role)}</div>
    <h3 class="team-mini-name">${escH(k.name)}</h3>
    <div class="avail-badge" style="justify-content:center"><div class="dot ${si.dot}" aria-hidden="true"></div>${si.label}</div>
    <div class="team-mini-stat">🕌 ${k.totalNikah.toLocaleString('bn-BD')}+ নিকাহ · ${k.experience.toLocaleString('bn-BD')} বছর</div>
    ${ri.show ? `<div class="team-mini-stars"><span aria-hidden="true">${starsStr(ri.avg)}</span> ${ri.avg.toFixed(1)}</div>` : ''}
    <div style="display:flex;gap:.5rem;justify-content:center;flex-wrap:wrap">
      <a href="kazi-profile.html?id=${encodeURIComponent(k.id)}" class="btn btn-outline btn-sm">প্রোফাইল</a>
      <button type="button" class="btn btn-primary btn-sm" data-book="${escH(k.id)}">বুকিং</button>
    </div>
  </article>`;
}).join('');
document.addEventListener('click', e => {
  const b = e.target.closest('[data-book]');
  if (b) {
    const k = KAZIS.find(x => x.id === b.dataset.book);
    if (k) bookKazi(k.id, k.name);
  }
});
document
  .querySelectorAll('.reveal')
  .forEach(el => (_reduceMotion ? el.classList.add('revealed') : _revObs.observe(el)));
