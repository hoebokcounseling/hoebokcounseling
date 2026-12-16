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


def matches(item, words):
    text = item["title"] + " " + item["summary"]
    return any(w in text for w in words)


def main():
    from_dir = None
    if "--from-dir" in sys.argv:
        from_dir = sys.argv[sys.argv.index("--from-dir") + 1]

    cfg = load_json(ROOT / "config.json", {})
    articles = load_json(DATA, [])
    seen = {a["id"] for a in articles}
    today = dt.datetime.now(KST).date().isoformat()
    limit = int(cfg.get("per_category_per_day", 2))
    exclude = cfg.get("exclude_keywords", [])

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
        if need <= 0:
            print(f"{cat['name']}: 오늘 {done_today}건 이미 채움")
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
        print(f"{cat['name']}: {len(picked)}건 추가 (후보 {len(cands)}건)")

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
