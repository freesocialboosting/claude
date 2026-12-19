#!/usr/bin/env python3
"""Build the static site from README.md.

    CONTACT_EMAIL=you@example.com python3 build.py

If CONTACT_EMAIL is not set, the contact page contains the text YOUR_EMAIL_HERE instead.

Reads the website list in README.md and writes:
    index.html, about/index.html, contact/index.html, sitemap.xml, robots.txt, site.webmanifest

The contact address is not stored in the source. It is read from the CONTACT_EMAIL
environment variable at build time and written into contact/index.html only.

Everything (HTML, CSS, JS) is inlined per page so nothing is render-blocking.
Python standard library only.
"""
import datetime
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
SITE = "https://freesocialboosting.my.id"
NAME = "Free Social Boosting"
PLACEHOLDER = "YOUR_EMAIL_HERE"
EMAIL = os.environ.get("CONTACT_EMAIL", "").strip() or PLACEHOLDER
GA_ID = "G-42SNBGMGRK"
CLARITY_ID = "xvutzuhrhb"
TODAY = datetime.date.today()

# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
METRICS = [
    # id, column head, full title
    ("followers", "Followers", "Followers"),
    ("likes", "Likes", "Likes"),
    ("views", "Views", "Views"),
    ("comments", "Comments", "Comments"),
    ("shares", "Shares", "Shares"),
    ("other", "More", "Other services"),
]
METRIC_TITLE = {m[0]: m[2] for m in METRICS}

PLATFORM = {
    "instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube",
    "twitter/x": "X / Twitter", "x/twitter": "X / Twitter", "twitter": "X / Twitter", "x": "X / Twitter",
    "facebook": "Facebook", "telegram": "Telegram",
}


def classify(label):
    l = label.lower()
    if re.search(r"dislike|bot subscription|premium", l):
        return "other"
    if "comment" in l:
        return "likes" if "like" in l else "comments"
    if re.search(r"follower|\bfans?\b|subscriber|member", l):
        return "followers"
    if re.search(r"like|reaction|upvote", l):
        return "likes"
    if re.search(r"view|impression|reach|watch|stream|plays?\b", l):
        return "views"
    if re.search(r"share|retweet|repost", l):
        return "shares"
    return "other"


def canon(name):
    base = name.split(":")[0].strip()
    return PLATFORM.get(base.lower(), base)


def key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def safe_url(u):
    return u if u and re.match(r"https?://", u, re.I) else None


def host(u):
    h = urlparse(u).hostname or u
    return h[4:] if h.startswith("www.") else h


def parse(md):
    order, detail, site, plat = [], [], None, None
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        m = re.match(r"^#\s+(.*)$", line)
        if m:
            l = re.match(r"^(?:\d+\.\s*)?\[([^\]]+)\]\(([^)\s]+)\)", m.group(1))
            if l:
                site = {"name": l.group(1).strip(), "url": l.group(2), "platforms": []}
                detail.append(site)
            else:
                site = None
            plat = None
            continue
        if re.match(r"^##+\s", line):
            site = plat = None
            continue
        if site is None:
            n = re.match(r"^\s*\d+\.\s*\[([^\]]+)\]\(([^)\s]+)\)", line)
            if n:
                order.append({"name": n.group(1).strip(), "url": n.group(2)})
            continue
        b = re.match(r"^(\s*)[*-]\s+(.*)$", line)
        if not b:
            continue
        indent = len(b.group(1).replace("\t", "    "))
        body = b.group(2).strip()
        lk = re.match(r"^\[([^\]]+)\]\(([^)\s]+)\)", body)
        if indent < 4 and not lk:
            plat = {"name": body, "canon": canon(body), "services": []}
            site["platforms"].append(plat)
        else:
            if plat is None:
                plat = {"name": "Other", "canon": "Other", "services": []}
                site["platforms"].append(plat)
            label = (lk.group(1).strip() if lk else body)
            label = label[:1].upper() + label[1:]
            plat["services"].append({"type": label, "url": lk.group(2) if lk else None, "metric": classify(label)})

    by_key = {key(d["name"]): d for d in detail}
    used, sites = set(), []
    for o in order:
        d = by_key.get(key(o["name"]))
        if d:
            used.add(key(o["name"]))
        sites.append(d or {"name": o["name"], "url": o["url"], "platforms": []})
    sites += [d for d in detail if key(d["name"]) not in used]
    for i, s in enumerate(sites):
        s["id"] = i
        for p in s["platforms"]:
            p["label"] = p["name"] if ":" in p["name"] else p["canon"]
    return sites


def build_rows(sites):
    rows = {}
    for s in sites:
        for p in s["platforms"]:
            r = rows.setdefault(p["canon"], {"name": p["canon"], "key": key(p["canon"]),
                                              "cells": {m[0]: [] for m in METRICS}, "sites": set(), "total": 0})
            for sv in p["services"]:
                if not safe_url(sv["url"]):
                    continue
                r["cells"][sv["metric"]].append({"site": s, "label": sv["type"], "url": sv["url"]})
                r["sites"].add(s["id"])
                r["total"] += 1
    out = [r for r in rows.values() if r["total"]]
    out.sort(key=lambda r: (-len(r["sites"]), -r["total"], r["name"]))
    return out


def distinct(items):
    return len({i["site"]["id"] for i in items})


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def rel(u):
    return "noopener noreferrer nofollow" + (" sponsored" if re.search(r"[?&]aff=", u) else "")


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


EXT = ('<svg class="ext" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
       'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M7 17 17 7M8 7h9v9"/></svg>')
CHEV = ('<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg>')


def icon(d, fill=False):
    a = 'fill="currentColor"' if fill else 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    return f'<svg viewBox="0 0 24 24" {a} aria-hidden="true" focusable="false">{d}</svg>'


ICONS = {
    "followers": icon('<circle cx="12" cy="8" r="3.6"/><path d="M5 20c0-3.9 3.1-7 7-7s7 3.1 7 7"/>'),
    "likes": icon('<path d="M12 20.5s-7.5-4.6-7.5-10.3A4.2 4.2 0 0 1 12 7.6a4.2 4.2 0 0 1 7.5 2.6c0 5.7-7.5 10.3-7.5 10.3z"/>'),
    "views": icon('<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'),
    "comments": icon('<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.2-4.7A8 8 0 1 1 21 12z"/>'),
    "shares": icon('<path d="M22 3 11 14"/><path d="m22 3-7 18-4-7-7-4z"/>'),
    "other": icon('<circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/>', fill=True),
}


def result_rows(items, metric_id):
    title_key = key(METRIC_TITLE[metric_id]).rstrip("s")
    out = []
    for it in items:
        show = key(it["label"]).rstrip("s") != title_key
        aria = it["site"]["name"] + (f", {it['label']}" if show else "") + ", opens in a new tab"
        out.append(
            f'<li><a class="r-row" href="{esc(it["url"])}" target="_blank" rel="{rel(it["url"])}" aria-label="{esc(aria)}">'
            f'<span class="r-site">{esc(it["site"]["name"])}</span>'
            + (f'<span class="r-label">{esc(it["label"])}</span>' if show else "")
            + f"{EXT}</a></li>"
        )
    return "".join(out)


def results_html(row, metric_id):
    items = row["cells"][metric_id]
    n = distinct(items)
    return (f'<h2 class="r-title"><span>{esc(row["name"])}</span><span>{esc(METRIC_TITLE[metric_id])}</span></h2>'
            f'<p class="r-sub">{plural(n, "website offers", "websites offer")} this service.</p>'
            f'<ul class="r-list">{result_rows(items, metric_id)}</ul>')


# --------------------------------------------------------------------------
# CSS and JS (inlined into every page)
# --------------------------------------------------------------------------
def css(prefix):
    return """
@font-face{font-family:'Anton';font-style:normal;font-weight:400;font-display:swap;src:url(%(p)sfonts/anton-400.woff) format('woff')}
@font-face{font-family:'Fira Sans';font-style:normal;font-weight:400;font-display:swap;src:url(%(p)sfonts/fira-sans-400.woff) format('woff')}
@font-face{font-family:'Fira Sans';font-style:normal;font-weight:600;font-display:swap;src:url(%(p)sfonts/fira-sans-600.woff) format('woff')}
:root{--ground:#EEF0EC;--paper:#FFF;--ink:#181818;--muted:#565A54;--rule:#C6CAC2;--faint:#989D93;--hover:rgba(24,24,24,.07);--red:#D91C34;--focus:#2457E6;
--display:'Anton',Impact,'Haettenschweiler','Arial Narrow Bold',sans-serif;
--text:'Fira Sans',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;--label-col:clamp(92px,22vw,168px)}
@media (prefers-color-scheme:dark){:root{--ground:#131512;--paper:#1C1F1B;--ink:#ECEFE8;--muted:#A3A89F;--rule:#363A34;--faint:#596057;--hover:rgba(236,239,232,.09);--focus:#86A6FF}}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%%;scroll-behavior:smooth}
body{margin:0;background:var(--ground);color:var(--ink);font:400 1rem/1.55 var(--text);-webkit-font-smoothing:antialiased}
a{color:inherit}button{font:inherit;color:inherit}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.sr-only{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:12px;top:-60px;background:var(--ink);color:var(--ground);padding:10px 14px;z-index:10}.skip:focus{top:12px}
.wrap{max-width:1200px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.masthead{display:flex;flex-wrap:wrap;align-items:flex-end;gap:18px 48px;padding-top:clamp(28px,5vw,60px);padding-bottom:clamp(26px,4vw,44px)}
.wordmark{margin:0;font:400 clamp(3rem,8.2vw,6rem)/.94 var(--display)}
.tot{display:inline-grid;place-items:center;vertical-align:top;min-width:1.6em;height:1.6em;padding:.06em .32em 0;margin:.1em 0 0 .14em;border-radius:999px;background:var(--red);color:#fff;font-size:.32em;line-height:1}
.lede{flex:1 1 290px;max-width:42ch;margin:0;font-size:1.0625rem}
.finder{display:grid;gap:36px;padding-bottom:clamp(56px,8vw,96px)}
@media (min-width:960px){.finder{grid-template-columns:minmax(0,7fr) minmax(340px,5fr);gap:56px;align-items:start}}
.matrix{width:100%%;border-collapse:collapse;table-layout:fixed}
.matrix col.c-label{width:var(--label-col)}
.matrix thead th,.matrix thead td{padding:0 0 10px;border-bottom:3px solid var(--ink);vertical-align:bottom;font-weight:600}
.mh-in{display:grid;justify-items:center;gap:5px;font-size:.78rem;line-height:1.1}
.mh-in svg{width:22px;height:22px}
.matrix tbody tr{border-bottom:1px solid var(--rule)}
.matrix tbody tr.is-divide{border-top:3px solid var(--ink)}
.rh{padding:0 8px 0 0;text-align:left;white-space:nowrap;font:400 clamp(1.1rem,2.4vw,1.55rem)/1.05 var(--display);letter-spacing:.01em}
.matrix td{padding:0;text-align:center;height:56px}
.cell{display:grid;place-items:center;width:100%%;height:56px;padding:0;border:0;background:transparent;cursor:pointer}
.cell:hover{background:var(--hover)}
.cell[aria-pressed=true]{background:var(--ink)}
.nil{color:var(--faint);font-size:1.1rem;user-select:none}
.badge{display:inline-grid;place-items:center;min-width:32px;height:32px;padding:2px 6px 0;border-radius:999px;background:var(--red);color:#fff;font:400 1.05rem/1 var(--display);letter-spacing:.02em}
@media (prefers-reduced-motion:no-preference){.badge{animation:pop .5s cubic-bezier(.2,.9,.3,1.25) backwards;animation-delay:calc((var(--r) + var(--c))*38ms)}@keyframes pop{from{transform:scale(.4);opacity:0}}}
@media (max-width:520px){.mh-t{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}.mh-in svg{width:20px;height:20px}.matrix td,.cell{height:52px}.badge{min-width:28px;height:28px;font-size:.95rem;padding:2px 4px 0}}
.results{scroll-margin-top:16px;background:var(--paper);border-top:3px solid var(--ink);padding:20px clamp(16px,2.4vw,28px) 10px}
@media (min-width:960px){.results{position:sticky;top:20px;max-height:calc(100vh - 40px);overflow-y:auto}}
.r-title{margin:0 0 8px;font:400 clamp(2.5rem,4.4vw,3.5rem)/.98 var(--display)}
.r-title span{display:block}
.r-sub{margin:0 0 16px;color:var(--muted);font-size:.9375rem}
.r-list{list-style:none;margin:0;padding:0}
.r-row{display:flex;align-items:center;gap:12px;margin:0 -12px;padding:12px;border-top:1px solid var(--rule);text-decoration:none}
.r-site{flex:1;min-width:0;font:400 1.5rem/1.1 var(--display);letter-spacing:.01em;overflow-wrap:anywhere}
.r-label{color:var(--muted);font-size:.875rem;text-align:right}
.ext{flex:none;width:18px;height:18px}
.r-row:hover{background:var(--ink);color:var(--paper)}.r-row:hover .r-label{color:inherit;opacity:.8}
.sites{padding-bottom:clamp(56px,8vw,96px)}
.sites h2{margin:0 0 22px;font:400 clamp(2.4rem,5vw,3.75rem)/1 var(--display)}
.site-list{border-top:3px solid var(--ink)}
.site{border-bottom:1px solid var(--rule)}
.site>summary,.site>.s-head{display:flex;align-items:center;gap:16px;padding:16px 0;cursor:pointer;list-style:none}
.site>.s-head{cursor:default}
.site>summary::-webkit-details-marker{display:none}
.s-main{flex:1;min-width:0}
.s-name{display:block;font:400 1.9rem/1.08 var(--display);letter-spacing:.005em}
.s-plats{display:block;margin-top:2px;color:var(--muted);font-size:.9rem}
.s-count{color:var(--muted);font-size:.875rem;white-space:nowrap}
.chev{flex:none;width:20px;height:20px;transition:transform .2s ease}
.site[open] .chev{transform:rotate(180deg)}
.site>summary:hover .s-name{text-decoration:underline;text-decoration-thickness:2px;text-decoration-color:var(--red);text-underline-offset:5px}
@media (min-width:800px){.site>summary,.site>.s-head{display:grid;grid-template-columns:250px minmax(0,1fr) auto 20px;column-gap:28px}.site>.s-head>.link{grid-column:3/-1}.s-main{display:contents}.s-plats{margin-top:0}.s-body{padding-left:278px}}
.s-body{padding:0 0 20px}
.s-visit{display:inline-flex;align-items:center;gap:6px;margin-bottom:14px;font-weight:600}
.s-visit svg{width:16px;height:16px}
.s-groups{margin:0;display:grid;grid-template-columns:minmax(70px,max-content) 1fr;gap:4px 20px}
.s-groups dt{color:var(--muted);font-weight:600;font-size:.9rem;padding-top:6px}
.s-groups dd{margin:0;display:flex;flex-wrap:wrap;gap:0 16px}
.s-groups dd a{padding:5px 0}
.link{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px;text-decoration-color:color-mix(in srgb,currentColor 45%%,transparent)}
.link:hover{text-decoration-thickness:2px;text-decoration-color:var(--red)}
.plain{color:var(--muted)}
footer{border-top:3px solid var(--ink);padding:24px 0 56px;color:var(--muted);font-size:.875rem}
footer p{max-width:64ch;margin:0 0 8px}
.fnav{list-style:none;margin:0 0 16px;padding:0;display:flex;flex-wrap:wrap;gap:0 24px}
.fnav a{display:inline-block;padding:8px 0;color:var(--ink);font-weight:600}
.bar{padding-top:clamp(18px,3vw,32px)}
.brand{display:inline-block;padding:6px 0;font:400 1.6rem/1 var(--display);text-decoration:none}
.brand:hover{text-decoration:underline;text-decoration-thickness:2px;text-decoration-color:var(--red);text-underline-offset:5px}
.prose{padding-top:clamp(28px,5vw,56px);padding-bottom:clamp(56px,8vw,96px)}
.prose h1{margin:0 0 20px;font:400 clamp(3rem,8vw,5.5rem)/.96 var(--display)}
.prose h2{margin:44px 0 12px;padding-top:14px;border-top:3px solid var(--ink);font:400 clamp(1.7rem,3.4vw,2.2rem)/1.05 var(--display)}
.prose p,.prose li{max-width:64ch}
.prose p.lead{font-size:1.1875rem;max-width:52ch}
.prose ul{padding-left:1.2em}.prose li{margin:.35em 0}
.mail{display:inline-block;margin:4px 0 8px;font:400 clamp(1.5rem,5.4vw,3rem)/1.1 var(--display);overflow-wrap:anywhere;text-decoration:underline;text-decoration-thickness:3px;text-decoration-color:var(--red);text-underline-offset:6px}
.mail:hover{background:var(--ink);color:var(--ground)}
.prose .actions{display:flex;flex-wrap:wrap;gap:0 24px;margin:8px 0 0}
.prose .actions a{display:inline-block;padding:10px 0;font-weight:600}
""" % {"p": prefix}


JS_INDEX = r"""
(function(){
var D=JSON.parse(document.getElementById('d').textContent),T=D.t,E=D.e;
var res=document.getElementById('results'),st=document.getElementById('status'),sel=D.s;
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function k(s){return s.toLowerCase().replace(/[^a-z0-9]/g,'').replace(/s$/,'')}
function dn(a){var o={},n=0;a.forEach(function(i){if(!o[i[0]]){o[i[0]]=1;n++}});return n}
function pick(r,m,o){o=o||{};var row=D.r[r];if(!row||!row.c[m])return false;
var a=row.c[m],n=dn(a),tt=T[m];sel=r+'-'+m;
Array.prototype.forEach.call(document.querySelectorAll('.cell'),function(b){b.setAttribute('aria-pressed',b.getAttribute('data-r')===r&&b.getAttribute('data-m')===m?'true':'false')});
res.innerHTML='<h2 class="r-title"><span>'+esc(row.n)+'</span><span>'+esc(tt)+'</span></h2><p class="r-sub">'+n+(n===1?' website offers':' websites offer')+' this service.</p><ul class="r-list">'+a.map(function(i){var sh=k(i[1])!==k(tt);return '<li><a class="r-row" href="'+esc(i[2])+'" target="_blank" rel="'+(/[?&]aff=/.test(i[2])?'noopener noreferrer nofollow sponsored':'noopener noreferrer nofollow')+'" aria-label="'+esc(i[0]+(sh?', '+i[1]:'')+', opens in a new tab')+'"><span class="r-site">'+esc(i[0])+'</span>'+(sh?'<span class="r-label">'+esc(i[1])+'</span>':'')+E+'</a></li>'}).join('')+'</ul>';
res.scrollTop=0;st.textContent=row.n+' '+tt+': '+n+(n===1?' website.':' websites.');
if(o.hash!==false){try{history.replaceState(null,'','#'+sel)}catch(e){}}
if(o.scroll&&matchMedia('(max-width:959px)').matches){res.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'start'})}
return true}
document.getElementById('grid').addEventListener('click',function(e){var b=e.target.closest('.cell');if(b)pick(b.getAttribute('data-r'),b.getAttribute('data-m'),{scroll:true})});
function fromHash(){var h=location.hash.slice(1).split('-');return h.length===2?h:null}
var h=fromHash();if(h&&h.join('-')!==sel)pick(h[0],h[1],{hash:false});
addEventListener('hashchange',function(){var h=fromHash();if(h&&h.join('-')!==sel)pick(h[0],h[1],{hash:false})});
})();
"""

# Analytics are third-party scripts, so they load only after the first real interaction.
JS_COMMON = r"""
(function(){var d=0;function go(){if(d)return;d=1;
var s=document.createElement('script');s.async=1;s.src='https://www.googletagmanager.com/gtag/js?id=%(ga)s';document.head.appendChild(s);
window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','%(ga)s');
(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;t.src='https://www.clarity.ms/tag/'+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y)})(window,document,'clarity','script','%(cl)s')}
['pointerdown','keydown','touchstart','wheel'].forEach(function(e){addEventListener(e,go,{once:true,passive:true})})})();
""" % {"ga": GA_ID, "cl": CLARITY_ID}


# --------------------------------------------------------------------------
# Page shell
# --------------------------------------------------------------------------
def webp_size(path):
    b = path.read_bytes()
    if b[12:16] == b"VP8X":
        return (int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1)
    return None


def head(*, title, desc, path, prefix, jsonld):
    url = SITE + path
    size = webp_size(ROOT / "logo.webp")
    og_img = f'<meta property="og:image" content="{SITE}/logo.webp">'
    if size:
        og_img += f'<meta property="og:image:width" content="{size[0]}"><meta property="og:image:height" content="{size[1]}">'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#EEF0EC">
<link rel="canonical" href="{url}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
{og_img}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{SITE}/logo.webp">
<link rel="icon" href="{prefix}favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" href="{prefix}favicon-96x96.png" sizes="96x96">
<link rel="apple-touch-icon" sizes="180x180" href="{prefix}apple-touch-icon.png">
<link rel="manifest" href="{prefix}site.webmanifest">
<link rel="preload" href="{prefix}fonts/anton-400.woff" as="font" type="font/woff" crossorigin>
<link rel="preload" href="{prefix}fonts/fira-sans-400.woff" as="font" type="font/woff" crossorigin>
<style>{css(prefix)}</style>
<script type="application/ld+json">{json.dumps(jsonld, separators=(",", ":"))}</script>
</head>
"""


def footer(prefix):
    return f"""<footer>
<div class="wrap">
<nav aria-label="Footer"><ul class="fnav">
<li><a href="{prefix or './'}">Directory</a></li>
<li><a href="{prefix}about/">About</a></li>
<li><a href="{prefix}contact/">Contact</a></li>
<li><a href="{prefix}sitemap.xml">Sitemap</a></li>
</ul></nav>
<p>The websites listed here are run by third parties and are not affiliated with any social media platform. Some links are referral links. Never share your account password with any service.</p>
<p>&copy; {TODAY.year} {NAME}</p>
</div>
</footer>
<script>{JS_COMMON}</script>
"""


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def page_index(sites, rows):
    n_sites = len(sites)
    n_services = sum(r["total"] for r in rows)
    first = rows[0]
    first_metric = next(m[0] for m in METRICS if distinct(first["cells"][m[0]]))
    sel = f'{first["key"]}-{first_metric}'

    # Matrix
    thead = '<tr><td><span class="sr-only">Platform</span></td>' + "".join(
        f'<th scope="col" title="{esc(t)}"><span class="mh-in">{ICONS[i]}<span class="mh-t">{esc(h)}</span></span></th>'
        for i, h, t in METRICS) + "</tr>"
    body = []
    for ri, r in enumerate(rows):
        divide = ri > 0 and len(r["sites"]) < 3 <= len(rows[ri - 1]["sites"])
        cells = []
        for ci, (mid, _, title) in enumerate(METRICS):
            n = distinct(r["cells"][mid])
            if not n:
                cells.append('<td><span class="nil"><span aria-hidden="true">&ndash;</span><span class="sr-only">None</span></span></td>')
                continue
            pressed = "true" if f'{r["key"]}-{mid}' == sel else "false"
            cells.append(
                f'<td><button type="button" class="cell" data-r="{r["key"]}" data-m="{mid}" aria-pressed="{pressed}" '
                f'aria-label="{esc(r["name"])}, {esc(title)}: {plural(n, "website", "websites")}">'
                f'<span class="badge" style="--r:{ri};--c:{ci}">{n}</span></button></td>')
        body.append(f'<tr{" class=is-divide" if divide else ""}><th scope="row" class="rh">{esc(r["name"])}</th>{"".join(cells)}</tr>')
    matrix = ('<table class="matrix" id="grid"><caption class="sr-only">Number of websites for each platform and type of service</caption>'
              '<colgroup><col class="c-label">' + "<col>" * len(METRICS) + f"</colgroup><thead>{thead}</thead><tbody>{''.join(body)}</tbody></table>")

    # Site index
    items = []
    for s in sites:
        u = safe_url(s["url"])
        if not s["platforms"]:
            items.append(
                f'<div class="site"><div class="s-head"><div class="s-main"><span class="s-name">{esc(s["name"])}</span>'
                f'<span class="s-plats">Service list not available yet</span></div>'
                + (f'<a class="link" href="{esc(u)}" target="_blank" rel="{rel(u)}" aria-label="Open {esc(s["name"])}, opens in a new tab">Open {esc(host(u))}</a>' if u else "")
                + "</div></div>")
            continue
        names, count = [], 0
        for p in s["platforms"]:
            if p["canon"] not in names:
                names.append(p["canon"])
            count += len(p["services"])
        groups = "".join(
            f'<dt>{esc(p["label"])}</dt><dd>' + "".join(
                (f'<a class="link" href="{esc(sv["url"])}" target="_blank" rel="{rel(sv["url"])}">{esc(sv["type"])}</a>'
                 if safe_url(sv["url"]) else f'<span class="plain">{esc(sv["type"])}</span>')
                for sv in p["services"]) + "</dd>"
            for p in s["platforms"])
        visit = (f'<a class="link s-visit" href="{esc(u)}" target="_blank" rel="{rel(u)}">{esc(host(u))}{EXT}</a>' if u else "")
        items.append(
            f'<details class="site"><summary><span class="s-main"><span class="s-name">{esc(s["name"])}</span>'
            f'<span class="s-plats">{esc(", ".join(names))}</span></span>'
            f'<span class="s-count">{plural(count, "service", "services")}</span>{CHEV}</summary>'
            f'<div class="s-body">{visit}<dl class="s-groups">{groups}</dl></div></details>')

    data = {
        "t": METRIC_TITLE,
        "e": EXT,
        "s": sel,
        "r": {r["key"]: {"n": r["name"], "c": {
            m[0]: [[it["site"]["name"], it["label"], it["url"]] for it in r["cells"][m[0]]]
            for m in METRICS if r["cells"][m[0]]}} for r in rows},
    }
    data_json = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

    desc = ("Discover various platforms providing free social media engagement tools. "
            "Increase your followers, likes, and views across multiple social networks effortlessly.")
    lede = (f"A directory of websites that offer free followers, likes and views for social media: "
            f"{n_sites} websites and {n_services} services. Pick a box in the table. "
            f"The red number shows how many websites offer it.")
    h = head(title="Free Social Boosting Platforms | Grow Your Online Presence", desc=desc, path="/", prefix="",
             jsonld={"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": SITE + "/", "inLanguage": "en"})
    return h + f"""<body>
<a class="skip" href="#grid">Skip to the table</a>
<header class="masthead wrap">
<h1 class="wordmark">{NAME}<span class="tot" aria-hidden="true">{n_services}</span></h1>
<p class="lede">{esc(lede)}</p>
</header>
<main class="wrap">
<section class="finder" aria-label="Find a service by platform and type">
<div>{matrix}</div>
<section class="results" id="results" aria-label="Websites for the selected service">{results_html(first, first_metric)}</section>
</section>
<section class="sites" aria-labelledby="sitesH">
<h2 id="sitesH">All websites</h2>
<div class="site-list">{"".join(items)}</div>
</section>
</main>
{footer("")}<p class="sr-only" id="status" role="status"></p>
<script type="application/json" id="d">{data_json}</script>
<script>{JS_INDEX}</script>
</body>
</html>
"""


def prose_page(*, title, desc, path, body, jsonld_type):
    prefix = "../"
    h = head(title=title, desc=desc, path=path, prefix=prefix,
             jsonld={"@context": "https://schema.org", "@type": jsonld_type, "name": title, "url": SITE + path,
                     "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": NAME, "url": SITE + "/"}})
    return h + f"""<body>
<header class="wrap bar"><a class="brand" href="../">{NAME}</a></header>
<main class="wrap prose">
{body}
</main>
{footer(prefix)}</body>
</html>
"""


ABOUT = f"""<h1>About</h1>
<p class="lead">{NAME} is an independent directory of third-party websites that offer free social media engagement, such as followers, likes, views and comments. We keep the links in one place and group them by platform and type, so you can see at a glance which website offers what.</p>

<h2>How the list works</h2>
<p>Every website is listed with the platforms and services it offers. The table on the <a class="link" href="../">home page</a> counts how many websites offer each combination, for example Instagram followers or TikTok views. Pick a box to see those websites and open the exact service page. The complete list for each website is under <em>All websites</em>.</p>

<h2>What we do not do</h2>
<p>We do not run any of these services and we have no control over them. We cannot promise that a free service is still available, that it works, or that it will deliver. Listing a website is not an endorsement.</p>

<h2>Before you use one</h2>
<ul>
<li>Never give anyone your account password. A service that asks for it is not one to use.</li>
<li>Most platforms, including Instagram, TikTok and YouTube, do not allow artificial engagement in their terms. Using these services can reduce your reach or put your account at risk.</li>
<li>Free offers are usually limited and often lead to paid plans. Read each website's own terms and privacy policy first.</li>
</ul>

<h2>Referral links</h2>
<p>A few links contain a referral code. If you sign up through one, the owner of this directory may receive a commission or credit. Those links are marked as sponsored.</p>

<h2>Suggest a website or report a problem</h2>
<p>Know a website that should be listed, or found a link that no longer works? <a class="link" href="../contact/">Get in touch</a>.</p>
<p class="plain">Last updated {TODAY.strftime("%B")} {TODAY.day}, {TODAY.year}.</p>"""


def contact_body():
    subj = lambda s: f"mailto:{EMAIL}?subject={s}"
    return f"""<h1>Contact</h1>
<p class="lead">The quickest way to reach us is email.</p>
<p><a class="mail" href="mailto:{EMAIL}">{EMAIL}</a></p>

<h2>What to write to us about</h2>
<ul>
<li>Suggest a website for the list. Include its address and the services it offers.</li>
<li>Report a link that is broken, has moved, or no longer offers a free service.</li>
<li>Ask for a listing to be changed or removed. Please say which website it is and write from an address on that website's domain if you can.</li>
</ul>
<div class="actions">
<a class="link" href="{subj('Suggest%20a%20website')}">Suggest a website</a>
<a class="link" href="{subj('Broken%20link')}">Report a broken link</a>
<a class="link" href="{subj('Change%20or%20remove%20a%20listing')}">Change or remove a listing</a>
</div>

<h2>Please note</h2>
<p>We list third-party websites and cannot help with problems on them, such as an order that did not arrive. Contact the website directly for that. We will never ask for your password.</p>"""


def sitemap():
    pages = [("/", "1.0"), ("/about/", "0.5"), ("/contact/", "0.5")]
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{TODAY.isoformat()}</lastmod><priority>{pr}</priority></url>\n" for p, pr in pages)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")


def main():
    if EMAIL == PLACEHOLDER:
        print("warning: CONTACT_EMAIL not set, contact/index.html contains the text " + PLACEHOLDER)

    sites = parse((ROOT / "README.md").read_text(encoding="utf-8"))
    rows = build_rows(sites)
    assert rows, "README.md has no recognisable services"

    (ROOT / "index.html").write_text(page_index(sites, rows), encoding="utf-8")
    for name, title, desc, body, kind in [
        ("about", "About | Free Social Boosting",
         "What Free Social Boosting is, how the directory works, and what to know before using any of the listed websites.",
         ABOUT, "AboutPage"),
        ("contact", "Contact | Free Social Boosting",
         "Contact Free Social Boosting by email to suggest a website, report a broken link, or ask for a listing to be changed or removed.",
         contact_body(), "ContactPage"),
    ]:
        (ROOT / name).mkdir(exist_ok=True)
        (ROOT / name / "index.html").write_text(
            prose_page(title=title, desc=desc, path=f"/{name}/", body=body, jsonld_type=kind), encoding="utf-8")

    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")

    manifest = {
        "name": NAME, "short_name": "Social Boosting", "start_url": "./", "display": "standalone",
        "theme_color": "#EEF0EC", "background_color": "#EEF0EC",
        "icons": [
            {"src": "web-app-manifest-192x192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
            {"src": "web-app-manifest-512x512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    (ROOT / "site.webmanifest").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    n_services = sum(r["total"] for r in rows)
    print(f"built: {len(sites)} websites, {n_services} services, {len(rows)} platforms")


if __name__ == "__main__":
    main()
