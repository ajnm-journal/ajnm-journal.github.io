"""Verify archive links, citation metadata, PDFs, and publisher issue membership."""
import json
import re
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from filecmp import cmp
from hashlib import file_digest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
records = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
issues = json.loads((ROOT / "data/issues.json").read_text(encoding="utf-8"))


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.anchors = []
        self.meta = []
        self.ids = set()
        self.canonical = None
        self.related = {}
        self.related_anchors = {}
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
        if tag == "link" and values.get("rel") in ("prev", "next"):
            self.related[values["rel"]] = values["href"]
        if tag == "a" and "href" in values:
            self.anchors.append(values["href"])
            if values.get("rel") in ("prev", "next"):
                self.related_anchors[values["rel"]] = values["href"]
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

reachable = set()
pending = ["index.html"]
while pending:
    path = pending.pop()
    if path in reachable:
        continue
    reachable.add(path)
    for link in pages[path].anchors:
        resolved = urljoin(base + path, link)
        if resolved.startswith(base) and site_path(resolved) in pages:
            pending.append(site_path(resolved))
require(all(site_path(url) in reachable for url in urls),
        "Some sitemap pages are unreachable from the homepage")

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
        "language": "en", "keywords": ", ".join(record["keywords"]),
    }
    for field, value in expected_fields.items():
        values = [content for name, content in page.meta if name == f"citation_{field}"]
        require(values == ([value] if value else []), f"{path}: incorrect citation_{field}")
    require([value for key, value in page.meta if key == "citation_author"] == record["authors"],
            f"{path}: incorrect authors or order")
    suffix = record["doi"].split("/", 1)[1].lower()
    pdf = f"assets/pdf/{suffix}.pdf"
    legacy = f'articles/{record["doi"].replace("/", "_")}.pdf'
    require(("citation_pdf_url", base + pdf) in page.meta and base + pdf in page.anchors,
            f"{path}: incorrect citation or visible PDF URL")
    require(cmp(OUT / pdf, OUT / legacy, shallow=False), f"{path}: PDF copy differs from original")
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
    article_links = [f'articles/{record["id"]}.html' for record in group]
    actual = []
    for href in pages[path].anchors:
        resolved = urljoin(base + path, href)
        target = site_path(resolved)
        if resolved.startswith(base) and target.startswith("articles/") and target.endswith(".html"):
            actual.append(target)
    require(actual == article_links, f"{path}: article membership or page order differs")
    for i, link in enumerate(article_links):
        article = pages[link]
        require(base + path in [urljoin(base + link, href) for href in article.anchors],
                f"{link}: issue link missing")
        related = {}
        if i:
            related["prev"] = base + article_links[i - 1]
        if i + 1 < len(article_links):
            related["next"] = base + article_links[i + 1]
        require(article.related == related, f"{link}: incorrect adjacent article links")
        visible = {relation: urljoin(base + link, href) for relation, href in article.related_anchors.items()}
        require(visible == related, f"{link}: incorrect visible adjacent article links")

print(f"Verified {len(pages)} HTML pages, {len(urls)} sitemap URLs, {len(records)} articles and PDFs, and {len(issues)} issues.")


def verify_live_file(path):
    request = Request(urljoin(base, path), headers={"User-Agent": "AJNM-Archive-Audit/1.0", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=30) as response, (OUT / path).open("rb") as local:
        require(response.status == 200, f"{path}: HTTP {response.status}")
        if path.endswith(".pdf"):
            require(response.headers.get_content_type() == "application/pdf", f"{path}: invalid PDF content type")
        require(file_digest(response, "sha256").digest() == file_digest(local, "sha256").digest(),
                f"{path}: published file differs from the local build")


parser = ArgumentParser(description=__doc__)
parser.add_argument("--live", action="store_true", help="compare the published archive with the local build")
args = parser.parse_args()
if args.live:
    public_paths = {site_path(url) for url in urls}
    public_paths.update(("robots.txt", "sitemap.xml", "assets/style.css", "assets/search.js", "data/articles.json"))
    for record in records:
        suffix = record["doi"].split("/", 1)[1].lower()
        public_paths.add(f"assets/pdf/{suffix}.pdf")
        public_paths.add(f'articles/{record["doi"].replace("/", "_")}.pdf')
    with ThreadPoolExecutor(max_workers=10) as pool:
        for _ in pool.map(verify_live_file, sorted(public_paths)):
            pass
    print(f"Verified {len(public_paths)} published archive files.")
