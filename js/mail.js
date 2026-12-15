'use strict';

const Mail = (() => {
  let inited = false;

  function available() {
    return (
      typeof window.emailjs !== 'undefined' &&
      window.emailjs &&
      typeof window.emailjs.send === 'function'
    );
  }
  function init() {
    if (inited) return true;
    if (!available()) return false;
    try {
      window.emailjs.init({ publicKey: SITE_CONFIG.emailjs.publicKey });
      inited = true;
    } catch (e) {
      return false;
    }
    return true;
  }

  async function send(params, timeoutMs = 10000) {
    if (!init()) return { ok: false, reason: 'unavailable' };
    const cfg = SITE_CONFIG.emailjs;
    const payload = Object.assign(
      {
        to_name: 'Admin',
        to_email: cfg.toEmail,
        submitted_date: new Date().toLocaleDateString('bn-BD', {
          year: 'numeric',
          month: 'long',
          day: 'numeric',
        }),
      },
      params
    );
    let timer;
    try {
      const timeout = new Promise((_, rej) => {
        timer = setTimeout(() => rej(new Error('timeout')), timeoutMs);
      });
      await Promise.race([window.emailjs.send(cfg.serviceId, cfg.templateId, payload), timeout]);
      return { ok: true };
    } catch (e) {
      return { ok: false, reason: e && e.message === 'timeout' ? 'timeout' : 'error' };
    } finally {
      clearTimeout(timer);
    }
  }

  return { send, available };
})();
