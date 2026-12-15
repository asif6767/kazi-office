'use strict';

const Contact = (() => {
  const c = SITE_CONFIG;
  const BN = '০১২৩৪৫৬৭৮৯';
  const toBn = s => String(s).replace(/\d/g, d => BN[d]);
  const waDigits = String(c.whatsapp || '').replace(/\D/g, '');

  function fallbackText() {
    const parts = [];
    if (c.phone) parts.push('📞 ' + toBn(c.phone));
    if (waDigits) parts.push('WhatsApp');
    if (c.email) parts.push('✉ ' + c.email);
    return parts.length ? 'অনুগ্রহ করে সরাসরি যোগাযোগ করুন: ' + parts.join(' · ') : '';
  }

  const hideTarget = a => a.closest('.qc, .concard, li, .whatsapp-float') || a;
  function hide(el) {
    if (el.matches && el.matches('a')) el.removeAttribute('href');
    el.querySelectorAll && el.querySelectorAll('a[href]').forEach(a => a.removeAttribute('href'));
    el.hidden = true;
    el.setAttribute('aria-hidden', 'true');
    el.style.display = 'none';
  }

  function apply() {
    document.querySelectorAll('a[href^="tel:"]').forEach(a => {
      if (c.phone) {
        a.href = 'tel:' + c.phone.replace(/[^\d+]/g, '');
        if (/X{3,}/.test(a.textContent)) a.textContent = toBn(c.phone);
      } else hide(hideTarget(a));
    });
    document.querySelectorAll('a[href*="wa.me/"]').forEach(a => {
      if (waDigits) {
        a.href = 'https://wa.me/' + waDigits;
        a.rel = 'noopener noreferrer';
        a.target = '_blank';
      } else hide(hideTarget(a));
    });
    document.querySelectorAll('a[href^="mailto:"]').forEach(a => {
      if (c.email) {
        a.href = 'mailto:' + c.email;
        if (a.textContent.includes('@')) a.textContent = c.email;
      } else hide(hideTarget(a));
    });
    document.querySelectorAll('[data-social]').forEach(a => {
      const url = c.social && c.social[a.dataset.social];
      const href =
        url || (a.dataset.social === 'whatsapp' && waDigits ? 'https://wa.me/' + waDigits : '');
      if (href) {
        a.href = href;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.hidden = false;
        a.style.display = '';
        a.removeAttribute('aria-hidden');
      } else hide(a);
    });
    document.querySelectorAll('[data-contact="address"]').forEach(el => {
      if (c.address) el.textContent = c.address;
      else hide(el.closest('.concard') || el);
    });
    document.querySelectorAll('[data-contact="map"]').forEach(box => {
      const frame = box.querySelector('iframe');
      if (c.mapEmbedUrl && frame) {
        frame.src = c.mapEmbedUrl;
      } else hide(box);
    });
    document.querySelectorAll('[data-year]').forEach(el => {
      el.textContent = toBn(new Date().getFullYear());
    });
    document.querySelectorAll('[data-requires="credentials"]').forEach(el => {
      if (!c.credentialsVerified) hide(el);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', apply);
  else apply();
  return { fallbackText, apply, toBn };
})();
