injectSharedModals();
document.getElementById('hDate').min = new Date().toISOString().split('T')[0];

KAZIS.forEach(k =>
  document.getElementById('hKazi').add(new Option(k.name + (k.isChief ? ' (প্রধান)' : ''), k.id))
);

function renderHomeRevs() {
  const all = getAllReviews(),
    picks = [];
  KAZIS.forEach(k => {
    const latest = (all[k.id] || []).slice().sort((x, y) => y.id - x.id)[0];
    if (latest && picks.length < 3) picks.push({ ...latest, kaziId: k.id, kaziName: k.name });
  });
  const section = document.getElementById('reviews');
  if (!picks.length) {
    section.hidden = true;
    return;
  }
  document.getElementById('homeRevGrid').innerHTML = picks.map(reviewCardHTML).join('');
  document.querySelectorAll('#homeRevGrid .reveal').forEach(el => _revObs.observe(el));
}
renderHomeRevs();

async function submitHomeBooking() {
  const v = id => document.getElementById(id).value.trim();
  const d = {
    groom: v('hGroom'),
    bride: v('hBride'),
    phone: v('hPhone'),
    service: v('hService'),
    date: v('hDate'),
    note: v('hNote'),
    kaziName: document.getElementById('hKazi').selectedOptions[0]?.value
      ? document.getElementById('hKazi').selectedOptions[0].text
      : 'যেকোনো কাজী',
  };
  const err = validateBooking(d);
  if (err) {
    toast(err);
    return;
  }
  const btn = document.querySelector('.bksub');
  setBusy(btn, true, '⏳ পাঠানো হচ্ছে…');
  const r = await sendBooking(d);
  setBusy(btn, false);
  goHi(r);
}
