'use strict';

const _reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

(function navScroll() {
  const nav = document.querySelector('.navbar');
  let lastY = 0;
  window.addEventListener(
    'scroll',
    () => {
      const y = window.scrollY;
      nav?.classList.toggle('scrolled', y > 40);
      document.getElementById('backTop')?.classList.toggle('show', y > 400);
      if (nav && !_reduceMotion) {
        const keepOpen =
          nav.contains(document.activeElement) ||
          document.getElementById('mobileNav')?.classList.contains('open');
        nav.style.transform =
          y > lastY && y > 120 && !keepOpen ? 'translateY(-100%)' : 'translateY(0)';
      }
      lastY = y;
    },
    { passive: true }
  );
  nav?.addEventListener('focusin', () => {
    nav.style.transform = 'translateY(0)';
  });
})();

function _setMobileNav(open) {
  const ham = document.getElementById('hamburger'),
    mob = document.getElementById('mobileNav');
  if (!ham || !mob) return;
  ham.classList.toggle('open', open);
  mob.classList.toggle('open', open);
  ham.setAttribute('aria-expanded', String(open));
  ham.setAttribute('aria-label', open ? 'মেনু বন্ধ করুন' : 'মেনু খুলুন');
}
document
  .getElementById('hamburger')
  ?.addEventListener('click', () =>
    _setMobileNav(!document.getElementById('mobileNav').classList.contains('open'))
  );
function closeMobileNav() {
  _setMobileNav(false);
}

(function activeNav() {
  const sections = document.querySelectorAll('section[id]');
  const anchors = document.querySelectorAll('.nav-links a[href^="#"]');
  if (!anchors.length) return;
  window.addEventListener(
    'scroll',
    () => {
      let cur = '';
      sections.forEach(s => {
        if (window.scrollY >= s.offsetTop - 130) cur = s.id;
      });
      anchors.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + cur));
    },
    { passive: true }
  );
})();

const _revObs = new IntersectionObserver(
  entries => {
    entries.forEach((e, i) => {
      if (e.isIntersecting) {
        setTimeout(() => e.target.classList.add('revealed'), _reduceMotion ? 0 : i * 75);
        _revObs.unobserve(e.target);
      }
    });
  },
  { threshold: 0.08 }
);
document
  .querySelectorAll('.reveal')
  .forEach(el => (_reduceMotion ? el.classList.add('revealed') : _revObs.observe(el)));

function _animCount(el) {
  const end = parseInt(el.dataset.count, 10),
    suf = el.dataset.suffix || '';
  if (_reduceMotion) {
    el.textContent = end.toLocaleString('bn-BD') + suf;
    return;
  }
  let cur = 0;
  const step = end / 65;
  const t = setInterval(() => {
    cur = Math.min(cur + step, end);
    el.textContent = Math.floor(cur).toLocaleString('bn-BD') + suf;
    if (cur >= end) clearInterval(t);
  }, 22);
}
(function stats() {
  const el = document.querySelector('.stats-ribbon');
  if (!el) return;
  let done = false;
  new IntersectionObserver(
    ([e]) => {
      if (e.isIntersecting && !done) {
        done = true;
        document.querySelectorAll('[data-count]').forEach(_animCount);
      }
    },
    { threshold: 0.3 }
  ).observe(el);
})();

function toggleFaq(btn) {
  const item = btn.closest('.faq-item'),
    was = item.classList.contains('open');
  document.querySelectorAll('.faq-item.open').forEach(i => {
    i.classList.remove('open');
    i.querySelector('.faq-q')?.setAttribute('aria-expanded', 'false');
  });
  if (!was) {
    item.classList.add('open');
    btn.setAttribute('aria-expanded', 'true');
  }
}
document.querySelectorAll('.faq-q').forEach(b => b.setAttribute('aria-expanded', 'false'));

const _modalOpener = new Map();
const _FOCUSABLE =
  'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

function _prepareDialog(ov) {
  const modal = ov.querySelector('.modal') || ov;
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-modal', 'true');
  modal.setAttribute('tabindex', '-1');
  if (!modal.getAttribute('aria-labelledby')) {
    const h = modal.querySelector('h1,h2,h3,.sd-title,.ac-title');
    if (h) {
      h.id = h.id || ov.id + '_title';
      modal.setAttribute('aria-labelledby', h.id);
    } else modal.setAttribute('aria-label', ov.dataset.label || 'ডায়ালগ');
  }
  return modal;
}
function openModal(id) {
  const ov = document.getElementById(id);
  if (!ov) return;
  const modal = _prepareDialog(ov);
  _modalOpener.set(id, document.activeElement);
  ov.classList.add('open');
  document.body.classList.add('modal-open');
  const f = [...modal.querySelectorAll(_FOCUSABLE)].filter(el => !/close/.test(el.className));
  (f[0] || modal.querySelector(_FOCUSABLE) || modal).focus({ preventScroll: true });
}
function closeModal(id) {
  const ov = document.getElementById(id);
  if (!ov || !ov.classList.contains('open')) return;
  ov.classList.remove('open');
  if (!document.querySelector('.overlay.open')) document.body.classList.remove('modal-open');
  const opener = _modalOpener.get(id);
  _modalOpener.delete(id);
  if (opener && document.contains(opener) && typeof opener.focus === 'function')
    opener.focus({ preventScroll: true });
}
document.addEventListener('click', e => {
  if (e.target.classList && e.target.classList.contains('overlay')) closeModal(e.target.id);
});
document.addEventListener('keydown', e => {
  const open = [...document.querySelectorAll('.overlay.open')].pop();
  if (!open) {
    if (e.key === 'Escape') closeMobileNav();
    return;
  }
  if (e.key === 'Escape') {
    e.preventDefault();
    closeModal(open.id);
    return;
  }
  if (e.key === 'Tab') {
    const f = [...open.querySelectorAll(_FOCUSABLE)].filter(el => el.offsetParent !== null);
    if (!f.length) return;
    const first = f[0],
      last = f[f.length - 1];
    if (!open.contains(document.activeElement)) {
      e.preventDefault();
      first.focus();
    } else if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }
});

function toast(msg, dur = 4200) {
  let el = document.getElementById('_toast');
  if (!el) {
    el = document.createElement('div');
    el.id = '_toast';
    el.className = 'toast';
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
    document.body.append(el);
  }
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('show'), dur);
}

const _BN_DIGITS = '০১২৩৪৫৬৭৮৯';
const normDigits = s => String(s ?? '').replace(/[০-৯]/g, d => _BN_DIGITS.indexOf(d));
const Validate = {
  mobileBD: s => /^(?:\+?88)?01[3-9]\d{8}$/.test(normDigits(s).replace(/[\s-]/g, '')),
  email: s => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(s).trim()),
  nid: s => /^(\d{10}|\d{13}|\d{17})$/.test(normDigits(s).replace(/\s/g, '')),
  dateNotPast: d => {
    if (!d) return false;
    const t = new Date();
    t.setHours(0, 0, 0, 0);
    const x = new Date(d + 'T00:00:00');
    return !isNaN(x) && x >= t;
  },
};

const HI_PAGE = 'hi.html';
function goHi(result) {
  window.location.assign(
    HI_PAGE +
      '?status=' +
      (result && result.ok ? 'sent' : 'failed') +
      (result && result.images ? '&images=' + result.images : '')
  );
}

function setBusy(btn, busy, label) {
  if (!btn) return;
  if (busy) {
    btn.dataset.label = btn.textContent;
    btn.textContent = label;
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
  } else {
    if (btn.dataset.label) btn.textContent = btn.dataset.label;
    btn.disabled = false;
    btn.removeAttribute('aria-busy');
  }
}
function validateBooking(d) {
  if (!d.groom || !d.bride || !d.phone || !d.service || !d.date)
    return '⚠ সকল * চিহ্নিত তথ্য পূরণ করুন।';
  if (d.requireTime && !d.time) return '⚠ পছন্দের সময় বেছে নিন।';
  if (!Validate.mobileBD(d.phone)) return '⚠ সঠিক মোবাইল নম্বর দিন (যেমন: 01712345678)।';
  if (d.email && !Validate.email(d.email)) return '⚠ সঠিক ইমেইল ঠিকানা দিন।';
  if (!Validate.dateNotPast(d.date)) return '⚠ অতীতের তারিখ বেছে নেওয়া যাবে না।';
  return '';
}
function sendBooking(d) {
  const rows = [
    ['বরের নাম', d.groom],
    ['কনের নাম', d.bride],
    ['মোবাইল', d.phone],
    ['ইমেইল', d.email],
    ['সেবা', d.service],
    ['পছন্দের কাজী', d.kaziName],
    ['তারিখ', d.date],
    ['সময়', d.time],
    ['স্থান', d.venue],
    ['বার্তা', d.note],
  ]
    .map(([k, v]) => `${k}: ${v || '—'}`)
    .join('\n');
  return Mail.send({
    applicant_name: `${d.groom} ও ${d.bride}`,
    applicant_phone: d.phone,
    applicant_email: d.email || '—',
    service_type: 'অনলাইন বুকিং — ' + d.service,
    form_details: rows,
  });
}
async function sendFeedback(f) {
  const stars = '★'.repeat(f.rating) + '☆'.repeat(5 - f.rating);
  const files = f.files || [];
  const up = await Uploads.process(files);
  const rows = `নাম: ${f.name}\nএলাকা: ${f.loc}\nকাজী: ${f.kaziName}\nরেটিং: ${stars} (${f.rating}/5)\nমন্তব্য: ${f.text}`;
  const pic = !files.length
    ? ''
    : `\nছবি: ${up.sent}/${up.total}টি পাঠানো গেছে · প্রকাশে সম্মতি: ${f.consent ? 'হ্যাঁ' : 'না'}` +
      (up.urls.length ? '\n' + up.urls.map((u, i) => `  ছবি ${i + 1}: ${u}`).join('\n') : '') +
      (up.reason ? `\n  (কারণ: ${up.reason})` : '');
  const base = {
    feedback_name: f.name,
    feedback_location: f.loc,
    feedback_kazi: f.kaziName,
    feedback_rating: stars + ' (' + f.rating + '/5)',
    feedback_text: f.text,
    feedback_date: new Date().toLocaleDateString('bn-BD'),
    applicant_name: f.name,
    applicant_phone: '—',
    applicant_email: '—',
    service_type: 'ফিডব্যাক (প্রকাশের আগে পর্যালোচনা প্রয়োজন)',
  };
  let r = await Mail.send({ ...base, ...up.params, form_details: rows + pic });
  let delivered = up.sent;
  const attached = Object.keys(up.params).some(k => /^feedback_image_\d+$/.test(k));
  if (!r.ok && attached) {
    r = await Mail.send({
      ...base,
      form_details: rows + `\nছবি: ${files.length}টি বাছাই করা হয়েছিল, কিন্তু সংযুক্ত করা যায়নি`,
    });
    delivered = 0;
  }
  r.images = !files.length
    ? undefined
    : delivered === 0
      ? 'none'
      : delivered < files.length
        ? 'partial'
        : 'sent';
  return r;
}

function bookKazi(id, name) {
  const ni = document.getElementById('_bKaziName'),
    hi = document.getElementById('_bKaziId');
  if (ni) ni.textContent = name;
  if (hi) hi.value = id;
  openModal('_bookingModal');
}
async function _submitBooking() {
  const v = id => (document.getElementById(id)?.value || '').trim();
  const d = {
    groom: v('_bGroom'),
    bride: v('_bBride'),
    phone: v('_bPhone'),
    email: v('_bEmail'),
    service: v('_bService'),
    time: v('_bTime'),
    date: v('_bDate'),
    venue: v('_bVenue'),
    note: v('_bNote'),
    kaziName: document.getElementById('_bKaziName')?.textContent || '',
    requireTime: true,
  };
  const err = validateBooking(d);
  if (err) {
    toast(err);
    return;
  }
  const btn = document.getElementById('_bSubmit');
  setBusy(btn, true, '⏳ পাঠানো হচ্ছে…');
  const r = await sendBooking(d);
  setBusy(btn, false);
  goHi(r);
}

let _activeReviewKaziId = null;
function openReviewModal(kaziId) {
  _activeReviewKaziId = kaziId;
  const k = KAZIS.find(x => x.id === kaziId);
  const nm = document.getElementById('_revKaziName');
  if (nm) nm.textContent = k?.name || kaziId;
  document.querySelectorAll('#_reviewModal input[name="_rStar"]').forEach(r => (r.checked = false));
  ['_revText', '_revName', '_revLoc'].forEach(i => {
    const el = document.getElementById(i);
    if (el) el.value = '';
  });
  window._reviewPicker?.clear();
  openModal('_reviewModal');
}
async function _submitReview() {
  if (!_activeReviewKaziId) {
    toast('⚠ কাজী নির্বাচন করুন।');
    return;
  }
  const name = document.getElementById('_revName')?.value.trim();
  const loc = document.getElementById('_revLoc')?.value.trim() || 'বাংলাদেশ';
  const text = document.getElementById('_revText')?.value.trim();
  const ratingEl = document.querySelector('#_reviewModal input[name="_rStar"]:checked');
  if (!name || !text || text.length < 10) {
    toast('⚠ নাম ও কমপক্ষে ১০ অক্ষরের মন্তব্য লিখুন।');
    return;
  }
  if (!ratingEl) {
    toast('⚠ রেটিং দিন (তারা নির্বাচন করুন)।');
    return;
  }
  const k = KAZIS.find(x => x.id === _activeReviewKaziId);
  const files = window._reviewPicker ? window._reviewPicker.files() : [];
  if (files.length && !window._reviewPicker.consent()) {
    toast('⚠ ছবি পাঠাতে প্রকাশের সম্মতি-বাক্সে টিক দিন।');
    return;
  }
  const btn = document.getElementById('_revSubmit');
  setBusy(btn, true, files.length ? '⏳ ছবিসহ পাঠানো হচ্ছে…' : '⏳ পাঠানো হচ্ছে…');
  const r = await sendFeedback({
    name,
    loc,
    kaziName: k?.name || _activeReviewKaziId,
    rating: parseInt(ratingEl.value, 10),
    text,
    files,
    consent: files.length ? window._reviewPicker.consent() : false,
  });
  setBusy(btn, false);
  goHi(r);
}

const reviewPhotos = r => (Array.isArray(r.photos) ? r.photos : []).filter(Boolean).slice(0, 2);
function _starsHTML(n) {
  n = Math.max(0, Math.min(5, Number(n) || 0));
  return `<div class="stars" role="img" aria-label="${n} তারা"><span aria-hidden="true">${'★'.repeat(n)}${'☆'.repeat(5 - n)}</span></div>`;
}
function reviewCardHTML(r) {
  const ph = reviewPhotos(r);
  return `
  <article class="review-card rv-card" data-kazi="${escH(r.kaziId)}" data-rid="${Number(r.id)}">
    <div class="review-quote" aria-hidden="true">"</div>
    ${r.kaziName ? `<a href="kazi-profile.html?id=${encodeURIComponent(r.kaziId)}" class="rev-card-kazi-tag">👤 ${escH(r.kaziName)}</a>` : ''}
    ${_starsHTML(r.rating)}
    <p class="review-text rv-clamp">${escH(r.text)}</p>
    ${ph.length ? `<div class="rv-thumbs rv-thumbs-${ph.length}">${ph.map(src => `<div class="img-frame"><img src="${escH(src)}" alt="" loading="lazy" decoding="async"></div>`).join('')}</div>` : ''}
    <div class="review-author"><div class="review-avatar" aria-hidden="true">👤</div>
      <div><div class="review-name">${escH(r.name)}</div><div class="review-date">${escH(r.location)} · ${escH(r.date || '')}</div></div></div>
    <button type="button" class="rv-more">${ph.length ? 'পূর্ণ মন্তব্য ও ছবি দেখুন' : 'পূর্ণ মন্তব্য দেখুন'} →<span class="sr-only"> — ${escH(r.name)}</span></button>
  </article>`;
}
function openReviewDetail(kaziId, id) {
  const r = (getAllReviews()[kaziId] || []).find(x => x.id === id);
  const body = document.getElementById('_rvDetailBody');
  if (!r || !body) return;
  const k = KAZIS.find(x => x.id === kaziId),
    ph = reviewPhotos(r);
  body.innerHTML = `
    <h2 class="modal-title" id="_rvDetailTitle">${escH(r.name)}</h2>
    <div class="rv-d-meta">${escH(r.location)} · ${escH(r.date || '')}</div>
    <div class="rv-d-stars">${_starsHTML(r.rating)}</div>
    <p class="rv-d-text">${escH(r.text)}</p>
    ${
      ph.length
        ? `<h3 class="rv-d-sub">প্রকাশিত ছবি</h3>
      <div class="rv-photos rv-photos-${ph.length}">${ph.map((src, i) => `<div class="img-frame" style="--ratio:4/3"><img src="${escH(src)}" alt="${escH(r.name)}-এর ফিডব্যাকের ছবি ${i + 1}" decoding="async"></div>`).join('')}</div>`
        : ''
    }
    ${k ? `<a class="rv-d-kazi" href="kazi-profile.html?id=${encodeURIComponent(k.id)}">👤 ${escH(k.name)}-এর প্রোফাইল দেখুন →</a>` : ''}`;
  openModal('_reviewDetailModal');
}
document.addEventListener('click', e => {
  const card = e.target.closest('.rv-card');
  if (!card || e.target.closest('a')) return;
  openReviewDetail(card.dataset.kazi, Number(card.dataset.rid));
});

function injectSharedModals() {
  if (document.getElementById('_bookingModal')) return;
  const stars = [5, 4, 3, 2, 1]
    .map(
      n =>
        `<input type="radio" name="_rStar" id="_rs${n}" value="${n}"><label for="_rs${n}">★<span class="sr-only"> ${n} তারা</span></label>`
    )
    .join('');
  const html = `
  <div class="overlay" id="_bookingModal">
    <div class="modal" style="max-width:540px">
      <button type="button" class="modal-close" aria-label="বন্ধ করুন" onclick="closeModal('_bookingModal')">✕</button>
      <h2 class="modal-title">📅 বুকিংয়ের অনুরোধ</h2>
      <p class="modal-sub">কাজী: <strong id="_bKaziName"></strong></p>
      <input type="hidden" id="_bKaziId">
      <div class="fgrid" style="gap:.9rem">
        <div class="form-field"><label for="_bGroom">বরের নাম <span class="req" aria-hidden="true">*</span></label><input id="_bGroom" type="text" autocomplete="off" required placeholder="বরের পূর্ণ নাম"></div>
        <div class="form-field"><label for="_bBride">কনের নাম <span class="req" aria-hidden="true">*</span></label><input id="_bBride" type="text" autocomplete="off" required placeholder="কনের পূর্ণ নাম"></div>
        <div class="form-field"><label for="_bPhone">মোবাইল <span class="req" aria-hidden="true">*</span></label><input id="_bPhone" type="tel" inputmode="tel" autocomplete="tel" required placeholder="01XXXXXXXXX"></div>
        <div class="form-field"><label for="_bEmail">ইমেইল</label><input id="_bEmail" type="email" autocomplete="email" placeholder="yourname@email.com"></div>
        <div class="form-field"><label for="_bService">সেবার ধরন <span class="req" aria-hidden="true">*</span></label>
          <select id="_bService" required><option value="">— সেবা বেছে নিন —</option>
            <option>নিকাহ রেজিস্ট্রেশন</option><option>তালাক সেবা</option>
            <option>কাবিননামা</option><option>বিবাহ সনদ</option><option>পরামর্শ সেবা</option></select></div>
        <div class="form-field"><label for="_bTime">পছন্দের সময় <span class="req" aria-hidden="true">*</span></label>
          <select id="_bTime" required><option value="">— সময় —</option>
            <option>সকাল ৯টা</option><option>সকাল ১০টা</option><option>দুপুর ১২টা</option>
            <option>বিকাল ৩টা</option><option>বিকাল ৫টা</option></select></div>
        <div class="form-field"><label for="_bDate">তারিখ <span class="req" aria-hidden="true">*</span></label><input id="_bDate" type="date" required></div>
        <div class="form-field"><label for="_bVenue">স্থান</label><input id="_bVenue" type="text" placeholder="নিকাহের স্থান"></div>
        <div class="form-field full"><label for="_bNote">বিশেষ বার্তা</label><textarea id="_bNote" rows="2" placeholder="অতিরিক্ত কোনো তথ্য..."></textarea></div>
      </div>
      <button type="button" id="_bSubmit" class="modal-submit" onclick="_submitBooking()">✔ অনুরোধ পাঠান</button>
    </div>
  </div>

  <div class="overlay" id="_reviewModal">
    <div class="modal" style="max-width:480px">
      <button type="button" class="modal-close" aria-label="বন্ধ করুন" onclick="closeModal('_reviewModal')">✕</button>
      <h2 class="modal-title">✍️ ফিডব্যাক দিন</h2>
      <p class="modal-sub">কাজী: <strong id="_revKaziName"></strong></p>
      <div class="fgrid" style="gap:.85rem">
        <div class="form-field"><label for="_revName">আপনার নাম <span class="req" aria-hidden="true">*</span></label><input id="_revName" type="text" autocomplete="name" placeholder="আপনার নাম"></div>
        <div class="form-field"><label for="_revLoc">এলাকা</label><input id="_revLoc" type="text" placeholder="ঢাকা, মিরপুর"></div>
        <div class="form-field full">
          <span class="field-lbl" id="_rsLbl">রেটিং <span class="req" aria-hidden="true">*</span></span>
          <div class="modal-star-pick" id="_mStarPick" role="radiogroup" aria-labelledby="_rsLbl">${stars}</div>
        </div>
        <div class="form-field full"><label for="_revText">আপনার মন্তব্য <span class="req" aria-hidden="true">*</span></label><textarea id="_revText" rows="4" placeholder="আপনার অভিজ্ঞতা লিখুন (কমপক্ষে ১০ অক্ষর)..."></textarea></div>
        <div class="form-field full" id="_revPhotos"></div>
      </div>
      <p class="modal-note">ফিডব্যাক আমাদের কাছে পাঠানো হয় এবং পর্যালোচনার পর প্রকাশিত হতে পারে।</p>
      <button type="button" id="_revSubmit" class="modal-submit" onclick="_submitReview()">📤 ফিডব্যাক জমা দিন</button>
    </div>
  </div>

  <div class="overlay" id="_reviewDetailModal">
    <div class="modal rv-detail">
      <button type="button" class="modal-close" aria-label="বন্ধ করুন" onclick="closeModal('_reviewDetailModal')">✕</button>
      <div id="_rvDetailBody"></div>
    </div>
  </div>

  <a href="https://wa.me/" class="whatsapp-float" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp-এ মেসেজ করুন">
    <span class="wa-tip" aria-hidden="true">WhatsApp মেসেজ</span>
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z"/></svg>
  </a>
  <button type="button" class="back-top" id="backTop" aria-label="উপরে যান">↑</button>`;
  document.body.insertAdjacentHTML('beforeend', html);
  if (typeof Uploads !== 'undefined')
    window._reviewPicker = Uploads.mount(document.getElementById('_revPhotos'), '_rv');
  const bd = document.getElementById('_bDate');
  if (bd) bd.min = new Date().toISOString().split('T')[0];
  document
    .getElementById('backTop')
    .addEventListener('click', () =>
      window.scrollTo({ top: 0, behavior: _reduceMotion ? 'auto' : 'smooth' })
    );
}
