"""뉴스와이어 RSS에서 분야별 보도자료를 가져와 data/articles.json에 쌓는다.

- 분야마다 하루(한국 시간) 최대 config.per_category_per_day 건만 추가한다.
- RSS가 주는 제목·요약·썸네일·원문 링크만 저장한다(본문 수정 없음).
- 피드 하나가 실패해도 나머지는 계속 진행한다.

테스트: python scripts/fetch.py --from-dir 폴더  (industry_1000.xml 같은 파일을 읽음)
"""
import datetime as dt
import email.utils
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
DATA = ROOT / "data" / "articles.json"


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def feed_bytes(url, from_dir):
    if from_dir:
        name = "_".join(url.rstrip("/").split("/")[-2:]) + ".xml"
        if url.rstrip("/").endswith("/all"):
            name = "all.xml"
        return (Path(from_dir) / name).read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (hoebok-news RSS reader)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean_text(raw):
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_feed(data):
    items = []
    root = ET.fromstring(data)
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        m = re.search(r"no=(\d+)", link)
        if not m:
            continue
        no = m.group(1)
        desc = it.findtext("description") or ""
        img = re.search(r'<img[^>]+src="([^"]+)"', desc)
        try:
            pub = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "")
            pub_iso = pub.astimezone(KST).isoformat(timespec="minutes")
        except (TypeError, ValueError):
            pub_iso = dt.datetime.now(KST).isoformat(timespec="minutes")
        items.append({
            "id": no,
            "title": clean_text(it.findtext("title")),
            "summary": clean_text(desc),
            "thumb": img.group(1) if img else "",
            "link": f"https://www.newswire.co.kr/newsRead.php?no={no}",
            "pub": pub_iso,
        })
    return items


BLOCK = re.compile(r"<\s*(br|/p|p|/div|div|/li|li|/figcaption|/h[1-6]|h[1-6]|/tr|/table)\b[^>]*>", re.I)


def abs_url(src):
    src = html.unescape(src.strip())
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("/"):
        return "https://www.newswire.co.kr" + src
    return src


def extract_body(raw):
    """보도자료 페이지 HTML에서 본문(문단·사진)만 꺼낸다. 내용은 고치지 않는다."""
    m = re.search(r"--\(\s*(?:<a[^>]*>\s*)?뉴스와이어\s*(?:</a>\s*)?\)--", raw)
    if not m:
        return None
    start = raw.rfind(">", 0, m.start()) + 1
    ends = [i for i in (raw.find(k, m.end()) for k in ("웹사이트:", "<h6", "연락처", "이 회사 보도자료")) if i > 0]
    end = min(ends) if ends else m.end() + 30000
    chunk = re.sub(r"(?is)<(script|style|button|svg)[^>]*>.*?</\1>", " ", raw[start:end])

    imgs = []

    def img_mark(mm):
        tag = mm.group(0)
        src = re.search(r'(?:data-src|data-original|src)\s*=\s*["\']([^"\']+)', tag)
        alt = re.search(r'alt\s*=\s*["\']([^"\']*)', tag)
        if not src or re.search(r"logo|icon|blank|spacer", src.group(1), re.I):
            return " "
        imgs.append((abs_url(src.group(1)), html.unescape(alt.group(1)).strip() if alt else ""))
        return f"\n\x00IMG{len(imgs) - 1}\x00\n"

    chunk = re.sub(r"<img\b[^>]*>", img_mark, chunk, flags=re.I)
    chunk = BLOCK.sub("\n", chunk)
    chunk = re.sub(r"<[^>]+>", "", chunk)
    chunk = html.unescape(chunk)

    body, last_alt = [], None
    for line in chunk.split("\n"):
        line = re.sub(r"[ \t ]+", " ", line).strip()
        if not line:
            continue
        mm = re.fullmatch(r"\x00IMG(\d+)\x00", line)
        if mm:
            src, alt = imgs[int(mm.group(1))]
            body.append({"t": "img", "src": src, "cap": alt})
            last_alt = alt
            continue
        if last_alt and line == last_alt:  # 사진 설명 줄은 캡션으로 이미 들어감
            last_alt = None
            continue
        last_alt = None
        body.append({"t": "p", "x": line})
    if not any(b["t"] == "p" for b in body):
        return None
    return body


def fetch_body(item, from_dir):
    try:
        if from_dir:
            raw = (Path(from_dir) / f"page_{item['id']}.html").read_text(encoding="utf-8")
        else:
            req = urllib.request.Request(item["link"], headers={"User-Agent": "Mozilla/5.0 (hoebok-news)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8", "replace")
        return extract_body(raw)
    except Exception as e:
        print(f"[경고] 본문을 가져오지 못함: {item['link']} ({e})")
        return None


def matches(item, words):
    text = item["title"] + " " + item["summary"]
    return any(w in text for w in words)


def main():
    from_dir = None
    if "--from-dir" in sys.argv:
        from_dir = sys.argv[sys.argv.index("--from-dir") + 1]

    cfg = load_json(ROOT / "config.json", {})
    articles = load_json(DATA, [])
    # 예전 분류(상담·교육 등) 기사를 새 분류로 옮기고, 맞는 곳이 없으면 뺀다
    legacy = cfg.get("legacy_categories", {})
    cat_ids = {c["id"] for c in cfg.get("categories", [])}
    for a in articles:
        a["cat"] = legacy.get(a["cat"], a["cat"])
    articles = [a for a in articles if a["cat"] in cat_ids]
    seen = {a["id"] for a in articles}
    now = dt.datetime.now(KST)
    today = now.date().isoformat()
    limit = int(cfg.get("per_category_per_day", 2))
    exclude = cfg.get("exclude_keywords", [])

    # 비율 안전장치: 최근 N일 직접 쓴 기사 수에 맞춰 자동 기사 수를 제한
    budget = None
    if cfg.get("ratio_guard", True):
        days = int(cfg.get("ratio_window_days", 7))
        r = float(cfg.get("min_own_ratio", 0.3))
        since = (now.date() - dt.timedelta(days=days - 1)).isoformat()
        own = 0
        for p in (ROOT / "content" / "articles").glob("*.md"):
            head = p.read_text(encoding="utf-8")[:2000]
            if re.search(r"^draft:\s*true", head, re.M):
                continue
            m = re.search(r"^date:\s*['\"]?(\d{4}-\d{2}-\d{2})", head, re.M)
            if (m.group(1) if m else p.name[:10]) >= since:
                own += 1
        auto_recent = sum(1 for a in articles if a.get("added", "") >= since)
        allowed = int(own * (1 - r) / r + 1e-9)
        budget = max(0, allowed - auto_recent)
        print(f"[안전장치] 최근 {days}일 직접 기사 {own}건 → 자동 기사 허용 {allowed}건, 이미 {auto_recent}건, 남은 {budget}건")

    cache = {}

    def get_feed(url):
        if url not in cache:
            try:
                cache[url] = parse_feed(feed_bytes(url, from_dir))
            except Exception as e:  # 네트워크·형식 오류는 건너뜀
                print(f"[경고] 피드를 읽지 못함: {url} ({e})")
                cache[url] = []
        return cache[url]

    added = []
    for cat in cfg.get("categories", []):
        done_today = sum(1 for a in articles if a["cat"] == cat["id"] and a.get("added") == today)
        need = limit - done_today
        if budget is not None:
            need = min(need, budget)
        if need <= 0:
            print(f"{cat['name']}: 추가 없음 (오늘 {done_today}건, 안전장치 남은 허용 {budget})")
            continue
        pool = {}
        for url in cat.get("feeds", []):
            for it in get_feed(url):
                pool.setdefault(it["id"], it)
        cands = [it for it in pool.values() if it["id"] not in seen]
        if exclude:
            cands = [it for it in cands if not matches(it, exclude)]
        if cat.get("keywords"):
            cands = [it for it in cands if matches(it, cat["keywords"])]
        cands.sort(key=lambda x: x["pub"], reverse=True)
        picked = cands[:need]
        for it in picked:
            it.update(cat=cat["id"], added=today)
            articles.append(it)
            seen.add(it["id"])
            added.append(it)
            if budget is not None:
                budget -= 1
        print(f"{cat['name']}: {len(picked)}건 추가 (후보 {len(cands)}건)")

    # 본문 채우기: 새 기사 + 아직 본문이 없는 기사(한 번에 최대 10건)
    tries = 0
    for a in articles:
        if a.get("body") or a.get("body_tries", 0) >= 3 or tries >= 10:
            continue
        tries += 1
        body = fetch_body(a, from_dir)
        if body:
            a["body"] = body
            a.pop("body_tries", None)
        else:
            a["body_tries"] = a.get("body_tries", 0) + 1
    print(f"본문 가져오기 시도 {tries}건")

    keep = int(cfg.get("keep_per_category", 300))
    trimmed = []
    for cat in cfg.get("categories", []):
        rows = sorted((a for a in articles if a["cat"] == cat["id"]), key=lambda x: x["pub"], reverse=True)
        trimmed.extend(rows[:keep])
    trimmed.sort(key=lambda x: x["pub"], reverse=True)

    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(trimmed, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"합계 {len(added)}건 추가, 저장 {len(trimmed)}건")


if __name__ == "__main__":
    main()
