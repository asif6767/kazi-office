# Visitor picture upload — how it works and how to switch it on

## What a visitor can do (works now, in the browser)
On the feedback page and in the "ফিডব্যাক দিন" pop-up on every page, a visitor can add **up to 3 pictures** (`imageUpload.max` in `js/config.js`): click "ছবি বেছে নিন" (several at once) or drag them in. They see previews, can remove any, and must tick a **consent box** before pictures are sent.

* Only real **PNG / JPG** files are accepted — the file's first bytes are checked, so a renamed `.txt` or a GIF is rejected with a message.
* Each file ≤ 10 MB; pictures are re-encoded to JPEG in the browser, which also **removes EXIF data (GPS position, camera info)**.
* The comment is always e-mailed. After submitting, `hi.html` opens with `?status=sent|failed` and, if pictures were attached, `&images=sent|partial|none`.

## Delivery needs a one-time setup (not possible to verify from the code)
The site has no server of its own, and **EmailJS's free plan has no attachments and a 50 KB request limit**. So choose one route. Until one is configured, the picker shows an orange notice and only the comment is sent (`images=none`).

### Route A — Cloudinary (free; recommended; works with the free EmailJS plan)
The picture is uploaded to your Cloudinary account and the e-mail you receive contains the **links**.
1. Create a free account at cloudinary.com; note your **cloud name**.
2. Settings → Upload → **Upload presets → Add**: Signing mode **Unsigned**; folder `feedback`; restrict allowed formats to jpg/png and set a maximum file size (e.g. 5 MB); consider turning on moderation.
3. Put the values in `js/config.js`: `imageUpload.cloudinary.cloudName` and `uploadPreset` (keep `mode: 'cloudinary'`).
4. Submit a test feedback with a picture; the e-mail should show `ছবি ১: https://res.cloudinary.com/…`.

Security note: an unsigned preset can be used by anyone who reads your site's JavaScript. The format/size limits and your Cloudinary quota alerts are what contain abuse. If abused, create a new preset and change its name in `config.js`. The CSP already allows `https://api.cloudinary.com`.

### Route B — pictures attached to the e-mail (paid EmailJS plan)
EmailJS attachments need a paid plan (Personal ≈ 500 KB per request, higher on Professional/Business — confirm current limits on emailjs.com/pricing).
1. In your EmailJS template → **Attachments** → add 3 attachments of type **Variable Attachment**, parameter names `feedback_image_1`, `feedback_image_2`, `feedback_image_3` (file names e.g. `photo1.jpg`).
2. In `js/config.js` set `imageUpload.mode: 'emailjs'` and adjust `emailjsBudgetBytes` to your plan (pictures are shrunk automatically to fit).
3. If the service refuses the attachments, the site resends the comment **without** pictures and reports `images=none`.

## Publishing a visitor's picture on the website (manual, by you)
1. Save the picture into `assets/feedback/`.
2. Add its path to that feedback's `photos` list in `data/reviews.js` (max two are shown).
3. Only publish pictures whose sender ticked the consent box.

## Will my pictures fit their frames?
Yes — for every picture slot on the site (home hero, chief card, team cards, profile photo, founder photo, small round avatars, certificate images, feedback thumbnails and detail pictures). The **frame** decides the size; your picture is scaled to *cover* it, so there is never empty space and nothing sticks out. Only the overflowing edge is cropped. `tests/e2e.py` (B33) proves this by swapping in very wide, very tall, tiny, square and huge pictures and checking that every frame is 100 % covered.

If a crop cuts off a face: in `data/kazis.js` give that kazi `photoFocus: 'center 20%'` (which part to keep visible). To show a whole picture uncropped use class `fit-contain` on its `.img-frame`.
