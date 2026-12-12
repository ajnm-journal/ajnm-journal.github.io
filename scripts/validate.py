"""Verify archive links, citation metadata, PDFs, and publisher issue membership."""
import json
import re
from collections import Counter
from filecmp import cmp
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
records = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
issues = json.loads((ROOT / "data/issues.json").read_text(encoding="utf-8"))


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.meta = []
        self.ids = set()
        self.canonical = None
        self.h1 = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if tag == "meta":
            self.meta.append((values.get("name"), values.get("content")))
        if tag == "link" and values.get("rel") == "canonical":
            self.canonical = values["href"]
        if "id" in values:
            self.ids.add(values["id"])
        self.links.extend(values[key] for key in ("href", "src", "action") if key in values)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def site_path(url):
    return unquote(urlsplit(url).path).lstrip("/") or "index.html"


pages = {p.relative_to(OUT).as_posix(): Page(p) for p in OUT.rglob("*.html") if not p.name.startswith("google")}
base = pages["index.html"].canonical
sitemap = (OUT / "sitemap.xml").read_bytes()
require(sitemap.startswith(b"<?xml"), "XML declaration is missing at byte zero")
urls = [node.text for node in ElementTree.fromstring(sitemap).findall(".//{*}loc")]
require(Counter(urls) == Counter(page.canonical for page in pages.values() if page.canonical),
        "Sitemap and page canonicals differ")
require(f"Sitemap: {base}sitemap.xml" in (OUT / "robots.txt").read_text(), "robots.txt sitemap differs")

for path, page in pages.items():
    require(page.h1 == 1, f"{path}: expected one h1")
    if path != "404.html":
        expected = base if path == "index.html" else base + path
        require(page.canonical == expected, f"{path}: incorrect canonical")
    for link in page.links:
        resolved = urljoin(base + path, link)
        if not resolved.startswith(base):
            continue
        target = site_path(resolved)
        require((OUT / target).is_file(), f"{path}: broken link {link}")
        fragment = urlsplit(resolved).fragment
        if fragment and target in pages:
            require(fragment in pages[target].ids, f"{path}: broken fragment {link}")

homepage = pages["index.html"]
for record in records:
    aid = record["id"]
    path = f"articles/{aid}.html"
    page = pages[path]
    expected_fields = {
        "title": record["title"], "doi": record["doi"], "journal_title": record["journal"],
        "publication_date": record["date"].replace("-", "/"),
        "volume": record["volume"], "issue": record["issue"],
        "firstpage": record["firstpage"], "lastpage": record["lastpage"],
        "issn": record["issn"], "abstract": record["abstract"],
    }
    for field, value in expected_fields.items():
        require((f"citation_{field}", value) in page.meta, f"{path}: incorrect citation_{field}")
    require([value for key, value in page.meta if key == "citation_author"] == record["authors"],
            f"{path}: incorrect authors or order")
    suffix = record["doi"].split("/", 1)[1].lower()
    pdf = f"assets/pdf/{suffix}.pdf"
    legacy = f'articles/{record["doi"].replace("/", "_")}.pdf'
    require(("citation_pdf_url", base + pdf) in page.meta and "/" + pdf in page.links,
            f"{path}: incorrect citation or visible PDF URL")
    require(cmp(OUT / pdf, OUT / legacy, shallow=False), f"{path}: PDF copy differs from original")
    require("/" + path in homepage.links, f"{path}: missing direct homepage link")
    source = (ROOT / "sources" / f"article_{aid}.html").read_text(encoding="utf-8")
    require(record["doi"] in source, f"{path}: DOI absent from publisher snapshot")

for issue in issues:
    original = (ROOT / "sources" / issue["source"].rsplit("/", 1)[-1]).read_text(encoding="utf-8")
    ids = set(re.findall(r"article_(\d+)\.html", original))
    require(ids == set(issue["articles"]), f'{issue["source"]}: source membership differs')
    group = sorted((record for record in records if record["id"] in ids),
                   key=lambda record: int(record["firstpage"]))
    volume, number = group[0]["volume"], group[0]["issue"]
    path = f"issues/volume-{volume}-issue-{number}.html"
    article_links = [f'/articles/{record["id"]}.html' for record in group]
    actual = [link for link in pages[path].links if link.startswith("/articles/") and link.endswith(".html")]
    require(actual == article_links, f"{path}: article membership or page order differs")
    for i, link in enumerate(article_links):
        article = pages[link.lstrip("/")]
        adjacent = article_links[max(0, i - 1):i] + article_links[i + 1:i + 2]
        require(all(item in article.links for item in ["/" + path, *adjacent]),
                f"{link}: issue or adjacent article links missing")

print(f"Verified {len(pages)} HTML pages, {len(urls)} sitemap URLs, {len(records)} articles and PDFs, and {len(issues)} issues.")
