#!/usr/bin/env python3
"""YazarTakip - takip edilen yazarların yeni yazılarını toplar.

sources.json'daki her kaynağa bakar, yeni yazıları data.json'a ekler ve
NTFY_TOPIC ortam değişkeni tanımlıysa telefona bildirim gönderir.

Kullanım:
    python fetch.py                 # normal çalıştırma (GitHub Actions bunu yapar)
    python fetch.py --test <url>    # bir sayfada hangi yazıların bulunduğunu göster
"""
import datetime as dt
import json
import os
import re
import sys
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCES_FILE = os.path.join(ROOT, "sources.json")
DATA_FILE = os.path.join(ROOT, "data.json")
MAX_ITEMS = 300           # data.json'da tutulacak en fazla yazı
MAX_DETAIL_FETCH = 15     # bir çalıştırmada ayrıntısı çekilecek en fazla yeni yazı
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 YazarTakip/1.0")

session = requests.Session()
session.headers.update({"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8"})


def now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def get(url):
    r = session.get(url, timeout=25)
    r.raise_for_status()
    return r


def clean_url(u):
    """Takip parametrelerini ve #'yı at, aynı yazı iki kez sayılmasın."""
    p = urlparse(u)
    query = "&".join(q for q in p.query.split("&") if q and not q.lower().startswith(("utm_", "fbclid", "gclid")))
    return p._replace(fragment="", query=query).geturl()


# ---------------------------------------------------------------- RSS
def parse_feed(text_or_url):
    feed = feedparser.parse(text_or_url)
    items = []
    for e in feed.entries:
        link = e.get("link")
        if not link:
            continue
        published = None
        for key in ("published_parsed", "updated_parsed"):
            if e.get(key):
                published = dt.datetime(*e[key][:6], tzinfo=dt.timezone.utc).isoformat()
                break
        summary = BeautifulSoup(e.get("summary", ""), "html.parser").get_text(" ", strip=True)
        items.append({
            "title": e.get("title", "").strip() or link,
            "url": clean_url(link),
            "published": published,
            "excerpt": summary[:280],
        })
    return items


# ---------------------------------------------------------------- HTML yazar sayfası
NAV_WORDS = {"anasayfa", "yazarlar", "iletişim", "künye", "reklam", "gizlilik",
             "son dakika", "tümü", "devamını oku", "daha fazla"}


def author_slug(page_url):
    last = urlparse(page_url).path.rstrip("/").split("/")[-1]
    return re.sub(r"[-_]?\d+$", "", last).lower()


def find_rss_link(html, base):
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.find_all("link", rel=lambda v: v and "alternate" in v):
        t = (link.get("type") or "").lower()
        if "rss" in t or "atom" in t:
            return urljoin(base, link.get("href"))
    return None


def parse_author_page(html, page_url, match=None):
    soup = BeautifulSoup(html, "html.parser")
    host = urlparse(page_url).netloc.replace("www.", "")
    page_clean = clean_url(page_url).rstrip("/")
    seen, cands = set(), []
    for a in soup.find_all("a", href=True):
        url = clean_url(urljoin(page_url, a["href"]))
        p = urlparse(url)
        if p.scheme not in ("http", "https") or p.netloc.replace("www.", "") != host:
            continue
        if url.rstrip("/") == page_clean:
            continue
        title = a.get_text(" ", strip=True) or a.get("title", "").strip()
        if len(title) < 12 or title.lower() in NAV_WORDS:
            continue
        if url in seen:
            # aynı bağlantı tekrar geldiyse daha uzun başlığı tut
            for c in cands:
                if c["url"] == url and len(title) > len(c["title"]):
                    c["title"] = title
            continue
        seen.add(url)
        cands.append({"title": title, "url": url, "published": None, "excerpt": ""})

    if match:
        rx = re.compile(match, re.I)
        return [c for c in cands if rx.search(c["url"])]
    slug = author_slug(page_url)
    by_slug = [c for c in cands if slug and slug in c["url"].lower()]
    if by_slug:
        return by_slug
    # Yedek: yazı adresine benzeyen (uzun, tireli) bağlantılar
    return [c for c in cands if urlparse(c["url"]).path.rstrip("/").split("/")[-1].count("-") >= 3]


def article_details(url):
    """Yeni yazının tarihini ve sitenin kendi verdiği kısa açıklamasını al."""
    try:
        soup = BeautifulSoup(get(url).text, "html.parser")
    except Exception:
        return {}
    out = {}
    for prop in ("article:published_time", "og:published_time", "datePublished"):
        m = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop}) \
            or soup.find("meta", attrs={"itemprop": prop})
        if m and m.get("content"):
            out["published"] = m["content"]
            break
    m = soup.find("meta", attrs={"property": "og:description"}) or soup.find("meta", attrs={"name": "description"})
    if m and m.get("content"):
        out["excerpt"] = m["content"].strip()[:280]
    return out


# ---------------------------------------------------------------- kaynak okuma
def read_source(src):
    url, typ = src["url"], src.get("type", "auto")
    if typ == "rss":
        return parse_feed(get(url).content)
    r = get(url)
    if typ == "auto":
        ctype = r.headers.get("content-type", "")
        if "xml" in ctype or r.text.lstrip().startswith("<?xml"):
            items = parse_feed(r.content)
            if items:
                return items
        rss = find_rss_link(r.text, url)
        if rss and not src.get("match"):
            try:
                items = parse_feed(get(rss).content)
                # Site genel RSS'i olabilir; yalnızca yazara ait olanları al
                slug = author_slug(url)
                own = [i for i in items if slug and slug in i["url"].lower()]
                if own or "substack" in url or "medium.com" in url:
                    return own or items
            except Exception:
                pass
    return parse_author_page(r.text, url, src.get("match"))


def notify(topic, author, item):
    try:
        session.post("https://ntfy.sh/", timeout=15, json={
            "topic": topic,
            "title": f"{author}: yeni yazı",
            "message": item["title"],
            "click": item["url"],
            "tags": ["newspaper"],
        })
    except Exception as e:
        print(f"  ! bildirim gönderilemedi: {e}")


def main():
    with open(SOURCES_FILE, encoding="utf-8") as f:
        config = json.load(f)
    data = {"generated_at": None, "items": []}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
    known = {i["url"] for i in data["items"]}
    known_authors = {i["author"] for i in data["items"]}
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    errors, new_items, detail_budget = [], [], MAX_DETAIL_FETCH

    for author in config["authors"]:
        name = author["name"]
        first_run_for_author = name not in known_authors
        for src in author["sources"]:
            print(f"- {name}: {src['url']}")
            try:
                found = read_source(src)
            except Exception as e:
                print(f"  ! hata: {e}")
                errors.append({"author": name, "url": src["url"], "error": str(e)[:200]})
                continue
            print(f"  {len(found)} yazı bulundu")
            for it in found[:30]:
                if it["url"] in known:
                    continue
                known.add(it["url"])
                if not first_run_for_author and detail_budget > 0 and (not it["published"] or not it["excerpt"]):
                    detail_budget -= 1
                    d = article_details(it["url"])
                    it["published"] = it["published"] or d.get("published")
                    it["excerpt"] = it["excerpt"] or d.get("excerpt", "")
                it.update({"author": name, "first_seen": now_iso()})
                new_items.append((it, first_run_for_author))

    for it, silent in new_items:
        if topic and not silent:
            notify(topic, it["author"], it)
    data["items"] = ([it for it, _ in new_items] + data["items"])[:MAX_ITEMS]
    data["generated_at"] = now_iso()
    data["errors"] = errors
    data["authors"] = [a["name"] for a in config["authors"]]
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"Toplam {len(new_items)} yeni yazı, {len(errors)} hata.")


def test(url):
    src = {"url": url, "type": "auto"}
    for it in read_source(src):
        print(f"* {it['title']}\n  {it['url']}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--test":
        test(sys.argv[2])
    else:
        main()
