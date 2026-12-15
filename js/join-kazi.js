injectSharedModals();

const _val = id => (document.getElementById(id)?.value || '').trim();

function _joinError(id, msg) {
  const el = document.getElementById(id);
  toast('⚠ ' + msg);
  if (el) {
    el.setAttribute('aria-invalid', 'true');
    el.focus();
    el.addEventListener('input', () => el.removeAttribute('aria-invalid'), { once: true });
  }
}

async function submitJoinForm() {
  const f = {
    name: _val('jName'),
    nameEn: _val('jNameEn'),
    phone: _val('jPhone'),
    email: _val('jEmail'),
    nid: _val('jNID'),
    dob: _val('jDOB'),
    address: _val('jAddress'),
    edu: _val('jEdu'),
    inst: _val('jInst'),
    license: _val('jLicense'),
    exp: _val('jExp'),
    area: _val('jArea'),
    bio: _val('jBio'),
    spec: _val('jSpec'),
    nikah: _val('jNikah') || '0',
  };
  const allChecked = ['chk1', 'chk2', 'chk3', 'chk4'].every(
    id => document.getElementById(id).checked
  );

  const required = [
    ['jName', f.name],
    ['jNameEn', f.nameEn],
    ['jPhone', f.phone],
    ['jEmail', f.email],
    ['jNID', f.nid],
    ['jDOB', f.dob],
    ['jAddress', f.address],
    ['jEdu', f.edu],
    ['jInst', f.inst],
    ['jLicense', f.license],
    ['jExp', f.exp],
    ['jArea', f.area],
  ];
  const missing = required.find(([, v]) => !v);
  if (missing) return _joinError(missing[0], 'সকল * চিহ্নিত ঘর পূরণ করুন।');
  if (f.bio.length < 50) return _joinError('jBio', 'বায়ো কমপক্ষে ৫০ অক্ষরের হতে হবে।');
  if (!Validate.mobileBD(f.phone))
    return _joinError('jPhone', 'সঠিক মোবাইল নম্বর দিন (যেমন: 01712345678)।');
  if (!Validate.email(f.email)) return _joinError('jEmail', 'সঠিক ইমেইল ঠিকানা দিন।');
  if (!Validate.nid(f.nid))
    return _joinError('jNID', 'জাতীয় পরিচয়পত্র নম্বর ১০, ১৩ বা ১৭ অঙ্কের হতে হবে।');
  if (!allChecked) {
    toast('⚠ সকল ঘোষণাপত্রে টিক দিন।');
    return;
  }

  const rows = [
    ['নাম (বাংলা)', f.name],
    ['Name (English)', f.nameEn],
    ['মোবাইল', f.phone],
    ['ইমেইল', f.email],
    ['NID', f.nid],
    ['জন্ম তারিখ', f.dob],
    ['ঠিকানা', f.address],
    ['শিক্ষা', f.edu],
    ['প্রতিষ্ঠান', f.inst],
    ['লাইসেন্স নং', f.license],
    ['অভিজ্ঞতা', f.exp],
    ['সম্পন্ন নিকাহ', f.nikah],
    ['সেবা এলাকা', f.area],
    ['বিশেষত্ব', f.spec],
    ['বায়ো', f.bio],
  ]
    .map(([k, v]) => `${k}: ${v || '—'}`)
    .join('\n');

  const btn = document.querySelector('.join-submit');
  setBusy(btn, true, '⏳ পাঠানো হচ্ছে…');
  const r = await Mail.send({
    applicant_name: f.name,
    applicant_name_en: f.nameEn,
    applicant_phone: f.phone,
    applicant_email: f.email,
    applicant_nid: f.nid,
    applicant_dob: f.dob,
    applicant_address: f.address,
    applicant_edu: f.edu,
    applicant_institute: f.inst,
    applicant_license: f.license,
    applicant_area: f.area,
    applicant_experience: f.exp,
    service_type: 'কাজী যোগদানের আবেদন',
    form_details: rows,
  });
  setBusy(btn, false);
  goHi(r);
}
