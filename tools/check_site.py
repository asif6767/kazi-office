#!/usr/bin/env python3
"""
Fast static checks (no browser). Exit code 1 on errors; warnings never fail the build
unless --strict is given (used for the go-live gate).

  python3 tools/check_site.py            # CI default
  python3 tools/check_site.py --strict   # also fails while placeholders / unverified claims remain
"""

import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
errors, warnings = [], []
strict = "--strict" in sys.argv
read = lambda p: open(p, encoding="utf-8").read()
pages = sorted(glob.glob("*.html"))
files = {os.path.relpath(p) for p in glob.glob("**/*", recursive=True) if os.path.isfile(p)}

for h in pages:
    t = read(h)
    t_nocomment = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    for m in re.finditer(r'(?:href|src)="([^"#?][^"]*)"', t_nocomment):
        u = m.group(1)
        if re.match(r"(https?:|mailto:|tel:|data:|javascript:)", u):
            continue
        if u.split("?")[0].split("#")[0] not in files:
            errors.append(f"{h}: broken local reference -> {u}")
    ids = re.findall(r'\bid="([^"]+)"', t)
    for i in {x for x in ids if ids.count(x) > 1}:
        errors.append(f"{h}: duplicate id '{i}'")
    for m in re.finditer(r'href="#([^"]+)"', t):
        if m.group(1) not in ids:
            errors.append(f"{h}: anchor #{m.group(1)} has no target")
    for tag in re.findall(r"<script[^>]+src=\"https?://[^\"]+\"[^>]*>", t):
        if "integrity=" not in tag or "crossorigin" not in tag:
            errors.append(f"{h}: third-party script without SRI/crossorigin: {tag[:90]}")
        if re.search(r"@\d+/", tag):
            errors.append(f"{h}: third-party script not pinned to an exact version")
    if len(re.findall(r"<main\b", t)) != 1:
        errors.append(f"{h}: expected exactly one <main>")
    if 'name="description"' not in t:
        errors.append(f"{h}: missing meta description")
    if "XXXX" in t:
        warnings.append(
            f"{h}: placeholder 'XXXX' still present in markup (hidden at runtime until js/config.js is filled)"
        )

js_all = "".join(read(f) for f in glob.glob("js/*.js") + glob.glob("data/*.js") + ["script.js"])
for h in pages:
    for fn in set(re.findall(r'on(?:click|change|input)="([A-Za-z_]\w*)\(', read(h))):
        if not re.search(rf"(?:function\s+{fn}\b|{fn}\s*=)", js_all):
            errors.append(f"{h}: inline handler {fn}() is not defined in any script")

for f in ("Main.java", "kazis.js"):
    if os.path.exists(f):
        errors.append(f"stray file in site root: {f}")
for f in glob.glob("*.png") + glob.glob("*.jpg"):
    if os.path.getsize(f) > 300_000:
        errors.append(f"oversized image in site root: {f}")

for src in ("data/kazis.js", "data/reviews.js", "js/approval-cert.js", "js/config.js"):
    for path in re.findall(r"""['"](assets/[\w\-./]+\.(?:jpe?g|png|webp|svg))['"]""", read(src)):
        if not os.path.exists(path):
            errors.append(f"{src}: image file not found -> {path}")

for m in re.finditer(r"photos:\s*\[([^\]]*)\]", read("data/reviews.js")):
    if len(re.findall(r"""['"]assets/""", m.group(1))) > 2:
        errors.append("data/reviews.js: a feedback lists more than 2 pictures (only the first 2 are shown)")

cfg = read("js/config.js")
for key in ("phone", "whatsapp", "address", "mapEmbedUrl"):
    if re.search(rf"\b{key}:\s*''", cfg):
        warnings.append(f"js/config.js: '{key}' is empty (UI hidden) — fill before go-live")
for m in re.finditer(r"^\s*(\w+):[^\n]*//\s*SAMPLE", cfg, re.M):
    warnings.append(f"js/config.js: '{m.group(1)}' is still a SAMPLE value — replace before go-live")
if re.search(r"cloudName:\s*''", cfg) and re.search(r"mode:\s*'cloudinary'", cfg):
    warnings.append(
        "js/config.js: visitor picture upload is not configured (imageUpload.cloudinary.cloudName/uploadPreset empty) — see docs/IMAGE-UPLOAD.md"
    )
for key in ("reviewsVerified", "credentialsVerified"):
    if re.search(rf"{key}:\s*false", cfg):
        warnings.append(f"js/config.js: {key}=false (sample reviews / credential badges hidden)")
if re.search(r"credentialsVerified:\s*true[^\n]*SAMPLE", cfg):
    warnings.append(
        "js/config.js: certificates are shown with SAMPLE images (assets/cert-*.jpg) — replace them"
    )
for k in re.findall(r"photo:\s*''", read("data/kazis.js")):
    warnings.append("data/kazis.js: a kazi has no photo configured (monogram shown)")
    break

for e in errors:
    print("ERROR  ", e)
for w in warnings:
    print("WARNING", w)
print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
sys.exit(1 if errors or (strict and warnings) else 0)
