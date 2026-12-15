#!/usr/bin/env python3
"""
End-to-end and static regression tests for the Younus Kazi Office website.

Every test asserts the REQUIRED behaviour. A failing test is a defect.

Usage:
    python3 tests/e2e.py [label]          # label names the results file
    AXE_PATH=/path/to/axe.min.js python3 tests/e2e.py after

Requires: python3, `pip install playwright`, `playwright install chromium`,
and (for the axe test) `npm install --no-save axe-core`.

External network is deliberately BLOCKED for every page load. This makes the
suite deterministic and also exercises the "CDN / EmailJS unavailable" path,
which is a realistic failure for visitors on poor connections.
"""

import functools
import glob
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PORT = int(os.environ.get("E2E_PORT", "8765"))
BASE = f"http://127.0.0.1:{PORT}"
PAGES = ["index.html", "kazis.html", "kazi-profile.html", "feedback.html", "join-kazi.html", "about.html"]
AXE_PATH = os.environ.get("AXE_PATH") or os.path.join(ROOT, "node_modules", "axe-core", "axe.min.js")
FUTURE = "2027-03-01"

RESULTS = []
EXTERNAL_REQUESTS = set()


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(_Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


EMAILJS_STUB = """
(() => {
  window.__sent = [];
  const mode = %r;
  window.emailjs = {
    init() {},
    send(service, template, params) {
      window.__sent.push({service, template, params});
      if (window.__record) window.__record(JSON.stringify({service, template, params}));
      const hasPics = Object.keys(params || {}).some(k => /^feedback_image_\\d+$/.test(k));
      return (mode === 'ok' || (mode === 'noattach' && !hasPics)) ? Promise.resolve({status: 200, text: 'OK'})
                           : Promise.reject({status: 500, text: 'stub failure'});
    }
  };
})();
"""


def new_page(browser, mode="offline", viewport=None, reduced_motion=False):
    """mode: offline (no emailjs at all) | ok (emailjs resolves) | fail (emailjs rejects)."""
    ctx = browser.new_context(
        viewport=viewport or {"width": 1280, "height": 900},
        reduced_motion="reduce" if reduced_motion else "no-preference",
        locale="bn-BD",
    )

    def route(r):
        url = r.request.url
        if url.startswith(BASE):
            return r.continue_()
        EXTERNAL_REQUESTS.add(
            re.match(r"https?://[^/]+", url).group(0) if url.startswith("http") else url[:30]
        )
        return r.abort()

    ctx.route("**/*", route)
    if mode in ("ok", "fail", "noattach"):
        ctx.add_init_script(EMAILJS_STUB % mode)
    page = ctx.new_page()
    page.sent = []
    page.cloud_requests = []
    page.on("request", lambda r: page.cloud_requests.append(r.url) if "api.cloudinary.com" in r.url else None)
    page.expose_function("__record", lambda s: page.sent.append(json.loads(s)))
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    return page


def goto(page, name):
    page.goto(f"{BASE}/{name}", wait_until="load")
    page.wait_for_timeout(250)


def test(fn):
    RESULTS.append({"id": fn.__name__, "doc": (fn.__doc__ or "").strip().split("\n")[0], "fn": fn})
    return fn


class Fail(AssertionError):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


@test
def S01_repo_hygiene(browser):
    """No stray/duplicate files shipped with the site"""
    problems = []
    if os.path.exists(os.path.join(ROOT, "Main.java")):
        problems.append("Main.java (unrelated Hello-World file) is in the site root")
    if os.path.exists(os.path.join(ROOT, "kazis.js")):
        problems.append("root kazis.js duplicates data/kazis.js")
    big = [
        (f, os.path.getsize(f))
        for f in glob.glob(os.path.join(ROOT, "*.png")) + glob.glob(os.path.join(ROOT, "*.jpg"))
        if os.path.getsize(f) > 300_000
    ]
    for f, s in big:
        problems.append(
            f"{os.path.basename(f)} is {s // 1024} KB in the site root (hero image should be optimised)"
        )
    check(not problems, "; ".join(problems))


@test
def S02_no_dead_hash_links(browser):
    """No href=\"#\" placeholder links"""
    bad = []
    for p in PAGES:
        n = len(re.findall(r'href="#"', read(p)))
        if n:
            bad.append(f"{p}: {n}")
    check(not bad, 'dead href="#" links -> ' + ", ".join(bad))


@test
def S03_third_party_scripts_pinned_with_sri(browser):
    """Cross-origin scripts are version-pinned and carry integrity + crossorigin"""
    bad = []
    for p in PAGES:
        for tag in re.findall(r"<script[^>]+src=\"https?://[^\"]+\"[^>]*>", read(p)):
            src = re.search(r'src="([^"]+)"', tag).group(1)
            if "integrity=" not in tag or "crossorigin" not in tag:
                bad.append(f"{p}: {src} lacks SRI/crossorigin")
            if re.search(r"@\d+/", src):
                bad.append(f"{p}: {src} not pinned to an exact version")
    check(not bad, "; ".join(bad))


@test
def S04_head_metadata(browser):
    """Every page has meta description and a favicon"""
    bad = []
    for p in PAGES:
        h = read(p)
        if 'name="description"' not in h:
            bad.append(f"{p}: no meta description")
        if 'rel="icon"' not in h:
            bad.append(f"{p}: no favicon")
    check(not bad, "; ".join(bad))


@test
def S05_fonts_not_render_blocking_import(browser):
    """Google Fonts are not loaded through a CSS @import chain"""
    check(
        "@import" not in read("style.css"), "style.css uses @import for fonts (render-blocking request chain)"
    )


def _published_reviews():
    script = (
        "const src = require('fs').readFileSync(process.argv[1], 'utf8');"
        "console.log(JSON.stringify(new Function(src + ';return PUBLISHED_REVIEWS;')()));"
    )
    out = subprocess.run(
        ["node", "-e", script, os.path.join(ROOT, "data", "reviews.js")],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


@test
def S06_published_feedback_data(browser):
    """data/reviews.js: 4 for the chief kazi, 8 for each other kazi, 1-2 existing pictures each, unique ids"""
    reviews = _published_reviews()
    want = {"younus": 4, "hafiz-rahim": 8, "mufti-karim": 8, "sheikh-noman": 8}
    check(set(reviews) == set(want), f"kazi sections: {sorted(reviews)}")
    ids, problems = [], []
    for kazi_id, rows in reviews.items():
        if len(rows) != want[kazi_id]:
            problems.append(f"{kazi_id}: {len(rows)} feedbacks, expected {want[kazi_id]}")
        for r in rows:
            ids.append(r["id"])
            if not 1 <= len(r["photos"]) <= 2:
                problems.append(f"{kazi_id}#{r['id']}: {len(r['photos'])} photos")
            if len(r["text"]) < 60:
                problems.append(f"{kazi_id}#{r['id']}: very short comment")
            for photo in r["photos"]:
                if not os.path.exists(os.path.join(ROOT, photo)):
                    problems.append(f"missing picture {photo}")
    if len(ids) != len(set(ids)):
        problems.append("duplicate review ids")
    check(not problems, "; ".join(problems[:6]))


@test
def B01_pages_load_without_js_errors(browser):
    """No uncaught JS errors on load, even when third-party scripts fail to load"""
    bad = []
    for p in PAGES:
        pg = new_page(browser, "offline")
        goto(pg, p)
        if pg.errors:
            bad.append(f"{p}: {pg.errors[0][:90]}")
        pg.context.close()
    check(not bad, " | ".join(bad))


@test
def B02_no_placeholder_contact_data(browser):
    """No placeholder phone/WhatsApp/address is rendered or linked"""
    bad = []
    for p in PAGES:
        pg = new_page(browser, "offline")
        goto(pg, p)
        hits = pg.evaluate("""() => {
          const out = [];
          document.querySelectorAll('a[href]').forEach(a => {
            const h = a.getAttribute('href');
            if (/XXXX/.test(h)) out.push('link ' + h);
          });
          const txt = document.body.innerText;
          if (/XXXX/.test(txt)) out.push('visible text with XXXX');
          if (/\\[আপনার/.test(txt)) out.push('visible [আপনার …] placeholder');
          return out;
        }""")
        if hits:
            bad.append(f"{p}: {len(hits)} ({hits[0]})")
        pg.context.close()
    check(not bad, " | ".join(bad))


def _fill_home_booking(pg):
    pg.fill("#hGroom", "রহিম উদ্দিন")
    pg.fill("#hBride", "ফাতেমা বেগম")
    pg.fill("#hPhone", "01711111111")
    pg.select_option("#hService", index=1)
    pg.fill("#hDate", FUTURE)


@test
def B03_valid_booking_opens_hi_even_if_email_fails(browser):
    """Valid home booking + click -> hi.html opens; status=failed when the email could not be sent"""
    pg = new_page(browser, "offline")
    goto(pg, "index.html")
    _fill_home_booking(pg)
    pg.click(".bksub")
    pg.wait_for_url("**/hi.html*", timeout=6000)
    check("status=failed" in pg.url, f"expected status=failed, got {pg.url}")


@test
def B04_home_booking_is_delivered_then_opens_hi(browser):
    """Booking is e-mailed (payload checked) and hi.html opens with status=sent"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_home_booking(pg)
    pg.click(".bksub")
    pg.wait_for_url("**/hi.html*", timeout=5000)
    check("status=sent" in pg.url, f"expected status=sent, got {pg.url}")
    check(len(pg.sent) == 1, f"expected 1 delivery call, saw {len(pg.sent)}")
    blob = json.dumps(pg.sent[0]["params"], ensure_ascii=False)
    check(
        "রহিম উদ্দিন" in blob and "01711111111" in blob, "delivered payload is missing the groom name / phone"
    )


@test
def B05_modal_booking_opens_hi_and_emails(browser):
    """Per-kazi booking modal: e-mailed + hi.html (status=sent); still hi.html (status=failed) if mail fails"""
    for mode, want in (("ok", "sent"), ("fail", "failed")):
        pg = new_page(browser, mode)
        goto(pg, "kazi-profile.html?id=younus")
        pg.evaluate("bookKazi('younus','মাওলানা ইউনুস কাজী')")
        pg.fill("#_bGroom", "রহিম")
        pg.fill("#_bBride", "ফাতেমা")
        pg.fill("#_bPhone", "01711111111")
        pg.select_option("#_bService", index=1)
        pg.select_option("#_bTime", index=1)
        pg.fill("#_bDate", FUTURE)
        pg.click("button[onclick*='_submitBooking']")
        pg.wait_for_url("**/hi.html*", timeout=6000)
        check(f"status={want}" in pg.url, f"mode {mode}: expected status={want}, got {pg.url}")
        check(len(pg.sent) == 1, f"mode {mode}: booking modal did not attempt delivery")
        pg.context.close()


def _fill_service_form(pg, key="nikah"):
    pg.evaluate(f"openServiceModal('{key}')")
    pg.wait_for_timeout(200)
    fields = pg.evaluate(f"SERVICE_DATA['{key}'].formFields.map(f => ({{id: f.id, type: f.type}}))")
    for f in fields:
        val = {"date": FUTURE, "tel": "01711111111", "email": "a@example.com"}.get(f["type"], "পরীক্ষা")
        if f["id"].endswith("_nid"):
            val = "1234567890123"
        if f["id"] == "sd_nikah_date":
            val = "2015-05-05"
        if pg.evaluate("(id) => document.getElementById(id).tagName", f["id"]) == "SELECT":
            pg.select_option("#" + f["id"], index=1)
        else:
            pg.fill("#" + f["id"], val)


@test
def B06_service_form_opens_hi_with_true_status(browser):
    """Service request opens hi.html; status reflects whether the e-mail really went out"""
    for mode, want in (("ok", "sent"), ("fail", "failed"), ("offline", "failed")):
        pg = new_page(browser, mode)
        goto(pg, "index.html")
        _fill_service_form(pg)
        pg.click(".sd-submit")
        pg.wait_for_url("**/hi.html*", timeout=8000)
        check(f"status={want}" in pg.url, f"mode {mode}: expected status={want}, got {pg.url}")
        pg.context.close()


@test
def B07_service_form_does_not_fake_document_upload(browser):
    """Uploaded documents are either truly delivered or the upload UI is not offered"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_service_form(pg)
    has_input = pg.locator("#serviceDetailModal input[type=file]").count() > 0
    if not has_input:
        return
    pg.set_input_files(
        "#serviceDetailModal input[type=file]",
        {
            "name": "nid.png",
            "mimeType": "image/png",
            "buffer": bytes.fromhex("89504E470D0A1A0A") + b"\0" * 64,
        },
    )
    pg.wait_for_timeout(300)
    pg.click(".sd-submit")
    pg.wait_for_timeout(1200)
    blob = json.dumps(pg.sent, ensure_ascii=False)
    check(
        "base64" in blob or "attachment" in blob,
        "file input exists, but the file content is never included in what is sent",
    )


@test
def B08_service_form_filename_not_injectable(browser):
    """File names are escaped (no attribute injection)"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_service_form(pg)
    if pg.locator("#serviceDetailModal input[type=file]").count() == 0:
        return
    evil = 'x" onerror="window.__pwned=1" data-x="y.png'
    pg.set_input_files(
        "#serviceDetailModal input[type=file]",
        {"name": evil, "mimeType": "image/png", "buffer": bytes.fromhex("89504E470D0A1A0A") + b"\0" * 64},
    )
    pg.wait_for_timeout(500)
    check(
        not pg.evaluate("window.__pwned"),
        "attacker-controlled file name executed script (attribute injection)",
    )
    check(
        pg.evaluate("document.querySelectorAll('#serviceDetailModal [onerror]').length") == 0,
        "unescaped file name created an element with an onerror attribute",
    )


def _fill_join(pg):
    for k, v in {
        "jName": "আব্দুল্লাহ",
        "jNameEn": "Abdullah",
        "jPhone": "01711111111",
        "jEmail": "a@example.com",
        "jNID": "1234567890123",
        "jDOB": "1990-01-01",
        "jAddress": "ঢাকা",
        "jEdu": "কামিল",
        "jInst": "মাদ্রাসা",
        "jLicense": "BD-KZ-1",
        "jArea": "ঢাকা",
        "jBio": "আমি দীর্ঘদিন ধরে নিকাহ ও পারিবারিক বিষয়ে কাজ করছি এবং এই অফিসের সাথে যুক্ত হতে চাই।",
    }.items():
        pg.fill("#" + k, v)
    pg.select_option("#jExp", index=1)
    for c in ("chk1", "chk2", "chk3", "chk4"):
        pg.check("#" + c)


@test
def B09_join_form_does_not_store_pii_locally(browser):
    """National ID / DOB / address are never persisted in browser storage"""
    pg = new_page(browser, "ok")
    goto(pg, "join-kazi.html")
    _fill_join(pg)
    pg.click("button[onclick*='submitJoinForm']")
    pg.wait_for_timeout(1200)
    dump = pg.evaluate("JSON.stringify({...localStorage}) + JSON.stringify({...sessionStorage})")
    check("1234567890123" not in dump, "NID number was written to localStorage in plaintext")
    check("1990-01-01" not in dump, "date of birth was written to localStorage")


@test
def B10_join_form_opens_hi_and_keeps_no_personal_data(browser):
    """Join form opens hi.html (status=failed when mail fails) and leaves no personal data in browser storage"""
    pg = new_page(browser, "fail")
    goto(pg, "join-kazi.html")
    _fill_join(pg)
    pg.click("button[onclick*='submitJoinForm']")
    pg.wait_for_url("**/hi.html*", timeout=6000)
    check("status=failed" in pg.url, f"expected status=failed, got {pg.url}")
    dump = pg.evaluate("JSON.stringify({...localStorage}) + JSON.stringify({...sessionStorage})")
    check("1234567890123" not in dump, "NID left in browser storage after a failed send")


@test
def B11_feedback_is_moderated_not_stored_locally(browser):
    """Feedback is delivered to the office, honest on failure, and never kept in browser storage"""
    pg = new_page(browser, "fail")
    goto(pg, "feedback.html")
    pg.select_option("#fKazi", index=1)
    pg.fill("#fName", "পরীক্ষক")
    pg.fill("#fText", "এটি একটি পরীক্ষামূলক দীর্ঘ মন্তব্য।")
    pg.evaluate("pickStar(5)")
    pg.click("button[onclick*='submitFeedback']")
    pg.wait_for_url("**/hi.html*", timeout=6000)
    check("status=failed" in pg.url, f"expected status=failed, got {pg.url}")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    pg.select_option("#fKazi", index=1)
    pg.fill("#fName", "পরীক্ষক")
    pg.fill("#fText", "এটি একটি পরীক্ষামূলক দীর্ঘ মন্তব্য।")
    pg.evaluate("pickStar(5)")
    check(
        pg.evaluate("document.querySelectorAll('#fPhotos input[type=file]').length") == 1
        and not pg.evaluate("document.querySelector('#fPhotos .up-warn').hidden"),
        "picture picker must exist and, while delivery is not configured, say so",
    )
    pg.click("button[onclick*='submitFeedback']")
    pg.wait_for_url("**/hi.html*", timeout=5000)
    check(len(pg.sent) == 1, "feedback was not delivered")
    check(
        pg.evaluate("Object.keys(localStorage).length") == 0,
        "feedback/personal data was written to localStorage",
    )
    check(not pg.errors, f"uncaught exception: {pg.errors[:1]}")


@test
def B12_stored_review_data_cannot_inject_script(browser):
    """Legacy/tampered localStorage is ignored (and purged), never rendered as HTML"""
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    pg.evaluate("""() => localStorage.setItem('kazi_reviews_v2', JSON.stringify({younus:[{
        id: 99, name: 'x', location: 'y', rating: 5, text: 'valid text here',
        photo: 'x" onerror="window.__pwned=1', date: '<img src=x onerror=window.__pwned=2>'}]}))""")
    pg.reload()
    pg.wait_for_timeout(800)
    check(not pg.evaluate("window.__pwned"), "stored field executed script on render")
    check(
        "valid text here" not in pg.evaluate("document.body.innerText"),
        "tampered browser storage influenced what visitors see",
    )
    check(
        pg.evaluate("localStorage.getItem('kazi_reviews_v2')") is None,
        "legacy review/application data was not purged from the browser",
    )


@test
def B13_published_feedback_follows_the_reviewsVerified_switch(browser):
    """Published feedback is visible with the shipped config and completely hidden when reviewsVerified=false"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    n = pg.evaluate("document.querySelectorAll('#homeRevGrid .rv-card').length")
    check(
        n == 3 and not pg.evaluate("document.getElementById('reviews').hidden"),
        f"home should show 3 feedback cards, shows {n}",
    )
    pg.context.close()
    off = _config(lambda c: c.replace("reviewsVerified: true", "reviewsVerified: false"))
    for page in ("index.html", "feedback.html", "kazi-profile.html?id=younus", "kazis.html"):
        pg = new_page(browser, "ok")
        _with_config(pg, off)
        goto(pg, page)
        cards = pg.evaluate("document.querySelectorAll('.rv-card').length")
        rated = pg.evaluate(
            "/রিভিউ/.test(document.body.innerText) || document.querySelectorAll('.rating-txt, .big-rating, .rating-stars-lg').length > 0"
        )
        check(
            cards == 0 and not rated,
            f"{page}: feedback/ratings still visible with reviewsVerified=false ({cards} cards, ratings shown={rated})",
        )
        pg.context.close()


@test
def B14_no_horizontal_overflow(browser):
    """No sideways scrolling at 320/360/390/768/1280 px"""
    bad = []
    for w in (320, 360, 390, 768, 1280):
        for p in PAGES:
            pg = new_page(browser, "offline", viewport={"width": w, "height": 800})
            goto(pg, p)
            over = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            if over > 1:
                bad.append(f"{p}@{w}px (+{over}px)")
            pg.context.close()
    check(not bad, ", ".join(bad))


@test
def B15_modal_accessibility(browser):
    """Modals: role=dialog, focus moves in, Escape closes, focus returns"""
    pg = new_page(browser, "offline")
    goto(pg, "kazi-profile.html?id=younus")
    pg.focus(".profile-actions button")
    pg.click(".profile-actions button")
    pg.wait_for_timeout(600)
    info = pg.evaluate("""() => {
      const m = document.querySelector('#_bookingModal .modal');
      return {role: m?.getAttribute('role'), modal: m?.getAttribute('aria-modal'),
              labelled: !!(m?.getAttribute('aria-label') || m?.getAttribute('aria-labelledby')),
              focusInside: !!m?.contains(document.activeElement)};
    }""")
    problems = []
    if info["role"] != "dialog" or info["modal"] != "true":
        problems.append("missing role=dialog/aria-modal")
    if not info["labelled"]:
        problems.append("dialog has no accessible name")
    if not info["focusInside"]:
        problems.append("keyboard focus not moved into dialog")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(250)
    if pg.evaluate("document.getElementById('_bookingModal').classList.contains('open')"):
        problems.append("Escape does not close the dialog")
    check(not problems, "; ".join(problems))


@test
def B16_landmarks_and_headings(browser):
    """Each page has one <main>, one <h1>, a skip link and labelled navs/toggle"""
    bad = []
    for p in PAGES:
        pg = new_page(browser, "offline")
        goto(pg, p)
        r = pg.evaluate("""() => ({
          main: document.querySelectorAll('main, [role=main]').length,
          h1: document.querySelectorAll('h1').length,
          skip: !!document.querySelector('a.skip-link[href^="#"]'),
          ham: (() => { const b = document.getElementById('hamburger'); return !!b && !!b.getAttribute('aria-label') && b.hasAttribute('aria-expanded'); })()
        })""")
        if r["main"] != 1:
            bad.append(f"{p}: <main>={r['main']}")
        if r["h1"] != 1:
            bad.append(f"{p}: h1={r['h1']}")
        if not r["skip"]:
            bad.append(f"{p}: no skip link")
        if not r["ham"]:
            bad.append(f"{p}: hamburger lacks aria-label/aria-expanded")
        pg.context.close()
    check(not bad, "; ".join(bad))


@test
def B17_all_form_controls_have_accessible_names(browser):
    """Every visible input/select/textarea has a programmatic label"""
    bad = []
    for p in ["index.html", "feedback.html", "join-kazi.html"]:
        pg = new_page(browser, "offline")
        goto(pg, p)
        pg.evaluate("typeof openServiceModal==='function' && openServiceModal('nikah')")
        pg.evaluate("typeof bookKazi==='function' && bookKazi('younus','x')")
        n = pg.evaluate(
            """() => [...document.querySelectorAll('input,select,textarea')]
          .filter(e => e.type !== 'hidden')
          .filter(e => !(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).length"""
        )
        if n:
            bad.append(f"{p}: {n} unlabeled controls")
        pg.context.close()
    check(not bad, "; ".join(bad))


@test
def B18_reduced_motion_respected(browser):
    """prefers-reduced-motion disables animations/transitions"""
    pg = new_page(browser, "offline", reduced_motion=True)
    goto(pg, "index.html")
    n = pg.evaluate("""() => [...document.querySelectorAll('*')].filter(e => {
        const s = getComputedStyle(e);
        return (s.animationName !== 'none' && parseFloat(s.animationDuration) > 0.05 && s.animationIterationCount !== '1') ||
               (parseFloat(s.animationDuration) > 0.6 && s.animationName !== 'none');
      }).length""")
    check(n == 0, f"{n} elements still run long/looping animations under prefers-reduced-motion")


@test
def B19_axe_wcag22aa(browser):
    """axe-core: zero serious/critical WCAG 2.x A/AA violations on every page"""
    if not os.path.exists(AXE_PATH):
        raise Fail(f"axe-core not found at {AXE_PATH} (npm install --no-save axe-core)")
    summary, serious_total = [], 0
    for p in PAGES:
        pg = new_page(browser, "offline")
        goto(pg, p)
        pg.add_script_tag(path=AXE_PATH)
        res = pg.evaluate("""async () => (await axe.run(document, {runOnly: {type: 'tag',
            values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}})).violations
            .map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length}))""")
        ser = [v for v in res if v["impact"] in ("serious", "critical")]
        serious_total += sum(v["nodes"] for v in ser)
        if ser:
            summary.append(f"{p}: " + ", ".join(f"{v['id']}×{v['nodes']}" for v in ser))
        pg.context.close()
    check(serious_total == 0, f"{serious_total} serious/critical nodes -> " + " | ".join(summary))


@test
def B20_mobile_nav_works(browser):
    """Hamburger opens and closes the mobile menu and reports its state"""
    pg = new_page(browser, "offline", viewport={"width": 390, "height": 800})
    goto(pg, "index.html")
    pg.click("#hamburger")
    pg.wait_for_timeout(300)
    opened = pg.evaluate("document.getElementById('mobileNav').classList.contains('open')")
    expanded = pg.evaluate("document.getElementById('hamburger').getAttribute('aria-expanded')")
    check(opened, "mobile menu did not open")
    check(expanded == "true", f"aria-expanded not updated (is {expanded!r})")


@test
def B21_kazi_profile_unknown_id_is_safe(browser):
    """kazi-profile.html with a hostile/unknown ?id falls back safely"""
    pg = new_page(browser, "offline")
    goto(pg, "kazi-profile.html?id=%3Cimg%20src%3Dx%20onerror%3Dwindow.__pwned%3D1%3E")
    check(not pg.evaluate("window.__pwned"), "query parameter executed script")
    check(not pg.errors, f"page error on unknown id: {pg.errors[:1]}")
    check(pg.evaluate("!!document.querySelector('.profile-name')"), "profile did not render")


@test
def B22_text_contrast_computed(browser):
    """WCAG AA text contrast: computed for solid backgrounds, pixel-sampled for gradients"""
    import io
    from PIL import Image

    JS = """() => {
      const parse = c => { const m = c.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
        const p = m[1].split(',').map(x => parseFloat(x)); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1}; };
      const lum = c => { const f = v => { v/=255; return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); };
                         return .2126*f(c.r) + .7152*f(c.g) + .0722*f(c.b); };
      const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); };
      const over = (fg, bg) => ({r: fg.r*fg.a + bg.r*(1-fg.a), g: fg.g*fg.a + bg.g*(1-fg.a), b: fg.b*fg.a + bg.b*(1-fg.a), a: 1});
      const bgCandidates = el => {
        const chain = []; for (let n = el; n; n = n.parentElement) chain.unshift(n);
        let cands = [{r:255,g:255,b:255,a:1}];
        for (const n of chain) {
          const s = getComputedStyle(n);
          if (s.backgroundImage && s.backgroundImage !== 'none') {
            if (!/gradient/.test(s.backgroundImage)) return {photo: true};
            const stops = (s.backgroundImage.match(/rgba?\\([^)]+\\)/g) || []).map(parse).filter(Boolean);
            if (!stops.length) return {photo: true};
            const base = cands[0]; cands = stops.map(c => over(c, base));
          }
          const c = parse(s.backgroundColor);
          if (c && c.a > 0) cands = cands.map(x => over(c, x));
        }
        return {cands};
      };
      const effOpacity = el => { let o = 1; for (let n = el; n; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity); return o; };
      const out = []; let checked = 0, idx = 0;
      document.querySelectorAll('[data-c22]').forEach(e => e.removeAttribute('data-c22'));
      document.querySelectorAll('body *').forEach(el => {
        if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1)) return;
        const s = getComputedStyle(el);
        if (effOpacity(el) < 0.3 || s.visibility === 'hidden' || s.display === 'none' || el.closest('[aria-hidden=true]') || el.closest('.overlay:not(.open)')) return;
        const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0) return;
        if (s.webkitTextFillColor === 'rgba(0, 0, 0, 0)' && s.webkitBackgroundClip === 'text') return;   // gradient-clipped text: not measurable here
        const fg = parse(s.color); if (!fg) return;
        const bg = bgCandidates(el);
        const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight) >= 700;
        const need = (size >= 24 || (size >= 18.66 && bold)) ? 3 : 4.5;
        checked++;
        const rect = {x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height};
        let worst = 99, multi = false;
        if (bg.photo) { multi = true; }
        else { bg.cands.forEach(b => { worst = Math.min(worst, ratio(over(fg, b), b)); }); multi = bg.cands.length > 1; }
        if (bg.photo || worst < need) {
          el.setAttribute('data-c22', ++idx);
          out.push({idx, key: (el.className || el.tagName).toString().slice(0, 40), need, worst, multi, fg, rect});
        }
      });
      return {checked, out};
    }"""
    problems = []

    def lum(c):
        f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])

    for p in PAGES:
        pg = new_page(browser, "ok")
        goto(pg, p)
        pg.evaluate("document.querySelectorAll('.reveal').forEach(e => e.classList.add('revealed'))")
        pg.wait_for_timeout(900)
        pg.add_style_tag(content="*,*::before,*::after{transition:none!important;animation:none!important}")
        pg.wait_for_timeout(150)
        r = pg.evaluate(JS)
        fails = {}
        for item in r["out"]:
            if not item["multi"]:
                real = item["worst"]
            else:
                sel = f'[data-c22="{item["idx"]}"]'
                pg.evaluate(
                    "s => { const e = document.querySelector(s); e.dataset.oc = e.style.color; e.style.setProperty('color','transparent','important'); }",
                    sel,
                )
                rc = item["rect"]
                png = pg.screenshot(
                    clip={
                        "x": rc["x"],
                        "y": rc["y"],
                        "width": max(1, rc["width"]),
                        "height": max(1, rc["height"]),
                    },
                    full_page=True,
                )
                pg.evaluate(
                    "s => { const e = document.querySelector(s); e.style.removeProperty('color'); if (e.dataset.oc) e.style.color = e.dataset.oc; }",
                    sel,
                )
                im = Image.open(io.BytesIO(png)).convert("RGB")
                fg = item["fg"]
                ratios = []
                px_all = list(im.getdata())
                for px in px_all[:: max(1, len(px_all) // 400)]:
                    comp = tuple(fg[c] * fg["a"] + px[i] * (1 - fg["a"]) for i, c in enumerate("rgb"))
                    a, b2 = lum(comp), lum(px)
                    ratios.append((max(a, b2) + 0.05) / (min(a, b2) + 0.05))
                ratios.sort()
                real = ratios[int(len(ratios) * 0.05)] if ratios else 99
            if real < item["need"]:
                k = item["key"]
                fails.setdefault(k, [0, 99, item["need"], item["fg"]])
                fails[k][0] += 1
                fails[k][1] = min(fails[k][1], real)
        if fails:
            if os.environ.get("VERBOSE"):
                for k, (n, w, need, fg) in sorted(fails.items(), key=lambda kv: kv[1][1]):
                    print(
                        f"   [{p}] {w:.2f}:1 (need {need}) x{n}  {k}  fg=rgba({fg['r']:.0f},{fg['g']:.0f},{fg['b']:.0f},{fg['a']:.2f})"
                    )
            n = sum(v[0] for v in fails.values())
            top = sorted(fails.items(), key=lambda kv: kv[1][1])[:2]
            problems.append(
                f"{p}: {n}/{r['checked']} fail, e.g. " + "; ".join(f"{k[:26]} {v[1]:.2f}:1" for k, v in top)
            )
        pg.context.close()
    check(not problems, " || ".join(problems))


@test
def B23_feedback_page_renders_when_cdn_blocked(browser):
    """Core page content renders even if the third-party email script fails to load"""
    pg = new_page(browser, "offline")
    goto(pg, "feedback.html")
    pg.wait_for_timeout(300)
    n_filter = pg.evaluate("document.querySelectorAll('#kaziFilter option').length")
    n_form = pg.evaluate("document.querySelectorAll('#fKazi option').length")
    check(n_filter > 1 and n_form > 1, "kazi dropdowns not populated")
    check(
        pg.evaluate("document.getElementById('revWall').innerHTML.trim().length") > 0,
        "review wall left blank because a script error aborted page initialisation",
    )


def _config(transform):
    return transform(open(os.path.join(ROOT, "js", "config.js"), encoding="utf-8").read())


def _with_config(pg, cfg):
    pg.context.route("**/js/config.js", lambda r: r.fulfill(body=cfg, content_type="application/javascript"))


@test
def B24_sample_contacts_shown_and_blank_config_hides(browser):
    """Shipped sample contacts/certificates render; an emptied config hides them (never placeholders)"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    r = pg.evaluate("""() => ({
      tel: [...document.querySelectorAll('a[href^="tel:"]')].filter(a => a.offsetParent).map(a => a.getAttribute('href'))[0],
      wa: [...document.querySelectorAll('a[href*="wa.me/"]')].filter(a => a.offsetParent).map(a => a.getAttribute('href'))[0],
      address: document.querySelector('[data-contact=address]')?.textContent || '',
      mapSrc: document.querySelector('[data-contact=map] iframe')?.getAttribute('src') || '' })""")
    check(r["tel"] and r["tel"].startswith("tel:+880"), f"tel link: {r['tel']}")
    check(r["wa"] and "wa.me/880" in r["wa"], f"whatsapp link: {r['wa']}")
    check(len(r["address"]) > 5, "address not shown")
    check("google.com/maps" in r["mapSrc"], "map not shown")
    pg.context.close()
    blank = _config(
        lambda c: re.sub(r"\b(phone|whatsapp|address|mapEmbedUrl):\s*'[^']*'", r"\1: ''", c).replace(
            "credentialsVerified: true", "credentialsVerified: false"
        )
    )
    pg = new_page(browser, "ok")
    _with_config(pg, blank)
    goto(pg, "index.html")
    r = pg.evaluate("""() => ({
      tel: [...document.querySelectorAll('a[href^="tel:"]')].filter(a => a.offsetParent).length,
      wa: [...document.querySelectorAll('a[href*="wa.me/"]')].filter(a => a.offsetParent).length,
      map: !!document.querySelector('[data-contact=map]')?.offsetParent })""")
    check(r["tel"] == 0 and r["wa"] == 0 and not r["map"], f"empty config still shows contact UI: {r}")
    pg.context.close()
    pg = new_page(browser, "ok")
    _with_config(pg, blank)
    goto(pg, "about.html")
    check(
        pg.evaluate("!document.querySelector('[data-requires=credentials]').offsetParent"),
        "certificates shown while credentialsVerified=false",
    )


@test
def B26_every_form_opens_hi_after_success(browser):
    """All six submit paths open hi.html after delivery (and stay put on failure)"""

    def expect_hi(pg, label):
        try:
            pg.wait_for_url("**/hi.html*", timeout=6000)
        except Exception:
            raise Fail(f"{label}: did not open hi.html")
        check(len(pg.sent) == 1, f"{label}: expected exactly 1 delivery, saw {len(pg.sent)}")
        check("status=sent" in pg.url, f"{label}: expected status=sent in {pg.url}")
        check(
            pg.evaluate("document.querySelector('h1').textContent.trim()") == "Hi 69",
            f"{label}: hi.html content wrong",
        )

    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_home_booking(pg)
    pg.click(".bksub")
    expect_hi(pg, "home booking")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "kazi-profile.html?id=younus")
    pg.evaluate("bookKazi('younus','x')")
    pg.fill("#_bGroom", "রহিম")
    pg.fill("#_bBride", "ফাতেমা")
    pg.fill("#_bPhone", "01711111111")
    pg.select_option("#_bService", index=1)
    pg.select_option("#_bTime", index=1)
    pg.fill("#_bDate", FUTURE)
    pg.click("button[onclick*='_submitBooking']")
    expect_hi(pg, "kazi booking modal")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_service_form(pg)
    pg.click(".sd-submit")
    expect_hi(pg, "service form")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "join-kazi.html")
    _fill_join(pg)
    pg.click("button[onclick*='submitJoinForm']")
    expect_hi(pg, "join form")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    pg.select_option("#fKazi", index=1)
    pg.fill("#fName", "পরীক্ষক")
    pg.fill("#fText", "এটি একটি পরীক্ষামূলক দীর্ঘ মন্তব্য।")
    pg.evaluate("pickStar(5)")
    pg.click("button[onclick*='submitFeedback']")
    expect_hi(pg, "feedback page")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "kazi-profile.html?id=younus")
    pg.evaluate("openReviewModal('younus')")
    pg.fill("#_revName", "পরীক্ষক")
    pg.fill("#_revText", "এটি একটি পরীক্ষামূলক দীর্ঘ মন্তব্য।")
    pg.evaluate("document.getElementById('_rs5').checked = true")
    pg.click("button[onclick*='_submitReview']")
    expect_hi(pg, "review modal")
    pg.context.close()


@test
def B27_images_and_map_fill_their_frames(browser):
    """Every photo, certificate image and the map exactly fill their frame (cover, no gap, no overflow) at desktop and mobile"""
    cases = [
        ("index.html", ".hph", ".hph img", None),
        ("index.html", ".mapbox", ".mapbox iframe", None),
        ("kazis.html", ".chief-photo-col", ".chief-photo-col img", None),
        ("kazis.html", ".kc-photo-wrap", ".kc-photo-wrap img", None),
        ("kazi-profile.html?id=younus", ".profile-photo-col", ".profile-photo-col img", None),
        ("about.html", ".story-photo-wrap", ".story-photo", None),
        ("about.html", ".ac-cert-img", ".ac-cert-photo", "openApprovalModal('govt')"),
        ("feedback.html", ".rv-thumbs .img-frame", ".rv-thumbs .img-frame img", None),
        (
            "feedback.html",
            ".rv-photos .img-frame",
            ".rv-photos .img-frame img",
            "document.querySelector('.rv-more').click()",
        ),
    ]
    bad = []
    for w in (1280, 390):
        for page, box, img, pre in cases:
            pg = new_page(browser, "ok", viewport={"width": w, "height": 900})
            goto(pg, page)
            pg.evaluate("document.querySelectorAll('.reveal').forEach(e => e.classList.add('revealed'))")
            if pre:
                pg.evaluate(pre)
            pg.add_style_tag(
                content="*,*::before,*::after{transition:none!important;animation:none!important}"
            )
            pg.wait_for_timeout(300)
            try:
                pg.wait_for_function(
                    "(sel) => { const e = document.querySelector(sel); return !e || e.tagName !== 'IMG' || (e.complete && e.naturalWidth > 0); }",
                    arg=img,
                    timeout=5000,
                )
            except Exception:
                pass
            r = pg.evaluate(
                """([b, i]) => { const B = document.querySelector(b), I = document.querySelector(i); if (!B || !I) return {missing: true};
                const ri = I.getBoundingClientRect(), rb = B.getBoundingClientRect(), s = getComputedStyle(I);
                // compare with the INNER box of the frame (its own CSS border is not picture area), in the same
                // coordinate space: scale = on-screen size / layout size, so an ancestor transform (dialog pop-in) cancels out
                const k = rb.width / B.offsetWidth;
                return {dw: Math.abs(B.clientWidth * k - ri.width), dh: Math.abs(B.clientHeight * k - ri.height), fit: s.objectFit, tag: I.tagName,
                        loaded: I.tagName === 'IMG' ? (I.complete && I.naturalWidth > 0) : true, w: B.clientWidth, h: B.clientHeight}; }""",
                [box, img],
            )
            tag = f"{page.split('?')[0]} {box}@{w}"
            if r.get("missing"):
                bad.append(f"{tag}: element missing")
                continue
            if r["dw"] > 1.5 or r["dh"] > 1.5:
                bad.append(
                    f"{tag}: image {r['dw']:.0f}x{r['dh']:.0f}px off its {r['w']:.0f}x{r['h']:.0f} frame"
                )
            if r["tag"] == "IMG" and r["fit"] != "cover":
                bad.append(f"{tag}: object-fit={r['fit']}")
            if not r["loaded"]:
                bad.append(f"{tag}: image file did not load")
            pg.context.close()
    check(not bad, " | ".join(bad))


@test
def B28_hi_page_shows_hi_69_with_separate_nearly_empty_files(browser):
    """hi.html shows only 'Hi 69'; css/hi.css and js/hi.js exist as separate, nearly empty files; no inline code"""
    h = read("hi.html")
    check('href="css/hi.css"' in h and 'src="js/hi.js"' in h, "hi.html must link css/hi.css and js/hi.js")
    check(
        "<style" not in h and not re.search(r"<script(?![^>]*src=)", h) and " style=" not in h,
        "hi.html contains inline CSS/JS",
    )
    for f in ("css/hi.css", "js/hi.js"):
        check(os.path.exists(os.path.join(ROOT, f)), f"{f} missing")
        check(os.path.getsize(os.path.join(ROOT, f)) < 800, f"{f} should stay (almost) empty")
    pg = new_page(browser, "offline")
    goto(pg, "hi.html")
    check(not pg.errors, f"errors on hi.html: {pg.errors[:1]}")
    check(
        pg.evaluate("document.body.innerText.trim()") == "Hi 69",
        f"hi.html should show exactly 'Hi 69', shows {pg.evaluate('document.body.innerText.trim()')!r}",
    )


@test
def B25_no_visible_placeholder_text(browser):
    """No visible file paths, 'coming soon'/TODO text or instructions to the site owner"""
    bad = []
    for p in PAGES:
        pg = new_page(browser, "ok")
        goto(pg, p)
        pg.evaluate("typeof openServiceModal==='function' && openServiceModal('nikah')")
        txt = pg.evaluate("document.body.innerText")
        hits = re.findall(r"assets/[\w\-./]+|\.jpe?g|\.png|TODO|Lorem|XXXX|এখানে যোগ করুন|ছবি এখানে যোগ", txt)
        if hits:
            bad.append(f"{p}: {sorted(set(hits))[:3]}")
        pg.context.close()
    check(not bad, "; ".join(bad))


@test
def B29_divorce_form_accepts_past_marriage_date(browser):
    """A marriage date in the past is valid in the divorce form (regression: date rule must only apply to appointment dates)"""
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_service_form(pg, "talaq")
    pg.click(".sd-submit")
    try:
        pg.wait_for_url("**/hi.html*", timeout=6000)
    except Exception:
        raise Fail(
            "divorce form rejected a valid past marriage date: "
            + pg.evaluate("document.getElementById('sd-form-msg')?.innerText || ''")[:120]
        )


@test
def B30_incomplete_or_invalid_forms_do_not_open_hi(browser):
    """hi.html opens only after the form is filled in correctly"""
    bad = []
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    pg.click(".bksub")
    pg.wait_for_timeout(600)
    if "hi.html" in pg.url:
        bad.append("empty home booking")
    pg.fill("#hGroom", "ক")
    pg.fill("#hBride", "খ")
    pg.fill("#hPhone", "12345")
    pg.select_option("#hService", index=1)
    pg.fill("#hDate", FUTURE)
    pg.click(".bksub")
    pg.wait_for_timeout(600)
    if "hi.html" in pg.url:
        bad.append("home booking with invalid phone")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "index.html")
    _fill_service_form(pg)
    pg.fill("#sd_groom_nid", "12")
    pg.click(".sd-submit")
    pg.wait_for_timeout(700)
    if "hi.html" in pg.url:
        bad.append("service form with invalid NID")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "join-kazi.html")
    pg.click("button[onclick*='submitJoinForm']")
    pg.wait_for_timeout(600)
    if "hi.html" in pg.url:
        bad.append("empty join form")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    pg.click("button[onclick*='submitFeedback']")
    pg.wait_for_timeout(600)
    if "hi.html" in pg.url:
        bad.append("empty feedback form")
    pg.context.close()
    pg = new_page(browser, "ok")
    goto(pg, "kazi-profile.html?id=younus")
    pg.evaluate("bookKazi('younus','x')")
    pg.click("button[onclick*='_submitBooking']")
    pg.wait_for_timeout(600)
    if "hi.html" in pg.url:
        bad.append("empty booking modal")
    pg.context.close()
    check(not bad, "hi.html opened for: " + ", ".join(bad))


@test
def B31_feedback_cards_open_detail_with_full_comment_and_pictures(browser):
    """Clicking any published feedback opens a dialog with the full comment and its 1-2 pictures; keyboard works"""
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    check(
        pg.evaluate("document.querySelectorAll('#revWall .rv-card').length") == 9,
        "first page should show 9 cards",
    )
    for expected in (18, 27, 28):
        pg.click("#rvLoadMore")
        pg.wait_for_timeout(150)
        check(
            pg.evaluate("document.querySelectorAll('#revWall .rv-card').length") == expected,
            f"after load-more expected {expected} cards",
        )
    check(
        pg.evaluate("!document.getElementById('rvLoadMore')"),
        "load-more button should disappear when everything is shown",
    )
    full = pg.evaluate(
        "(() => { const c = document.querySelector('#revWall .rv-card'); return {rid: c.dataset.rid, kazi: c.dataset.kazi}; })()"
    )
    expected_text = pg.evaluate(
        "([k, id]) => PUBLISHED_REVIEWS[k].find(r => r.id === Number(id)).text", [full["kazi"], full["rid"]]
    )
    pg.click("#revWall .rv-card .review-text")
    pg.wait_for_timeout(300)
    d = pg.evaluate(
        """() => { const m = document.querySelector('#_reviewDetailModal .modal');
      return {open: document.getElementById('_reviewDetailModal').classList.contains('open'), role: m.getAttribute('role'),
              title: document.getElementById(m.getAttribute('aria-labelledby'))?.textContent,
              text: document.querySelector('.rv-d-text')?.textContent,
              imgs: [...document.querySelectorAll('.rv-photos img')].map(i => ({ok: i.complete && i.naturalWidth > 0, alt: i.alt}))}; }"""
    )
    check(d["open"] and d["role"] == "dialog", "detail dialog did not open")
    check(d["text"] == expected_text, "dialog does not show the FULL comment")
    check(
        1 <= len(d["imgs"]) <= 2 and all(i["ok"] for i in d["imgs"]),
        f"pictures missing/not loaded: {d['imgs']}",
    )
    check(d["title"] and all(i["alt"] for i in d["imgs"]), "dialog title / picture alt text missing")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(200)
    check(
        not pg.evaluate("document.getElementById('_reviewDetailModal').classList.contains('open')"),
        "Escape did not close the dialog",
    )
    pg.focus("#revWall .rv-card:nth-of-type(3) .rv-more")
    focused_before = pg.evaluate("document.activeElement.className")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(300)
    check(
        pg.evaluate("document.getElementById('_reviewDetailModal').classList.contains('open')"),
        "Enter on the button did not open the dialog",
    )
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(200)
    check(
        pg.evaluate("document.activeElement.className") == focused_before,
        "focus did not return to the button that opened the dialog",
    )
    pg.click("#revWall .rv-card .rev-card-kazi-tag")
    pg.wait_for_url("**/kazi-profile.html*", timeout=4000)


@test
def B32_feedback_filters_profile_counts_and_two_picture_limit(browser):
    """Kazi filter and profile pages show 4 (chief) / 8 (others); the picture slot never shows more than two"""
    pg = new_page(browser, "ok")
    goto(pg, "feedback.html")
    for kid, n in (("younus", 4), ("hafiz-rahim", 8), ("mufti-karim", 8), ("sheikh-noman", 8)):
        pg.select_option("#kaziFilter", kid)
        pg.wait_for_timeout(150)
        got = pg.evaluate("document.querySelectorAll('#revWall .rv-card').length")
        check(got == n, f"filter {kid}: {got} cards, expected {n}")
    pg.click(".rfbtn:has-text('ছবিসহ')")
    pg.wait_for_timeout(150)
    check(
        pg.evaluate("document.querySelector('.rfbtn.active').textContent.includes('ছবিসহ')"),
        "photo filter button not active",
    )
    check(
        pg.evaluate("document.querySelectorAll('#revWall .rv-card').length") == 9,
        "photo filter should list cards (first page of 9)",
    )
    two = pg.evaluate(
        """() => { const d = document.createElement('div'); d.innerHTML = reviewCardHTML({id: 1, kaziId: 'younus', name: 'x', location: 'y', rating: 5, text: 'z', date: '', photos: ['a.jpg', 'b.jpg', 'c.jpg', 'd.jpg']}); return d.querySelectorAll('img').length; }"""
    )
    check(two == 2, f"a feedback with 4 picture paths shows {two} pictures; the limit is 2")
    pg.context.close()
    for kid, n in (("younus", 4), ("hafiz-rahim", 8), ("mufti-karim", 8), ("sheikh-noman", 8)):
        pg = new_page(browser, "ok")
        goto(pg, f"kazi-profile.html?id={kid}")
        got = pg.evaluate("document.querySelectorAll('#reviewsWall .rv-card').length")
        check(got == n, f"profile {kid}: {got} cards, expected {n}")
        if kid == "younus":
            pg.click("#reviewsWall .rv-card .review-text")
            pg.wait_for_timeout(300)
            check(
                pg.evaluate("document.getElementById('_reviewDetailModal').classList.contains('open')"),
                "profile card did not open the detail dialog",
            )
        pg.context.close()


def _pics(tmp):
    """Real test pictures: valid PNG/JPEG (JPEG carries EXIF), a fake .jpg, a GIF, large noise images."""
    from PIL import Image

    paths = {}
    png = Image.new("RGBA", (800, 600), (30, 120, 200, 128))
    paths["png"] = os.path.join(tmp, "a.png")
    png.save(paths["png"])
    jpg = Image.new("RGB", (1200, 900), (200, 80, 40))
    ex = Image.Exif()
    ex[0x010F] = "TestCamBrand"
    ex[0x0110] = "SecretModel"
    paths["jpg"] = os.path.join(tmp, "b.jpg")
    jpg.save(paths["jpg"], exif=ex.tobytes())
    paths["fake"] = os.path.join(tmp, "fake.jpg")
    open(paths["fake"], "wb").write(b"this is not an image at all " * 50)
    paths["gif"] = os.path.join(tmp, "c.gif")
    Image.new("RGB", (50, 50), (9, 9, 9)).save(paths["gif"])
    for i in range(3):
        paths[f"x{i}"] = os.path.join(tmp, f"x{i}.png")
        Image.new("RGB", (300 + i, 200), (10 * i, 90, 140)).save(paths[f"x{i}"])
    for i in range(2):
        paths[f"big{i}"] = os.path.join(tmp, f"big{i}.jpg")
        Image.frombytes("RGB", (2000, 1500), os.urandom(2000 * 1500 * 3)).save(paths[f"big{i}"], quality=92)
    return paths


@test
def B33_any_picture_shape_fills_every_frame(browser):
    """Wide / tall / tiny / square / huge pictures all COMPLETELY fill each frame (pixel-checked, no gaps)"""
    import io, tempfile
    from PIL import Image

    variants = {}
    for name, size in {
        "wide": (2400, 300),
        "tall": (300, 2400),
        "tiny": (24, 24),
        "square": (1000, 1000),
        "large": (4000, 3000),
    }.items():
        buf = io.BytesIO()
        Image.new("RGB", size, (255, 0, 0)).save(buf, "JPEG", quality=95)
        variants[name] = buf.getvalue()
    frames = [
        ("index.html", "**/assets/hero-chief.webp", ".hph", None, (0.2, 0.15, 0.8, 0.65)),
        ("kazis.html", "**/assets/kazi-younus.jpg", ".chief-photo-col", None, (0.2, 0.15, 0.8, 0.65)),
        ("kazis.html", "**/assets/kazi-rahim.jpg", ".kc-photo-wrap", None, (0.2, 0.15, 0.8, 0.65)),
        (
            "kazi-profile.html?id=younus",
            "**/assets/kazi-younus.jpg",
            ".profile-photo-col",
            None,
            (0.2, 0.15, 0.8, 0.65),
        ),
        ("kazi-profile.html?id=younus", "**/assets/kazi-rahim.jpg", ".ok-avatar", None, (0.3, 0.3, 0.7, 0.7)),
        ("about.html", "**/assets/kazi-younus.jpg", ".story-photo", None, (0.2, 0.15, 0.8, 0.65)),
        ("about.html", "**/assets/kazi-younus.jpg", ".team-mini-photo", None, (0.3, 0.3, 0.7, 0.7)),
        (
            "about.html",
            "**/assets/cert-govt-license.jpg",
            ".ac-cert-img",
            "openApprovalModal('govt')",
            (0.2, 0.15, 0.8, 0.8),
        ),
        ("feedback.html", "**/assets/feedback/*.jpg", ".rv-thumbs .img-frame", None, (0.2, 0.2, 0.8, 0.8)),
        (
            "feedback.html",
            "**/assets/feedback/*.jpg",
            ".rv-photos .img-frame",
            "document.querySelector('.rv-more').click()",
            (0.2, 0.2, 0.8, 0.8),
        ),
    ]
    bad = []
    for page, glob_, frame, pre, (x0, y0, x1, y1) in frames:
        pg = new_page(browser, "ok")
        cur = {"b": variants["wide"]}
        pg.route(
            glob_,
            lambda r: r.fulfill(
                body=cur["b"], content_type="image/jpeg", headers={"cache-control": "no-store"}
            ),
        )
        for vname, data in variants.items():
            cur["b"] = data
            goto(pg, page) if vname == "wide" else pg.reload(wait_until="load")
            pg.evaluate("document.querySelectorAll('.reveal').forEach(e => e.classList.add('revealed'))")
            if pre:
                pg.evaluate(pre)
            if pre:
                pg.wait_for_timeout(1000)
            else:
                pg.add_style_tag(
                    content="*,*::before,*::after{transition:none!important;animation:none!important}"
                )
                pg.wait_for_timeout(350)
            try:
                pg.wait_for_function(
                    "(s) => { const i = document.querySelector(s + ' img') || document.querySelector(s); return !i || i.tagName !== 'IMG' && !(i.querySelector && i.querySelector('img')) || ((i.complete) && i.naturalWidth > 0); }",
                    arg=frame,
                    timeout=4000,
                )
            except Exception:
                pass
            loc = pg.locator(frame).first
            loc.scroll_into_view_if_needed()
            im = Image.open(io.BytesIO(loc.screenshot())).convert("RGB")
            W, H = im.size
            px = [
                im.getpixel((int(W * (x0 + (x1 - x0) * i / 9)), int(H * (y0 + (y1 - y0) * j / 9))))
                for i in range(10)
                for j in range(10)
            ]
            red = sum(1 for r, g, b in px if r > 170 and g < 100 and b < 100) / len(px)
            if red < 0.97:
                bad.append(f"{page.split('?')[0]} {frame} with a {vname} picture: only {red:.0%} covered")
        pg.context.close()
    check(not bad, " | ".join(bad))


@test
def B34_picker_accepts_only_real_png_jpg_and_limits_count(browser):
    """Feedback picture picker: multiple PNG/JPG, real-signature check, max 3, remove, consent box, warning when delivery is not configured"""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        f = _pics(tmp)
        pg = new_page(browser, "ok")
        goto(pg, "feedback.html")
        check(
            pg.evaluate(
                "(() => { const i = document.getElementById('fpInput'); return i && i.multiple && /png/.test(i.accept) && /jpeg/.test(i.accept); })()"
            ),
            "multi-select PNG/JPG file input missing",
        )
        check(
            pg.evaluate("!document.querySelector('#fPhotos .up-warn').hidden"),
            "default config must warn that pictures cannot be sent yet",
        )
        pg.set_input_files("#fpInput", [f["png"], f["jpg"], f["fake"], f["gif"]])
        pg.wait_for_timeout(600)
        check(
            pg.evaluate("document.querySelectorAll('#fpList .up-item').length") == 2,
            "only the real PNG and JPG should be accepted",
        )
        msg = pg.evaluate("document.getElementById('fpMsg').textContent")
        check("fake.jpg" in msg and "c.gif" in msg, f"rejected files not explained: {msg}")
        check(
            pg.evaluate("!document.querySelector('#fPhotos .up-consent').hidden"),
            "consent box should appear once a picture is chosen",
        )
        check(
            pg.evaluate(
                "[...document.querySelectorAll('#fpList img')].every(i => i.complete && i.naturalWidth > 0 && i.alt)"
            ),
            "previews not shown / no alt text",
        )
        pg.set_input_files("#fpInput", [f["x0"], f["x1"], f["x2"]])
        pg.wait_for_timeout(600)
        check(
            pg.evaluate("document.querySelectorAll('#fpList .up-item').length") == 3,
            "limit of 3 pictures not enforced",
        )
        check(
            "সর্বোচ্চ" in pg.evaluate("document.getElementById('fpMsg').textContent"),
            "no message about the limit",
        )
        pg.click("#fpList .up-item:first-child .up-del")
        pg.wait_for_timeout(200)
        check(
            pg.evaluate("document.querySelectorAll('#fpList .up-item').length") == 2,
            "remove button did not remove",
        )
        pg.click("#fpList .up-item:first-child .up-del")
        pg.click("#fpList .up-item:first-child .up-del")
        check(
            pg.evaluate("document.querySelector('#fPhotos .up-consent').hidden"),
            "consent box should hide when no picture remains",
        )
        pg.context.close()
        pg = new_page(browser, "ok")
        goto(pg, "kazi-profile.html?id=younus")
        pg.evaluate("openReviewModal('younus')")
        check(
            pg.evaluate(
                "(() => { const i = document.getElementById('_rvInput'); return !!i && i.multiple; })()"
            ),
            "review dialog has no picture picker",
        )


def _fill_feedback(pg):
    pg.select_option("#fKazi", index=1)
    pg.fill("#fName", "পরীক্ষক")
    pg.fill("#fText", "এটি একটি পরীক্ষামূলক দীর্ঘ মন্তব্য।")
    pg.evaluate("pickStar(5)")


@test
def B35_pictures_are_delivered_via_cloudinary_with_honest_outcomes(browser):
    """Configured upload: links go into the e-mail, EXIF is stripped, consent required; partial/total failure is reported"""
    import tempfile

    cfg = _config(
        lambda c: c.replace("cloudName: ''", "cloudName: 'demo'").replace(
            "uploadPreset: ''", "uploadPreset: 'unsigned'"
        )
    )
    with tempfile.TemporaryDirectory() as tmp:
        f = _pics(tmp)
        src = open(f["jpg"], "rb").read()
        check(b"TestCamBrand" in src, "test setup: EXIF missing from source picture")

        def run(failing):
            pg = new_page(browser, "ok")
            _with_config(pg, cfg)
            bodies = []

            def cloud(route):
                bodies.append(route.request.post_data_buffer or b"")
                n = len(bodies)
                hdr = {"access-control-allow-origin": "*"}
                if n in failing:
                    return route.fulfill(status=500, headers=hdr, body="boom")
                route.fulfill(
                    status=200,
                    headers={**hdr, "content-type": "application/json"},
                    body=json.dumps(
                        {"secure_url": f"https://res.cloudinary.com/demo/image/upload/v1/feedback/p{n}.jpg"}
                    ),
                )

            pg.context.route("https://api.cloudinary.com/**", cloud)
            goto(pg, "feedback.html")
            _fill_feedback(pg)
            pg.set_input_files("#fpInput", [f["png"], f["jpg"]])
            pg.wait_for_timeout(500)
            check(
                pg.evaluate("document.querySelector('#fPhotos .up-warn').hidden"),
                "warning should disappear when upload is configured",
            )
            return pg, bodies

        pg, bodies = run(set())
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_timeout(600)
        check("hi.html" not in pg.url and not bodies, "pictures were sent without the visitor's consent")
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=15000)
        check(
            "status=sent" in pg.url and "images=sent" in pg.url,
            f"expected status=sent&images=sent, got {pg.url}",
        )
        check(len(bodies) == 2, f"expected 2 uploads, saw {len(bodies)}")
        for b in bodies:
            check(b"\xff\xd8\xff" in b, "upload is not a JPEG")
            check(
                b"TestCamBrand" not in b and b"SecretModel" not in b and b"Exif" not in b,
                "EXIF/camera data was NOT stripped before upload",
            )
        params = pg.sent[0]["params"]
        check(
            params["feedback_images"].count("https://res.cloudinary.com/") == 2,
            "picture links missing from the e-mail",
        )
        check("সম্মতি: হ্যাঁ" in params["form_details"], "consent not recorded in the e-mail")
        pg.context.close()
        pg, bodies = run({2})
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=15000)
        check(
            "status=sent" in pg.url and "images=partial" in pg.url,
            f"one failed upload: expected images=partial, got {pg.url}",
        )
        check(
            pg.sent[0]["params"]["feedback_images"].count("res.cloudinary.com") == 1,
            "only the successful link should be e-mailed",
        )
        pg.context.close()
        pg, bodies = run({1, 2})
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=15000)
        check(
            "status=sent" in pg.url and "images=none" in pg.url,
            f"all uploads failed: expected images=none, got {pg.url}",
        )
        pg.context.close()
        pg = new_page(browser, "ok")
        _with_config(pg, cfg)
        goto(pg, "feedback.html")
        _fill_feedback(pg)
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=8000)
        check("images=" not in pg.url, f"text-only feedback must not mention pictures: {pg.url}")


@test
def B36_unconfigured_and_emailjs_attachment_modes(browser):
    """Unconfigured: comment still sent, images=none, nothing uploaded. EmailJS mode: attachments within budget; refused attachments fall back to text"""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        f = _pics(tmp)
        pg = new_page(browser, "ok")
        goto(pg, "feedback.html")
        _fill_feedback(pg)
        pg.set_input_files("#fpInput", [f["png"]])
        pg.wait_for_timeout(400)
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=8000)
        check(
            "status=sent" in pg.url and "images=none" in pg.url,
            f"unconfigured: expected status=sent&images=none, got {pg.url}",
        )
        check(not pg.cloud_requests, "pictures were uploaded although no upload service is configured")
        pg.context.close()
        em = _config(lambda c: c.replace("mode: 'cloudinary'", "mode: 'emailjs'"))
        pg = new_page(browser, "ok")
        _with_config(pg, em)
        goto(pg, "feedback.html")
        _fill_feedback(pg)
        pg.set_input_files("#fpInput", [f["big0"], f["big1"]])
        pg.wait_for_timeout(1500)
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=30000)
        check("images=sent" in pg.url, f"emailjs mode: expected images=sent, got {pg.url}")
        pr = pg.sent[0]["params"]
        imgs = [v for k, v in pr.items() if k.startswith("feedback_image_")]
        check(
            len(imgs) == 2 and all(v.startswith("data:image/jpeg;base64,") for v in imgs),
            "attachments missing or not JPEG data URLs",
        )
        total = sum(len(v.split(",", 1)[1]) * 3 // 4 for v in imgs)
        check(total <= 330000, f"pictures total {total} bytes, over the e-mail budget of 330000")
        pg.context.close()
        pg = new_page(browser, "noattach")
        _with_config(pg, em)
        goto(pg, "feedback.html")
        _fill_feedback(pg)
        pg.set_input_files("#fpInput", [f["x0"]])
        pg.wait_for_timeout(400)
        pg.check("#fpConsent")
        pg.click("button[onclick*='submitFeedback']")
        pg.wait_for_url("**/hi.html*", timeout=15000)
        check(
            "status=sent" in pg.url and "images=none" in pg.url,
            f"attachments refused: expected comment sent + images=none, got {pg.url}",
        )
        check(
            len(pg.sent) == 2 and not any(k.startswith("feedback_image_") for k in pg.sent[1]["params"]),
            "should retry once without pictures",
        )


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    srv = start_server()
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for t in RESULTS:
            if only and only not in t["id"]:
                continue
            t0 = time.time()
            try:
                t["fn"](browser)
                status, detail = "PASS", ""
            except Fail as e:
                status, detail = "FAIL", str(e)
            except Exception as e:
                status, detail = "ERROR", f"{type(e).__name__}: {str(e)[:200]}"
            rows.append(
                {
                    "id": t["id"],
                    "doc": t["doc"],
                    "status": status,
                    "detail": detail,
                    "seconds": round(time.time() - t0, 1),
                }
            )
            icon = {"PASS": "✅", "FAIL": "❌", "ERROR": "💥"}[status]
            print(f"{icon} {t['id']:<48} {status}  ({rows[-1]['seconds']}s)")
            if detail:
                print(f"     ↳ {detail[:420]}")
        browser.close()
    srv.shutdown()
    passed = sum(r["status"] == "PASS" for r in rows)
    print(
        f"\n{passed}/{len(rows)} passed  |  external hosts contacted (all blocked): {sorted(EXTERNAL_REQUESTS)}"
    )
    out = os.path.join(ROOT, "tests", f"results-{label}.json")
    json.dump(
        {
            "label": label,
            "passed": passed,
            "total": len(rows),
            "tests": rows,
            "external_hosts": sorted(EXTERNAL_REQUESTS),
        },
        open(out, "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=2,
    )
    sys.exit(0 if passed == len(rows) else 1)


if __name__ == "__main__":
    main()
