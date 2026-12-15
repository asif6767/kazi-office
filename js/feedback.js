injectSharedModals();

KAZIS.forEach(k => {
  document.getElementById('fKazi').add(new Option(`${k.name} (${k.role})`, k.id));
  document.getElementById('kaziFilter').add(new Option(k.name, k.id));
});

const feedPicker = Uploads.mount(document.getElementById('fPhotos'), 'fp');

let _feedRating = 0;
const _stars = [...document.querySelectorAll('#starPick label')];
document.getElementById('starPick').setAttribute('role', 'radiogroup');
document.getElementById('starPick').setAttribute('aria-label', 'রেটিং');
function pickStar(n) {
  _feedRating = n;
  document.getElementById('fStarVal').value = n;
  _stars.forEach((lbl, i) => {
    lbl.style.color = i < n ? 'var(--gr-text)' : '#9c8b5a';
    lbl.setAttribute('aria-checked', String(i + 1 === n));
    lbl.tabIndex = (n ? i + 1 === n : i === 0) ? 0 : -1;
  });
}
_stars.forEach((lbl, i) => {
  lbl.setAttribute('role', 'radio');
  lbl.setAttribute('aria-label', `${i + 1} তারা`);
  lbl.addEventListener('mouseenter', () =>
    _stars.forEach((l, j) => (l.style.color = j <= i ? 'var(--gr-text)' : '#9c8b5a'))
  );
  lbl.addEventListener('mouseleave', () => pickStar(_feedRating));
  lbl.addEventListener('keydown', e => {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault();
      pickStar(i + 1);
    } else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = Math.min(5, i + 2);
      pickStar(n);
      _stars[n - 1].focus();
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
      e.preventDefault();
      const n = Math.max(1, i);
      pickStar(n);
      _stars[n - 1].focus();
    }
  });
});
pickStar(0);

async function submitFeedback() {
  const g = id => document.getElementById(id).value.trim();
  const name = g('fName'),
    loc = g('fLoc') || 'বাংলাদেশ',
    kaziId = g('fKazi'),
    text = g('fText');
  const rating = parseInt(document.getElementById('fStarVal').value, 10) || 0;
  if (!name || !kaziId || !rating || text.length < 10) {
    toast('⚠ নাম, কাজী, রেটিং ও মন্তব্য (১০+ অক্ষর) দিন।');
    return;
  }
  const kaziName = document.getElementById('fKazi').selectedOptions[0].text;
  const files = feedPicker.files();
  if (files.length && !feedPicker.consent()) {
    toast('⚠ ছবি পাঠাতে প্রকাশের সম্মতি-বাক্সে টিক দিন।');
    document.getElementById('fpConsent').focus();
    return;
  }
  const btn = document.querySelector('button[onclick*="submitFeedback"]');
  setBusy(btn, true, files.length ? '⏳ ছবিসহ পাঠানো হচ্ছে…' : '⏳ পাঠানো হচ্ছে…');
  const r = await sendFeedback({
    name,
    loc,
    kaziName,
    rating,
    text,
    files,
    consent: files.length ? feedPicker.consent() : false,
  });
  setBusy(btn, false);
  goHi(r);
}

function getAllFlat() {
  const flat = [];
  Object.entries(getAllReviews()).forEach(([kid, revs]) => {
    const k = KAZIS.find(x => x.id === kid);
    revs.forEach(r => flat.push({ ...r, kaziId: kid, kaziName: k?.name || kid }));
  });
  return flat.sort((a, b) => b.id - a.id);
}

const WALL_PAGE = 9;
let _wallShown = WALL_PAGE,
  _wallFilter = { filter: 'all', kaziId: '' };

function drawWall(focusIndex) {
  let revs = getAllFlat();
  if (_wallFilter.kaziId) revs = revs.filter(r => r.kaziId === _wallFilter.kaziId);
  if (_wallFilter.filter === '5') revs = revs.filter(r => r.rating === 5);
  if (_wallFilter.filter === 'photo') revs = revs.filter(r => reviewPhotos(r).length);
  const wall = document.getElementById('revWall');
  if (!revs.length) {
    wall.innerHTML = '<div class="no-rev">💬 এই বিভাগে এখনও কোনো প্রকাশিত ফিডব্যাক নেই।</div>';
    return;
  }
  const rest = revs.length - _wallShown;
  wall.innerHTML =
    `<p class="rv-count" role="status">মোট ${revs.length.toLocaleString('bn-BD')}টি ফিডব্যাক — যেকোনোটিতে ক্লিক করে পূর্ণ মন্তব্য ও ছবি দেখুন</p>` +
    revs.slice(0, _wallShown).map(reviewCardHTML).join('') +
    (rest > 0
      ? `<div class="rv-more-wrap"><button type="button" class="btn btn-outline" id="rvLoadMore">আরও দেখুন (${rest.toLocaleString('bn-BD')}টি বাকি)</button></div>`
      : '');
  if (focusIndex != null)
    wall.querySelectorAll('.rv-card')[focusIndex]?.querySelector('.rv-more')?.focus();
}
function renderRevWall(filter, kaziId = '') {
  _wallFilter = { filter, kaziId };
  _wallShown = WALL_PAGE;
  drawWall();
}
document.addEventListener('click', e => {
  if (e.target.id !== 'rvLoadMore') return;
  const prev = _wallShown;
  _wallShown += WALL_PAGE;
  drawWall(prev);
});
function filterRevs(filter, btn) {
  document.querySelectorAll('.rfbtn').forEach(b => {
    b.classList.remove('active');
    b.setAttribute('aria-pressed', 'false');
  });
  btn.classList.add('active');
  btn.setAttribute('aria-pressed', 'true');
  document.getElementById('kaziFilter').value = '';
  renderRevWall(filter, '');
}
function filterByKazi(kaziId) {
  document.querySelectorAll('.rfbtn').forEach(b => {
    b.classList.remove('active');
    b.setAttribute('aria-pressed', 'false');
  });
  renderRevWall('all', kaziId);
}
renderRevWall('all');
