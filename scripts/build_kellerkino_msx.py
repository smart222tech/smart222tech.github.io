#!/usr/bin/env python3
"""Build a native Media Station X catalogue from Kellerkino's public listing pages."""
import json, re, sys, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

BASE = "https://www.kellerkino.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; KellerkinoMSX/1.0)"}

class CardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cards = []
        self.anchor = None
        self.img = None
        self.text = []
        self.in_heading = False
        self.heading = ""
        self.sections = {}
        self.current_section = "catalog"
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1","h2","h3"):
            self.in_heading = True
            self.heading = ""
        if tag == "a" and a.get("href"):
            self.anchor = {"href": urljoin(BASE, a["href"]), "title": a.get("title","")}
            self.img = None
            self.text = []
        if tag == "img" and self.anchor is not None:
            src = a.get("data-src") or a.get("data-lazy-src") or a.get("src") or ""
            if not src and a.get("srcset"):
                src = a["srcset"].split(",")[0].strip().split(" ")[0]
            self.img = {"src": urljoin(BASE, src) if src else "", "alt": a.get("alt","")}
    def handle_data(self, data):
        if self.in_heading:
            self.heading += data
        if self.anchor is not None:
            self.text.append(data)
    def handle_endtag(self, tag):
        if tag in ("h1","h2","h3"):
            self.in_heading = False
            h = self.heading.strip().lower()
            if "neuerschein" in h: self.current_section = "new"
            elif "zuletzt hinzugefügt" in h: self.current_section = "recent"
            elif "stark bewertet" in h: self.current_section = "rated"
            elif "empfehl" in h: self.current_section = "recommended"
            elif "aktuelle kinofilme" in h: self.current_section = "cinema"
        if tag == "a" and self.anchor is not None:
            href = self.anchor["href"]
            title = " ".join(" ".join(self.text).split())
            img = self.img or {}
            name = (img.get("alt") or self.anchor.get("title") or title).strip()
            name = re.sub(r"\s+", " ", name)
            if name and img.get("src") and href.startswith(BASE) and not any(x in href for x in ("/wp-content/", "/tag/", "/category/")):
                if href.rstrip("/") != BASE.rstrip("/"):
                    self.cards.append({"title": name[:110], "url": href, "image": img["src"], "section": self.current_section})
            self.anchor = None
            self.img = None
            self.text = []

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def parse_cards(url):
    p = CardParser()
    p.feed(fetch(url))
    seen, out = set(), []
    for c in p.cards:
        if c["url"] not in seen:
            seen.add(c["url"]); out.append(c)
    return out

def content(label, cards):
    items = []
    for c in cards[:60]:
        items.append({
            "title": c["title"],
            "image": c["image"],
            "imageWidth": 2,
            "imageHeight": 3,
            "headline": "Kellerkino · Titel-Details",
            "text": "OK: Filmdetails und verfügbare Wiedergabe-Anbieter öffnen.",
            "action": "link:" + c["url"]
        })
    if not items:
        items = [{"title":"Katalog derzeit nicht erreichbar","text":"Bitte später erneut laden.","icon":"msx-white-soft:info"}]
    return {
        "type":"pages", "headline":label,
        "template":{"type":"separate","layout":"0,0,2,4","icon":"msx-white-soft:movie","color":"msx-glass"},
        "items":items
    }

def main():
    home = parse_cards(BASE + "/")
    films = parse_cards(BASE + "/tv-film/")
    docs = parse_cards(BASE + "/dokumentarfilm/")
    action = parse_cards(BASE + "/action/")
    scifi = parse_cards(BASE + "/science-fiction/")
    mystery = parse_cards(BASE + "/mystery/")
    groups = {
        "new": [c for c in home if c["section"] == "new"],
        "recent": [c for c in home if c["section"] == "recent"],
        "rated": [c for c in home if c["section"] == "rated"],
        "cinema": [c for c in home if c["section"] == "cinema"],
    }
    # Keep useful fallbacks if headings/layout on the source site change.
    if not groups["new"]: groups["new"] = home[:24]
    if not groups["recent"]: groups["recent"] = home[24:48] or home[:24]
    if not groups["rated"]: groups["rated"] = home[-24:] or home[:24]
    menu = [
        {"id":"home","label":"Startseite","icon":"home","focus":True,"data":content("KELLERKINO · Neu im Kino", groups["cinema"] or groups["new"])},
        {"id":"new","label":"Neuerscheinungen","icon":"movie","data":content("Neuerscheinungen",groups["new"])},
        {"id":"recent","label":"Zuletzt hinzugefügt","icon":"schedule","data":content("Zuletzt hinzugefügt",groups["recent"])},
        {"id":"rated","label":"Stark bewertet","icon":"star","data":content("Stark bewertet",groups["rated"])},
        {"id":"films","label":"Alle Filme","icon":"movie","data":content("Alle Filme",films)},
        {"id":"action","label":"Action","icon":"flash-on","data":content("Action",action)},
        {"id":"scifi","label":"Science-Fiction","icon":"public","data":content("Science-Fiction",scifi)},
        {"id":"mystery","label":"Mystery","icon":"visibility","data":content("Mystery",mystery)},
        {"id":"docs","label":"Dokumentationen","icon":"info","data":content("Dokumentationen",docs)},
    ]
    root = {"name":"PVUL KELLERKINO MSX","version":"3.0.0","style":"overlay","headline":"KELLERKINO","menu":menu}
    with open("msx/menu.json","w",encoding="utf-8") as f:
        json.dump(root,f,ensure_ascii=False,separators=(",",":"))
    counts = {k:len(v) for k,v in groups.items()}
    counts.update({"films":len(films),"docs":len(docs),"action":len(action),"scifi":len(scifi),"mystery":len(mystery)})
    print(json.dumps(counts,ensure_ascii=False))
    if not home:
        raise SystemExit("Kellerkino homepage returned no poster cards; refusing to publish an empty catalogue.")

if __name__ == "__main__":
    main()

# Workflow trigger: rebuild catalogue after the scraper has been committed.
