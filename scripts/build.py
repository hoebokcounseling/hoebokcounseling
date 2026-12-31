"""data/articles.json(자동 수집) + content/(직접 쓴 기사·교육원 소식)를 읽어 site/에 홈페이지를 만든다."""
import datetime as dt
import json
import re
import shutil
from html import escape as e
from pathlib import Path
from zoneinfo import ZoneInfo

import markdown
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
KST = ZoneInfo("Asia/Seoul")
DAYS = "월화수목금토일"

cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
info = json.loads((ROOT / "content" / "info.json").read_text(encoding="utf-8"))
CATS = {c["id"]: c for c in cfg["categories"]}
CAT_BY_NAME = {c["name"]: c["id"] for c in cfg["categories"]}
NAME = cfg["site_name"]
NOTICE = cfg.get("notice_name", "교육원 소식")
BYLINE = cfg.get("own_byline", NAME)
LEGACY = cfg.get("legacy_categories", {})

ILLUST = """<svg viewBox="0 0 640 360" aria-hidden="true"><rect width="640" height="360" fill="#dcebe8"/><rect x="380" y="40" width="200" height="170" rx="6" fill="#fff" stroke="#0e4d4a" stroke-width="8"/><line x1="480" y1="40" x2="480" y2="210" stroke="#0e4d4a" stroke-width="6"/><circle cx="440" cy="110" r="26" fill="#ffd9cf"/><rect y="270" width="640" height="90" fill="#0e4d4a"/><rect x="70" y="170" width="120" height="70" rx="18" fill="#ff6b4a"/><rect x="60" y="225" width="140" height="45" rx="12" fill="#e5583a"/><rect x="290" y="170" width="120" height="70" rx="18" fill="#5fb8b0"/><rect x="280" y="225" width="140" height="45" rx="12" fill="#4aa39b"/><rect x="222" y="238" width="36" height="32" rx="4" fill="#fff"/><rect x="520" y="230" width="44" height="40" rx="6" fill="#c9824f"/><path d="M542 230c-30-30-20-70 0-80 20 10 30 50 0 80z" fill="#2f7d5b"/></svg>"""


# ---------- 마크다운 읽기 ----------
def read_md(folder):
    rows = []
    for p in sorted((ROOT / "content" / folder).glob("*.md")):
        text = p.read_text(encoding="utf-8")
        meta, body = {}, text
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
        if m:
            meta = yaml.safe_load(m.group(1)) or {}
            body = m.group(2)
        if meta.get("draft"):
            continue
        rows.append((p, meta, body))
    return rows


def slug_of(p):
    return re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", p.stem).strip("-")


# ---------- 기사 모으기 (자동 + 직접) ----------
items = []
try:
    auto = json.loads((ROOT / "data" / "articles.json").read_text(encoding="utf-8"))
except (FileNotFoundError, json.JSONDecodeError):
    auto = []
for a in auto:
    cat = LEGACY.get(a["cat"], a["cat"])
    if cat not in CATS:
        continue
    items.append({
        "kind": "auto", "cat": cat, "title": a["title"], "summary": a["summary"], "pub": a["pub"],
        "thumb": a.get("thumb", ""), "url": f"/a/{a['id']}.html", "id": a["id"],
        "body": a.get("body"), "link": a["link"],
    })

for p, meta, body in read_md("articles"):
    cat = CAT_BY_NAME.get(str(meta.get("category", "")), meta.get("category"))
    if cat not in CATS:
        cat = cfg["categories"][0]["id"]
    date = str(meta.get("date") or p.stem[:10])[:16]
    pub = date if "T" in date or len(date) > 10 else date + "T09:00"
    html = markdown.markdown(body, extensions=["extra", "nl2br"])
    summary = str(meta.get("summary") or re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()[:150])
    items.append({
        "kind": "own", "cat": cat, "title": str(meta.get("title") or p.stem), "summary": summary, "pub": pub,
        "thumb": str(meta.get("image") or ""), "url": f"/n/{slug_of(p)}.html", "slug": slug_of(p),
        "html": html, "source_name": str(meta.get("source_name") or ""), "source_url": str(meta.get("source_url") or ""),
        "license": str(meta.get("license") or ""), "image_caption": str(meta.get("image_caption") or ""),
    })
items.sort(key=lambda x: x["pub"], reverse=True)

notices = []
for p, meta, body in read_md("notices"):
    notices.append({
        "slug": slug_of(p), "title": str(meta.get("title") or p.stem), "date": str(meta.get("date") or p.stem[:10])[:10],
        "kind": str(meta.get("category") or NOTICE), "summary": str(meta.get("summary") or ""),
        "image": str(meta.get("image") or ""), "html": markdown.markdown(body, extensions=["extra", "nl2br"]),
    })
notices.sort(key=lambda r: r["date"], reverse=True)


# ---------- 공통 ----------
def short_date(iso):
    return iso[5:10].replace("-", ".") if iso else ""


def cut(text, n):
    return text if len(text) <= n else text[:n].rstrip() + "…"


def page(title, body, active="", desc=""):
    now = dt.datetime.now(KST)
    today = f"{now.year}년 {now.month}월 {now.day}일 {DAYS[now.weekday()]}요일"
    nav = [("", "전체", "/")] + [(c["id"], c["name"], f"/{c['id']}/") for c in cfg["categories"]] + [("notice", NOTICE, "/notice/")]
    nav_html = "".join(f'<a href="{u}"{" class=on" if k == active else ""}>{e(n)}</a>' for k, n, u in nav)
    labels = [("제호", NAME), ("등록번호", info.get("registration_no")), ("등록일", info.get("registered_on")),
              ("발행일", info.get("first_issued_on")), ("발행인", info.get("publisher")), ("편집인", info.get("editor")),
              ("발행소", info.get("address")), ("전화", info.get("phone")),
              ("청소년보호책임자", info.get("youth_officer")), ("기사제보", info.get("email"))]
    foot = "".join(f"<div><dt>{k}</dt><dd>{e(v or '(등록 후 기재)')}</dd></div>" for k, v in labels)
    full_title = f"{title} | {NAME}" if title != NAME else NAME
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title><meta name="description" content="{e(desc or cfg.get('tagline', ''))}">
<meta property="og:title" content="{e(full_title)}"><meta property="og:site_name" content="{e(NAME)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@600;800&family=Noto+Sans+KR:wght@400;500;700&display=swap">
<link rel="stylesheet" href="/style.css"></head><body>
<div class="top"><div class="w"><span>{today}</span><span>상담·교육 전문 인터넷신문</span></div></div>
<header class="mast"><a class="logo" href="/">{e(NAME)}</a><p>{e(cfg.get('tagline', ''))}</p></header>
<nav><div class="w">{nav_html}</div></nav>
{body}
<footer><div class="w"><strong>{e(NAME)}</strong><dl>{foot}</dl>
<span>보도자료의 저작권은 각 제공처에 있으며 원문 링크를 함께 표시합니다. 그 밖의 기사와 {e(NOTICE)}의 저작권은 {e(NAME)}에 있습니다.</span></div></footer>
</body></html>"""


def write(rel, html):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")


def thumb_img(src, cls=""):
    if not src:
        return ""
    if "/thumb/" in src:  # 뉴스와이어 80px 썸네일 대신 640px 사용, 실패하면 원래 썸네일
        hi = src.replace("/thumb/", "/thumb_640/")
        return (f'<img src="{e(hi)}" alt="" loading="lazy" referrerpolicy="no-referrer" '
                f'onerror="if(!this.dataset.f){{this.dataset.f=1;this.src=\'{e(src)}\'}}else{{this.remove()}}"'
                f'{f" class={cls}" if cls else ""}>')
    return f'<img src="{e(src)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"{f" class={cls}" if cls else ""}>'


# ---------- 첫 화면 ----------
def build_home():
    lead = next((x for x in items if x["thumb"]), items[0] if items else None)
    if lead:
        big = lead["thumb"]
        if lead["kind"] == "auto":
            body_imgs = [b.get("src") for b in (lead.get("body") or []) if b.get("t") == "img" and b.get("src")]
            big = body_imgs[0] if body_imgs else lead["thumb"].replace("/thumb/", "/thumb_640/")
        img = ""
        if big:
            img = (f'<img src="{e(big)}" alt="" referrerpolicy="no-referrer" '
                   f'onerror="if(!this.dataset.f){{this.dataset.f=1;this.src=\'{e(lead["thumb"])}\'}}else{{this.remove()}}">')
        lead_html = f"""<article><figure class="pic">{ILLUST}{img}</figure>
<p class="tag" style="margin:14px 0 0">{e(CATS[lead['cat']]['name'])}</p>
<h2><a href="{lead['url']}">{e(lead['title'])}</a></h2>
<p class="sum">{e(cut(lead['summary'], 160))}</p>
<p class="note">{short_date(lead['pub'])}</p></article>"""
    else:
        lead_html = f'<article><figure class="pic">{ILLUST}</figure><h2 style="margin-top:16px">곧 소식을 전해 드립니다</h2></article>'

    mixed = [(x["pub"], CATS[x["cat"]]["name"], x["title"], x["url"]) for x in items[:8]]
    mixed += [(n["date"], NOTICE, n["title"], f"/notice/{n['slug']}.html") for n in notices[:3]]
    mixed.sort(key=lambda x: x[0], reverse=True)
    latest = "".join(f'<li><a href="{u}"><span class="tag">{e(c)}</span><b>{e(t)}</b></a></li>' for _, c, t, u in mixed[:5])

    n = int(cfg.get("home_per_category", 6))
    secs = ""
    for c in cfg["categories"]:
        rows = [x for x in items if x["cat"] == c["id"]][:n]
        lis = "".join(f'<li><a href="{x["url"]}"><b>{e(x["title"])}</b></a><small>{short_date(x["pub"])}</small></li>' for x in rows)
        secs += f'<div class="sec"><h3>{e(c["name"])}<a href="/{c["id"]}/">더보기</a></h3><ul>{lis or "<li class=empty>준비 중입니다.</li>"}</ul></div>'

    cards = "".join(f'<a class="card" href="/notice/{x["slug"]}.html"><span>{e(x["kind"])}</span><b>{e(x["title"])}</b><small>{e(cut(x["summary"], 40) or x["date"])}</small></a>' for x in notices[:3])
    if not cards:
        cards = '<div class="card"><b>준비 중입니다</b><small>곧 강좌 소식을 전해 드립니다.</small></div>'

    body = f"""<section class="lead w">{lead_html}<aside class="latest"><h3>최신 기사</h3><ol>{latest}</ol></aside></section>
<p class="auto w">분야별 소식은 매일 업데이트됩니다.</p>
<section class="secs w">{secs}</section>
<section class="people"><div class="w"><div><h2>{e(NOTICE)}</h2><p>{e(cfg.get('notice_intro', ''))}</p><a class="more" href="/notice/">전체 보기 →</a></div>
<div class="cards">{cards}</div></div></section>"""
    write("index.html", page(NAME, body, ""))


# ---------- 분야별 목록 ----------
def list_item(x):
    th = f'<div class="th">{thumb_img(x["thumb"])}</div>' if x["thumb"] else ""
    return (f'<li class="{"" if th else "nothumb"}">{th}<div><a href="{x["url"]}"><b>{e(x["title"])}</b></a>'
            f'<p>{e(cut(x["summary"], 110))}</p><span class="note">{short_date(x["pub"])}</span></div></li>')


def build_categories():
    per = int(cfg.get("list_per_page", 60))
    for c in cfg["categories"]:
        rows = [x for x in items if x["cat"] == c["id"]][:per]
        lis = "".join(list_item(x) for x in rows) or '<li class="nothumb empty">준비 중입니다.</li>'
        write(f"{c['id']}/index.html", page(c["name"], f'<section class="page w"><h1>{e(c["name"])}</h1><ul class="list">{lis}</ul></section>', c["id"]))


# ---------- 기사 페이지 ----------
def related(x):
    rel = [y for y in items if y["cat"] == x["cat"] and y["url"] != x["url"]][:5]
    lis = "".join(f'<li class="nothumb"><div><a href="{y["url"]}"><b>{e(y["title"])}</b></a></div></li>' for y in rel)
    return f'<section class="rel"><h2>{e(CATS[x["cat"]]["name"])} 다른 기사</h2><ul class="list">{lis}</ul></section>' if lis else ""


def build_articles():
    for x in items:
        c = CATS[x["cat"]]
        when = f"{x['pub'][:10].replace('-', '.')} {x['pub'][11:16]}".strip()
        if x["kind"] == "auto":
            if x.get("body"):
                content = "".join(
                    f'<figure><img src="{e(b["src"])}" alt="{e(b.get("cap", ""))}" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.remove()">'
                    + (f'<figcaption>{e(b["cap"])}</figcaption>' if b.get("cap") else "") + "</figure>"
                    if b["t"] == "img" else f"<p>{e(b['x'])}</p>"
                    for b in x["body"])
            else:
                content = f"{thumb_img(x['thumb'], 'thumb')}<p>{e(x['summary'])}</p>"
            meta, src = when, f'<p class="srcline">출처: <a href="{e(x["link"])}" target="_blank" rel="noopener">보도자료 원문</a></p>'
            rel_path = f"a/{x['id']}.html"
        else:
            img = f'<img src="{e(x["thumb"])}" alt="{e(x["image_caption"])}">' if x["thumb"] else ""
            if img and x["image_caption"]:
                img = f'<figure>{img}<figcaption>{e(x["image_caption"])}</figcaption></figure>'
            content = img + x["html"]
            meta = f"{when} · {e(BYLINE)}"
            src = ""
            if x["source_name"]:
                name = f'<a href="{e(x["source_url"])}" target="_blank" rel="noopener">{e(x["source_name"])}</a>' if x["source_url"] else e(x["source_name"])
                src = f'<p class="srcline">참고: {name}{" (" + e(x["license"]) + ")" if x["license"] else ""}</p>'
            rel_path = f"n/{x['slug']}.html"
        body = f"""<article class="art"><a class="tag" href="/{c['id']}/">{e(c['name'])}</a>
<h1>{e(x['title'])}</h1><div class="meta">{meta}</div>
<div class="body">{content}</div>{src}{related(x)}</article>"""
        write(rel_path, page(x["title"], body, x["cat"], cut(x["summary"], 120)))


# ---------- 교육원 소식 ----------
def build_notices():
    lis = "".join(
        f'<li class="{"" if n["image"] else "nothumb"}">'
        + (f'<div class="th">{thumb_img(n["image"])}</div>' if n["image"] else "")
        + f'<div><span class="tag">{e(n["kind"])}</span><a href="/notice/{n["slug"]}.html"><b>{e(n["title"])}</b></a>'
          f'<p>{e(n["summary"])}</p><span class="note">{n["date"].replace("-", ".")}</span></div></li>'
        for n in notices) or '<li class="nothumb empty">준비 중입니다.</li>'
    write("notice/index.html", page(NOTICE, f'<section class="page w"><h1>{e(NOTICE)}</h1><p class="note">{e(cfg.get("notice_intro", ""))}</p><ul class="list">{lis}</ul></section>', "notice"))
    for n in notices:
        img = f'<img src="{e(n["image"])}" alt="">' if n["image"] else ""
        body = f"""<article class="art"><a class="tag" href="/notice/">{e(NOTICE)} · {e(n['kind'])}</a>
<h1>{e(n['title'])}</h1><div class="meta">{n['date'].replace('-', '.')} · {e(NAME)}</div>
<div class="body">{img}{n['html']}</div></article>"""
        write(f"notice/{n['slug']}.html", page(n["title"], body, "notice", n["summary"]))


# ---------- 기타 ----------
def build_extra():
    base = cfg.get("site_url", "").rstrip("/")
    urls = ["/", "/notice/"] + [f"/{c['id']}/" for c in cfg["categories"]]
    urls += [x["url"] for x in items] + [f"/notice/{n['slug']}.html" for n in notices]
    sm = "".join(f"<url><loc>{e(base + u)}</loc></url>" for u in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    write("404.html", page("페이지를 찾을 수 없습니다", '<section class="page w"><h1>페이지를 찾을 수 없습니다</h1><p><a class="btn" href="/">첫 화면으로</a></p></section>'))


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT, dirs_exist_ok=True)
    build_home()
    build_categories()
    build_articles()
    build_notices()
    build_extra()
    own = sum(1 for x in items if x["kind"] == "own")
    print(f"완료: 자동 {len(items) - own}건, 직접 {own}건, {NOTICE} {len(notices)}건 → site/")


if __name__ == "__main__":
    main()
