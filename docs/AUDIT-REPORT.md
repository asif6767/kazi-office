# Audit & Remediation Report — Younus Kazi Office website

Scope: the uploaded `kazi-office-main.zip` (39 entries, 33 tracked files). No live URL was provided, so **no live-site, DNS, TLS, hosting or EmailJS-dashboard checks were possible**. Everything below is from reading the source and running it in headless Chromium 157 (Playwright) with external network blocked.

Legend — **Detected** · **Fixed** (code changed) · **Tested** (automated test passes) · **Verified** (independently re-checked) · **Not verified** · **Needs human** (owner/legal decision).

---

## 1. Inventory (what really exists)

| Area | Finding |
|---|---|
| Type | Static site: 6 HTML pages, vanilla JS, 6 CSS files. **No backend, no database, no auth, no API, no payments, no AI features.** Anything the README implied beyond that does not exist. |
| Delivery | All forms → EmailJS (client-side) → one Gmail inbox. Nothing is stored server-side. |
| Data | Kazi records hard-coded in `data/kazis.js`; reviews/applications were kept in each visitor's `localStorage`. |
| Hosting/CI | GitHub Pages workflow published the **entire repo** (incl. `Main.java`, 2 MB PNG) with **no tests**. |
| Stray | `Main.java` (Hello-World), duplicate root `kazis.js`, README describing a different file layout. |

## 2. Test evidence

Suite: `tests/e2e.py` — 42 tests (6 static, 36 browser). Identical file run against the original code ("before") and the repaired code ("after"). Results: `tests/results-before.json`, `tests/results-after.json`.

| | Before | After |
|---|---|---|
| Passed | 2 / 30 on the first 30-test version of the suite (only B14 no-overflow and B21 hostile-?id) | 42 / 42 (see `results-after.json`) |

Not run / not possible: live URL checks, Lighthouse/WebPageTest, load testing, real EmailJS delivery, real-device/screen-reader testing, Safari/Firefox, penetration test. **A passing suite is not a security audit.**

## 3. Issue register

Severity: P0 critical · P1 high · P2 medium · P3 low.

| ID | P | Category | Finding (root cause) | Status |
|---|---|---|---|---|
| K-01 | P0 | Integrity | **Booking forms were fake.** `_submitBooking()` / `submitHomeBooking()` validated, cleared the form and showed "আপনার বুকিং নিশ্চিত হয়েছে" — nothing was sent or stored. Customers believed they had booked. | Fixed · Tested (B03–B05) |
| K-02 | P0 | Integrity | **False success on failure.** Service form's `.catch()` and the "EmailJS not loaded" branch both showed "আবেদন গৃহীত হয়েছে"; join form logged a warning and still showed success. Data silently lost. | Fixed · Tested (B06, B10) |
| K-03 | P0 | Trust/Legal | Every phone/WhatsApp number was `+880XXXXXXXXXX` (24 places), incl. floating WhatsApp button and "২৪/৭ WhatsApp সাপোর্ট". Address `[আপনার পূর্ণ ঠিকানা]`; map pinned on generic central Dhaka. | Fixed (hidden until configured via `js/config.js`) · Tested (B02, B24). **Needs human: supply real values.** |
| K-04 | P0 | Trust/Legal | Invented credential data shown publicly: licence numbers (`BD-KAZI-OFFICE-00001`, `SHALISHI-BD-0142`…), "✔ সরকারি অনুমোদন" badges, placeholder boxes telling the owner to "add certificate image here". | Fixed (gated by `credentialsVerified=false`) · Tested (B24). **Needs human + legal review.** |
| K-05 | P1 | Trust | Seeded fake testimonials (names/locations), hard-coded "৪.৯ গড় রেটিং", static 5.0 ratings presented as real. Reviews were per-browser `localStorage`, so no visitor could ever see another's review while the toast said it was "added". | Fixed (gated by `reviewsVerified=false`; feedback now e-mailed for moderation) · Tested (B11, B13). **Needs human.** |
| K-06 | P1 | Privacy | Join form stored NID, DOB, address, phone, photo in plaintext `localStorage`; NID numbers also e-mailed via third party. | Browser storage removed + legacy data purged · Tested (B09, B12). E-mailing NID **Needs human decision** (SECURITY.md). |
| K-07 | P1 | Integrity | Document/photo/CV uploads were read into memory but **never transmitted** (only filenames mailed) while UI said "uploaded". | Fixed (upload UI removed, honest note) · Tested (B07, B11) |
| K-08 | P1 | Resilience | `emailjs.init()` at top of `feedback.js`/inline script threw when the CDN failed, aborting page init (feedback wall blank, dropdowns half-built). | Fixed · Tested (B01, B23) |
| K-09 | P1 | Security | Unescaped interpolation into `innerHTML`/attributes: review `photo`/`date`, upload filenames (attribute injection → script). Reachable only via the user's own storage/files (self-XSS), but latent if a backend is added. | Fixed (escH incl. `'`, sinks removed) · Tested (B08, B12, B21) |
| K-10 | P1 | Security | EmailJS public key/service/template + admin Gmail in client code; client-supplied `to_email`. Abuse/relay risk depends on dashboard settings. | **Not verified. Needs human** (SECURITY.md §EmailJS) |
| K-11 | P1 | Legal | Claims needing evidence: "সরকার অনুমোদিত", "Ministry of Religious Affairs" as licensor, "Islamic Foundation approved", "Salishi board approved", one office serving "15 districts". Public legal sources indicate nikah registrars are licensed under the Law Ministry framework for a defined local area. | **Needs human + lawyer.** Not edited (claims left as owner content). |
| K-12 | P1 | Trust | Hero photo filename is `Gemini_Generated_Image…` and shows a Gemini sparkle watermark → possibly an AI-generated face presented as the real chief kazi. | **Needs human** (confirm it is a real photo). Optimised and kept. |
| K-13 | P2 | UI | Team-card bios invisible (white text, `!important`, on white card); root cause in `kazi-ui-fixes.css`. | Fixed · Verified visually, B22 |
| K-14 | P2 | UI | 5 undefined CSS variables (`--color-gold-*`, `--color-cream-dark`) in `index.html`. | Fixed (aliases) |
| K-15 | P2 | UI | Placeholder photo boxes displayed raw paths (`assets/kazi-rahim.jpg`, `wedding-1.jpg` …) to visitors; hero showed a leftover dashed placeholder under the photo. | Fixed (monogram avatars, galleries removed) · Tested (B25) |
| K-16 | P2 | UI | Back-to-top button never appeared (element cached before injection). Profile breadcrumb hidden under fixed navbar. Mixed Latin/Bengali digits. Static "এখন উপলব্ধ" implied live status. | Fixed |
| K-17 | P2 | A11y | 0 `<main>`, 0 ARIA, no `role=dialog`, no Esc/focus trap/focus restore, unlabeled inputs (21 inputs / 0 `label[for]`), hidden menu/overlays still tabbable, unnamed iframe/hamburger, div-buttons, no reduced-motion, no skip link. | Fixed · Tested (B15–B20, axe 0 serious/critical) |
| K-18 | P2 | A11y | Primary gold buttons 2.65:1, gold text 2.51:1, gold-light chips ≈2.5–3.4:1, muted text 4.36:1 on cream. | Fixed (token split + deeper golds) · Tested (B22 pixel-sampled) |
| K-19 | P2 | Perf | 2 MB PNG hero (→ 51 KB WebP); fonts via CSS `@import` (render-blocking chain). | Fixed (measured file sizes only; **no Lighthouse/LCP measured**) |
| K-20 | P2 | Security | No CSP; unpinned `@emailjs/browser@4` without SRI. | Fixed (CSP meta w/ documented limits; pinned + SRI, hash **not compared to live CDN**) |
| K-21 | P2 | DevOps | CI deployed everything untested; no gate. | Fixed (test → deploy; runtime-only artifact) — **workflow not executed in GitHub** |
| K-22 | P3 | SEO | Missing meta descriptions/favicon (404 noise). | Fixed |
| K-23 | P3 | Content | Stats inconsistent (chief 5,200 vs sum of kazis 8,920 vs "5,000+"); footer year hard-coded. | Year fixed. Numbers **Need human**. |
| K-24 | P3 | Debt | ~100 inline `onclick`/`style` attributes force CSP `'unsafe-inline'`; two parallel token systems; `kazi-ui-fixes.css` patch-on-patch; dead CSS for removed lightbox/upload. | Not fixed (roadmap) |
| K-25 | P3 | Privacy | No privacy notice/consent text. | **Needs human** |

## 4. Changes (important ones)

New: `js/config.js`, `js/mail.js`, `js/contact.js`, `data/reviews.js`, `css/accessibility.css`, `tests/e2e.py`, `tools/check_site.py`, `docs/*`, `package.json`.
Rewritten: `script.js`, `data/kazis.js`, `js/{index,kazis,about,kazi-profile,feedback,join-kazi}.js`. Edited: `js/service-detail.js`, `js/approval-cert.js`, all 6 HTML files, `style.css` (tokens, `@import` removed), `css/kazi-ui-fixes.css`, CI workflow, README.
Removed: `Main.java`, root `kazis.js`; 2 MB PNG moved to `design-source/` (not deployed).
**Behaviour changes the owner will notice:** no testimonials/ratings/licence badges/galleries until verified; contact items appear only once configured; booking says "request sent… not final until confirmed"; document upload removed.

## 5. Quality scorecard (evidence-based; 0–100)

Categories with nothing to evaluate are marked N/A rather than scored.

| Category | Before → After | Evidence / what is missing |
|---|---|---|
| Visual design / product identity | 60 → 66 | Cohesive cream-gold identity existed; still template-like (pill tags, orbs, card grids). I fixed defects, **did not redesign** — a bespoke identity needs the owner's brand input. |
| UI/UX | 40 → 70 | Fake confirmations, placeholder text, invisible text removed. No usability testing. |
| Frontend quality | 45 → 68 | Escaping, shared helpers, no dead stubs; inline handlers + no types remain. |
| Backend / DB / API / Auth / Authorization / Multi-tenant | N/A | Do not exist. (The *absence* of any server means bookings depend on one e-mail inbox.) |
| Application security | 35 → 62 | Sinks fixed, CSP (with `unsafe-inline`), SRI. EmailJS abuse controls **not verified**. No pentest. |
| Privacy | 25 → 50 | Browser storage removed; NID e-mailing and consent still open. |
| Accessibility | 20 → 78 | axe-core 0 serious/critical on 6 pages; keyboard/modal tests; computed contrast. **No screen-reader or real-device testing;** WCAG 2.2 AA not certified. |
| Responsiveness | 70 → 72 | No overflow at 320–1280 px (tested before and after). Not tested on real devices/other engines. |
| Performance | 45 → 60 | Payload reduction measured (hero −97%); **no LCP/INP/CLS/TTFB measurements.** |
| Reliability | 25 → 60 | Honest failure paths, CDN-outage tolerance (tested). No monitoring, retries or queue; submission relies on one third party. |
| Testing | 0 → 72 | 42 automated tests; no unit tests, no cross-browser, CI not run remotely. |
| CI/CD, deployment | 30 → 60 | Gated pipeline written, **not executed**; no staging, rollback = git revert. |
| Observability | 0 → 0 | None. |
| Documentation | 25 → 70 | Accurate README, security notes, this report. |
| Maintainability | 40 → 62 | Single config; duplication reduced; debt listed. |
| AI engineering | N/A | No AI features exist. |
| **Production readiness** | 15 → 50 | See verdict. |

## 6. Verdict

**TESTING READY** (suitable for controlled testing / staging). **Not PRODUCTION READY**, because release-blocking items need information only the owner has: real contacts (K-03), evidence for credentials and legal claims (K-04, K-11), authenticity of the hero photo (K-12), EmailJS hardening (K-10) and the NID-collection decision (K-06). Until `js/config.js` is filled, customers have **no phone/WhatsApp channel** — only the e-mail-backed forms.

## 7. Risk register (remaining)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Single point of failure: all leads depend on EmailJS + one Gmail inbox; no delivery receipt to the customer | Med | High | Fixed phone/WhatsApp; confirmation call; consider a form backend with storage |
| EmailJS abuse / quota exhaustion / mail relay | Med | Med | Dashboard origin lock, fixed recipient, CAPTCHA |
| Misrepresentation (licence/approval wording) | Med | High | Evidence + lawyer review before enabling `credentialsVerified` |
| NID/DOB e-mailed in clear | High | High | Collect at appointment; business mailbox |
| `unsafe-inline` CSP | Low | Med | Remove inline handlers |

## 8. Roadmap

1. Owner fills config; verify hero photo; legal review of claims. 2. Lock down EmailJS; decide NID policy; add privacy notice. 3. Add a small backend or form service with storage + confirmation SMS/email. 4. Remove inline handlers → strict CSP; self-host fonts. 5. Lighthouse/WebPageTest baseline and budgets; real-device + screen-reader pass; Firefox/WebKit in CI. 6. Brand pass (distinct identity, real photography).

---

## 9. Addendum — owner-requested changes (hi.html, image frames, sample data)

| Request | Implementation | Evidence |
|---|---|---|
| Open `hi.html` when a valid form is submitted; data still e-mailed | `hi.html` (shows only "Hi 69"), `css/hi.css`, `js/hi.js` (separate, almost empty files). `goHi(result)` in `script.js` runs on all 6 submit paths after the e-mail attempt finishes and opens `hi.html?status=sent` or `?status=failed`; invalid/incomplete forms never redirect. | B26 (6 paths, status=sent), B03/B05/B06/B10/B11 (status=failed), B30 (invalid forms stay), B28 |

**Design note (supersedes K-02 for the redirect):** on owner request the visitor now reaches `hi.html` even when the e-mail could not be sent. The page itself claims nothing yet, and the result is passed as `status` so the final page can tell the truth — **until it does, a failed send is invisible to the visitor** (the office also receives nothing).
| Images fit their frame exactly | `css/frames.css`: `object-fit: cover` inside frames that define the size; reusable `.img-frame` helper; hero, team cards, chief card, profile, founder photo, certificate image and Google Map | B27 measures picture vs frame at 1280 px and 390 px (≤1.5 px difference, `cover`, file loaded) |
| Add sample phone/e-mail/documents and photo & certificate file locations | `js/config.js` (marked SAMPLE), `assets/kazi-*.jpg`, `assets/cert-*.jpg` (generated labelled SAMPLE images; the chief's photo is the existing hero image), certificate dialog now shows the image + licence details | B24, B25, `check_site.py` warns until replaced |

Issue found and fixed while doing this: my new "date not in the past" validation would have rejected the **marriage date** in the divorce form (a past date by nature). It now applies to appointment dates only (B29 regression test).

Consequences to be aware of: **sample licence numbers, issuers and certificate images are now publicly visible** (`credentialsVerified: true` per your request). They are placeholder text — the legal/evidence concerns in K-04/K-11 still apply until you replace them with real documents. Sample phone/e-mail are not real; do not publish before replacing. Map pane could not be rendered with live Google tiles in the offline test environment (sizing only was verified).

### Addendum 2 — published feedback with pictures (owner request)

* `data/reviews.js`: 28 **made-up sample** feedbacks — 4 for the chief kazi, 8 for each other kazi — each with 1–2 picture paths (`assets/feedback/*.jpg`, 42 labelled SAMPLE images). `reviewsVerified` is now `true` so they are visible; set it to `false` to hide all feedback and star ratings.
* Any feedback card (feedback page, kazi profile, home page) opens a dialog with the full comment and its pictures; works with mouse and keyboard (Enter, Esc, focus returns). Feedback page: 9 per page + "load more", filters for kazi / 5-star / "with pictures".
* Picture limit of two is enforced in code (`reviewPhotos`) and by `tools/check_site.py`.
* **Not built:** visitor picture upload. The feedback form still e-mails text only; uploads need server-side storage (EmailJS cannot reliably carry images). The form tells visitors to contact the office with 1–2 pictures, to be published with consent by the owner.
* Tests: S06 (data: 4/8/8/8, 1–2 existing pictures, unique ids), B13 (visibility switch), B31 (open/full text/pictures/keyboard/load-more), B32 (filters, profile counts, two-picture cap), B27 (thumbnail and dialog pictures fit their frames).
* **Integrity reminder (K-05 reversed on request):** the sample names, comments, dates and ratings are fabricated and now publicly visible, and star averages on kazi cards are computed from them. Replace with genuine, consented feedback before publishing, or set `reviewsVerified: false`.

### Addendum 3 — visitor picture upload + proof that pictures fit frames (owner request)

* **Upload picker** (`js/uploads.js`): multiple PNG/JPG (max 3), previews, remove, drag & drop, consent box, magic-byte type check, 10 MB cap, decode check, canvas re-encode (strips EXIF/GPS). On the feedback page and the review pop-up.
* **Why delivery needs setup:** EmailJS free = no attachments, 50 KB requests (paid: 500 KB / 2 MB / 30 MB — per a third-party pricing review; EmailJS docs confirm per-template variable attachments). So two routes are implemented: Cloudinary (links in e-mail; free) and EmailJS attachments (paid). Setup in `docs/IMAGE-UPLOAD.md`. **Not verified against live Cloudinary/EmailJS** — tests use fakes. Until configured the UI says so and sends the comment only; `hi.html` gets `images=none`.
* Failure handling: partial upload → `images=partial`; refused attachments → comment re-sent without pictures; pictures never sent without the consent tick.
* **Fit proof:** B33 replaces each picture with wide/tall/tiny/square/huge test images in 10 frames (hero, chief card, team card, profile, founder, round avatars ×2, certificate, feedback thumbnail, feedback dialog) and pixel-checks ≥97 % coverage. Small round avatars now show real photos; optional `photoFocus` controls the crop.
* Bugs found by the new tests and fixed: the review pop-up never mounted its picker (`window.Uploads` is not defined for a top-level `const`); consent checkbox was stretched by global form CSS.
* Privacy: pictures of people are personal data; third-party hosting (Cloudinary) and the consent wording need the owner's/legal review.

### Addendum 4 — readability refactor (owner request)

All comments were removed except those in the three files the owner edits by hand (`js/config.js`, `data/kazis.js`, `data/reviews.js`), where they say what to fill in; the `SAMPLE` markers there are also read by `tools/check_site.py`. Test docstrings were kept because the runner prints them as test names. Code was formatted with Prettier (HTML/CSS/JS/JSON/YAML) and Black (Python); configs are in the repository. Dead code removed: `seedReviews`, `_onReviewAdded`, the unused join-success dialog, and ~100 CSS rules for removed features (uploads, gallery tiles, lightbox, placeholder boxes). Prettier exposed two stray `</div>` in `index.html` (fixed). `S06` and the checker no longer depend on the file's text layout. No behaviour change: 42/42 tests pass before and after.
