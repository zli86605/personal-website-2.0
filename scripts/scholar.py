"""Merge new public Scholar records without replacing curated citations."""
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen
from bs4 import BeautifulSoup

path = Path("data/research.json")
user = "Kkf5Nz4AAAAJ"
base = "https://scholar.google.com/citations"

def key(title):
    return re.sub(r"[^\w]", "", title.casefold())

def merge(data, html):
    doc = BeautifulSoup(html, "html.parser")
    rows = doc.select("tr.gsc_a_tr")
    if not rows or doc.select_one("#gsc_prf_in").get_text(strip=True) != "Zeyu Li":
        raise ValueError("Scholar profile unavailable or unexpected")
    papers = data["papers"]
    titles = {key(p["title"]): p for p in papers}
    ids = {p.get("id") for p in papers}
    added = []
    for row in rows:
        a = row.select_one("a.gsc_a_at")
        title = a.get_text(strip=True)
        ident = parse_qs(urlsplit(a["href"]).query)["citation_for_view"][0]
        if not ident.startswith(user + ":") or not title:
            raise ValueError("Unexpected citation")
        if ident in ids:
            continue
        if key(title) in titles:
            titles[key(title)].setdefault("id", ident)
            continue
        authors, venue = row.select(".gs_gray")[:2]
        for span in venue.select(".gs_oph"):
            span.decompose()
        year = row.select_one(".gsc_a_y").get_text(strip=True)
        if not re.fullmatch(r"20\d\d", year):
            continue
        url = base + "?" + urlencode(dict(view_op="view_citation", user=user, citation_for_view=ident, hl="en"))
        added.append(dict(id=ident, date=year, title=title, authors=authors.get_text(strip=True),
                           venue=venue.get_text(strip=True), url=url))
        titles[key(title)] = added[-1]
        ids.add(ident)
    papers[:] = sorted(added + papers, key=lambda p: p["date"][:4], reverse=True)

if __name__ == "__main__":
    data = json.loads(path.read_text())
    n = len(data["papers"])
    with urlopen(f"{base}?user={user}&hl=en&sortby=pubdate&pagesize=100", timeout=30) as response:
        merge(data, response.read())
    print(f"Added {len(data['papers']) - n} papers")
    if data != json.loads(path.read_text()):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
