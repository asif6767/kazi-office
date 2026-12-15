'use strict';

const Uploads = (() => {
  const cfg = () => SITE_CONFIG.imageUpload || { mode: 'off', max: 3 };
  const MAX_ORIGINAL_BYTES = 10 * 1024 * 1024;
  const MAX_PIXELS = 60e6;
  const bn = n => String(n).replace(/\d/g, d => '০১২৩৪৫৬৭৮৯'[d]);

  function configured() {
    const c = cfg();
    if (c.mode === 'cloudinary')
      return !!(c.cloudinary && c.cloudinary.cloudName && c.cloudinary.uploadPreset);
    return c.mode === 'emailjs';
  }

  async function sniff(file) {
    const b = new Uint8Array(await file.slice(0, 12).arrayBuffer());
    if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return 'png';
    if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return 'jpeg';
    return '';
  }
  function decode(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file),
        img = new Image();
      img.onload = () => {
        URL.revokeObjectURL(url);
        resolve(img);
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error('decode'));
      };
      img.src = url;
    });
  }
  async function toJpeg(file, maxDim, quality) {
    const img = await decode(file);
    const s = Math.min(1, maxDim / Math.max(img.naturalWidth, img.naturalHeight));
    const w = Math.max(1, Math.round(img.naturalWidth * s)),
      h = Math.max(1, Math.round(img.naturalHeight * s));
    const canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    return new Promise((res, rej) =>
      canvas.toBlob(b => (b ? res(b) : rej(new Error('encode'))), 'image/jpeg', quality)
    );
  }
  const toDataURL = blob =>
    new Promise((res, rej) => {
      const r = new FileReader();
      r.onload = () => res(r.result);
      r.onerror = rej;
      r.readAsDataURL(blob);
    });

  async function uploadCloudinary(blob) {
    const c = cfg().cloudinary,
      fd = new FormData();
    fd.append('file', blob, 'feedback.jpg');
    fd.append('upload_preset', c.uploadPreset);
    if (c.folder) fd.append('folder', c.folder);
    const ctrl = new AbortController(),
      t = setTimeout(() => ctrl.abort(), 25000);
    try {
      const res = await fetch(
        `https://api.cloudinary.com/v1_1/${encodeURIComponent(c.cloudName)}/image/upload`,
        { method: 'POST', body: fd, signal: ctrl.signal }
      );
      if (!res.ok) throw new Error('http ' + res.status);
      const url = (await res.json()).secure_url;
      if (!/^https:\/\/res\.cloudinary\.com\/[^\s]+$/.test(url)) throw new Error('bad url');
      return url;
    } finally {
      clearTimeout(t);
    }
  }
  async function fitBudget(files, totalBytes) {
    const per = totalBytes / files.length;
    for (const dim of [1280, 1024, 800, 640, 480, 360])
      for (const q of [0.8, 0.7, 0.6, 0.5]) {
        const blobs = await Promise.all(files.map(f => toJpeg(f, dim, q)));
        if (blobs.every(b => b.size <= per)) return blobs;
      }
    return null;
  }

  async function process(files) {
    const total = files.length,
      none = reason => ({ sent: 0, total, params: {}, urls: [], reason });
    if (!total) return { sent: 0, total: 0, params: {}, urls: [] };
    if (!configured()) return none('not-configured');
    const c = cfg();
    try {
      if (c.mode === 'cloudinary') {
        const urls = (
          await Promise.all(
            files.map(async f => {
              try {
                return await uploadCloudinary(await toJpeg(f, c.maxDimension || 1600, 0.82));
              } catch (e) {
                return null;
              }
            })
          )
        ).filter(Boolean);
        return { sent: urls.length, total, params: { feedback_images: urls.join('\n') }, urls };
      }
      if (c.mode === 'emailjs') {
        const blobs = await fitBudget(files, c.emailjsBudgetBytes || 330000);
        if (!blobs) return none('too-large');
        const params = {};
        for (let i = 0; i < blobs.length; i++)
          params[(c.emailjsParamPrefix || 'feedback_image_') + (i + 1)] = await toDataURL(blobs[i]);
        return { sent: blobs.length, total, params, urls: [] };
      }
    } catch (e) {
      return none('error');
    }
    return none('off');
  }

  function mount(root, id) {
    const c = cfg(),
      max = c.max || 3,
      state = { files: [], urls: [] };
    root.innerHTML = `
      <div class="up-box">
        <span class="field-lbl">📷 ছবি যোগ করুন <small>(ঐচ্ছিক · PNG বা JPG · সর্বোচ্চ ${bn(max)}টি)</small></span>
        <div class="up-drop">
          <input class="sr-only up-input" type="file" id="${id}Input" accept="image/png,image/jpeg" multiple aria-describedby="${id}Msg">
          <label class="btn btn-outline btn-sm up-btn" for="${id}Input">＋ ছবি বেছে নিন</label>
          <span class="up-hint">অথবা ছবি এখানে টেনে এনে ছাড়ুন</span>
        </div>
        <ul class="up-list" id="${id}List"></ul>
        <p class="up-msg" id="${id}Msg" role="status" aria-live="polite"></p>
        <p class="up-warn" ${configured() ? 'hidden' : ''}>⚠ ছবি পাঠানোর সুবিধা এখনো সক্রিয় করা হয়নি — এখন শুধু আপনার মন্তব্য পাঠানো হবে।</p>
        <label class="up-consent" hidden><input type="checkbox" id="${id}Consent"> আমি এই ছবিগুলো ফিডব্যাকের সাথে প্রকাশের সম্মতি দিচ্ছি। (প্রকাশের আগে অফিস পর্যালোচনা করবে; ছবি থেকে লোকেশন/ক্যামেরার তথ্য মুছে ফেলা হয়।)</label>
      </div>`;
    const input = root.querySelector('.up-input'),
      list = root.querySelector('.up-list'),
      msg = root.querySelector('.up-msg');
    const consentBox = root.querySelector('.up-consent'),
      consent = consentBox.querySelector('input');

    function render() {
      state.urls.forEach(u => URL.revokeObjectURL(u));
      state.urls = state.files.map(f => URL.createObjectURL(f));
      list.replaceChildren(
        ...state.files.map((f, i) => {
          const li = document.createElement('li');
          li.className = 'up-item';
          const fr = document.createElement('div');
          fr.className = 'img-frame';
          fr.style.setProperty('--ratio', '1');
          const im = document.createElement('img');
          im.src = state.urls[i];
          im.alt = `নির্বাচিত ছবি ${bn(i + 1)}: ${f.name}`;
          fr.append(im);
          const nm = document.createElement('span');
          nm.className = 'up-name';
          nm.textContent = `${f.name} (${f.size < 1024 ? bn(f.size) + ' B' : bn(Math.round(f.size / 1024)) + ' KB'})`;
          const del = document.createElement('button');
          del.type = 'button';
          del.className = 'up-del';
          del.textContent = '✕';
          del.setAttribute('aria-label', `${f.name} সরান`);
          del.addEventListener('click', () => {
            state.files.splice(i, 1);
            render();
            say(`ছবিটি সরানো হয়েছে। এখন ${bn(state.files.length)}টি ছবি।`);
            input.focus();
          });
          li.append(fr, nm, del);
          return li;
        })
      );
      consentBox.hidden = state.files.length === 0;
      if (!state.files.length) consent.checked = false;
    }
    const say = t => {
      msg.textContent = t;
    };

    async function add(candidates) {
      const problems = [];
      for (const f of candidates) {
        if (state.files.length >= max) {
          problems.push(`সর্বোচ্চ ${bn(max)}টি ছবি দেওয়া যায়; বাকিগুলো নেওয়া হয়নি।`);
          break;
        }
        if (
          state.files.some(
            x => x.name === f.name && x.size === f.size && x.lastModified === f.lastModified
          )
        )
          continue;
        if (f.size > MAX_ORIGINAL_BYTES) {
          problems.push(`${f.name}: ১০ MB-এর বেশি বড়।`);
          continue;
        }
        if (!(await sniff(f))) {
          problems.push(`${f.name}: শুধু PNG বা JPG ছবি দেওয়া যাবে।`);
          continue;
        }
        try {
          const img = await decode(f);
          if (img.naturalWidth * img.naturalHeight > MAX_PIXELS) throw new Error('big');
        } catch (e) {
          problems.push(`${f.name}: ছবিটি খোলা যায়নি।`);
          continue;
        }
        state.files.push(f);
      }
      render();
      say(
        (problems.length ? '⚠ ' + problems.join(' ') + ' ' : '') +
          (state.files.length ? `${bn(state.files.length)}টি ছবি বেছে নেওয়া হয়েছে।` : '')
      );
    }
    input.addEventListener('change', async () => {
      const picked = [...input.files];
      input.value = '';
      await add(picked);
    });
    const box = root.querySelector('.up-box');
    ['dragenter', 'dragover'].forEach(ev =>
      box.addEventListener(ev, e => {
        e.preventDefault();
        box.classList.add('dragging');
      })
    );
    ['dragleave', 'drop'].forEach(ev =>
      box.addEventListener(ev, e => {
        e.preventDefault();
        box.classList.remove('dragging');
      })
    );
    box.addEventListener('drop', e => add([...(e.dataTransfer?.files || [])]));

    return {
      files: () => state.files.slice(),
      consent: () => consent.checked,
      clear() {
        state.files = [];
        render();
        say('');
      },
    };
  }

  return { mount, process, configured };
})();
