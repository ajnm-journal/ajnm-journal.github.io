"""Build the AJNM static archive using the EJST archive layout."""
import json
import os
import re
import shutil
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
BASE = os.environ.get("SITE_URL", "https://ajnm-journal.github.io").rstrip("/")
JOURNAL = "Advanced Journal of Nanochemistry and Medicine"
ISSN = "3115-7785"
PUBLISHER = "https://ajnm.samipubco.com/"

if urlsplit(BASE).scheme != "https" or not urlsplit(BASE).netloc:
    raise ValueError("SITE_URL must be a full HTTPS URL")

records = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
groups = defaultdict(list)
pdf_dir = OUT / "assets/pdf"
pdf_dir.mkdir(parents=True, exist_ok=True)
seen_ids = set()
seen_dois = set()
for record in records:
    aid = record["id"]
    doi = record["doi"]
    if not re.fullmatch(r"[0-9]+", aid) or aid in seen_ids:
        raise ValueError(f"Invalid or duplicate article ID: {aid}")
    if not re.fullmatch(r"10\.48309/ajnm\.[0-9.]+", doi, re.I) or doi.lower() in seen_dois:
        raise ValueError(f"Invalid or duplicate DOI: {doi}")
    seen_ids.add(aid)
    seen_dois.add(doi.lower())
    legacy_pdf = OUT / "articles" / (doi.replace("/", "_") + ".pdf")
    pdf = pdf_dir / (doi.split("/", 1)[1].lower() + ".pdf")
    # Keep the existing public PDF URL available to previously published links.
    with legacy_pdf.open("rb") as source:
        if source.read(5) != b"%PDF-":
            raise ValueError(f"Invalid archived PDF: {legacy_pdf}")
    shutil.copyfile(legacy_pdf, pdf)
    record["pdf"] = pdf.relative_to(OUT).as_posix()
    groups[(int(record["volume"]), int(record["issue"]))].append(record)

keys = sorted(groups)
for group in groups.values():
    group.sort(key=lambda item: int(item["firstpage"]))
ordered = [record for key in keys for record in groups[key]]
years = sorted({record["date"][:4] for record in records})
year_range = "–".join(dict.fromkeys((years[0], years[-1])))
volumes = sorted({volume for volume, _ in keys})
volume_range = "–".join(dict.fromkeys((str(volumes[0]), str(volumes[-1]))))


def issue_path(key):
    return f"issues/volume-{key[0]}-issue-{key[1]}.html"


def article_path(record):
    return f'articles/{record["id"]}.html'


def doi_link(record):
    doi = escape(record["doi"])
    return f'<a href="https://doi.org/{doi}">{doi}</a>'


def text_authors(record):
    return escape("; ".join(record["authors"]))


def pages(record):
    return escape(f'{record["firstpage"]}–{record["lastpage"]}')


def write_page(path, title, description, body, metadata="", script=""):
    canonical = BASE + "/" + ("" if path == "index.html" else path)
    canonical_tag = f'  <link rel="canonical" href="{escape(canonical)}">\n' if path != "404.html" else ""
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
{canonical_tag}  <link rel="stylesheet" href="/assets/style.css">
  <link rel="icon" type="image/png" sizes="96x96" href="/favicon.png">
{metadata}{script}</head>
<body>
{body}
</body>
</html>
""", encoding="utf-8")


def footer():
    return f"""<footer class="foot">
  <p>{JOURNAL} · e-ISSN: {ISSN}</p>
  <p><a href="/about.html">About this archive</a> · <a href="{PUBLISHER}">Publisher website</a></p>
</footer>"""


def section_page(title, content):
    return f"""<header class="top">
  <small><a href="/">AJNM Archive</a></small>
  <h1>{escape(title)}</h1>
</header>
<main class="wrap">{content}</main>
{footer()}"""


def card(record, directory=False):
    scope = f'Volume {record["volume"]} ({record["date"][:4]}) · Issue {record["issue"]} · ' if directory else ""
    tag = "h3" if directory else "h2"
    search = " ".join((record["title"], *record["authors"], *record["keywords"], record["doi"], record["abstract"]))
    search_attr = (
        f' data-search="{escape(search)}" data-year="{record["date"][:4]}" data-volume="{record["volume"]}"'
        if directory else ""
    )
    return f"""<article class="article"{search_attr}>
  <div class="meta">{scope}Pages {pages(record)}</div>
  <{tag}><a href="/{article_path(record)}">{escape(record["title"])}</a></{tag}>
  <p>{text_authors(record)}</p>
  <p class="meta">DOI: {doi_link(record)}</p>
  <a class="btn" href="/{record['pdf']}">Download PDF</a>
</article>"""


volume_cards = []
for volume in volumes:
    volume_keys = [key for key in keys if key[0] == volume]
    year = groups[volume_keys[0]][0]["date"][:4]
    issue_links = "\n".join(f'<li><a href="/{issue_path(key)}">Issue {key[1]}</a></li>' for key in volume_keys)
    count = sum(len(groups[key]) for key in volume_keys)
    volume_cards.append(f"""<div class="issue-card">
  <h3>Volume {volume} · {year}</h3>
  <p class="meta">{count} articles · {len(volume_keys)} issues</p>
  <ul>{issue_links}</ul>
</div>""")

archive_title = f"Journal archive · {year_range}"
archive = f"""<section class="panel archive-panel" id="archive" aria-labelledby="archive-title">
  <div class="section-heading"><h2 id="archive-title">{archive_title}</h2></div>
  <div class="grid archive-volumes">{''.join(volume_cards)}</div>
</section>"""
directory_cards = "\n".join(card(record, directory=True) for record in ordered)
directory = f"""<section class="panel directory-panel" id="all-articles" aria-labelledby="all-articles-title">
  <h2 id="all-articles-title">All articles</h2>
  <div id="all-directory">{directory_cards}</div>
</section>"""
search_controls = """<input id="q" class="search" type="search" placeholder="Search title, author, keyword, DOI…" aria-label="Search article title, author, keyword, or DOI">
  <p class="meta" id="count" aria-live="polite"></p>"""
search_script = '  <script defer src="/assets/search.js"></script>\n'
latest = keys[-1]
latest_year = groups[latest][0]["date"][:4]
home = f"""<header class="top" id="top">
  <div class="brand-header">
    <a class="brand-home" href="/" aria-label="AJNM archive home"><img class="brand-logo" src="/favicon.png" alt="AJNM logo"></a>
    <div class="brand-copy">
      <small>Journal archive · Volumes {volume_range} · {year_range}</small>
      <h1>{JOURNAL}</h1>
      <p class="journal-issn">e-ISSN: {ISSN}</p>
    </div>
  </div>
  <nav class="main-nav" aria-label="Main navigation">
    <a href="/">Home</a>
    <a href="#current-issue">Current issue</a>
    <a href="#archive">Archives</a>
    <a href="#all-articles">All articles</a>
    <a href="#search">Search articles</a>
  </nav>
</header>
<main class="wrap">
  <section class="welcome" aria-labelledby="welcome-title">
    <div class="welcome-copy">
      <h2 id="welcome-title">Explore the journal archive</h2>
      <p>Browse issues or search for articles by title, author, keyword, or DOI.</p>
      <div class="welcome-links">
        <a class="btn" href="#archive">Browse all issues</a>
        <a class="text-link" href="#search">Search articles</a>
      </div>
    </div>
    <div class="welcome-mark" aria-hidden="true"><span>AJNM</span></div>
  </section>
  <section class="stats" aria-label="Archive overview">
    <div class="stat"><strong>{len(volumes)}</strong><span>Volumes</span></div>
    <div class="stat"><strong>{len(keys)}</strong><span>Issues</span></div>
    <div class="stat"><strong>{len(records)}</strong><span>Article records</span></div>
    <div class="stat"><strong>{year_range}</strong><span>Publication years</span></div>
  </section>
  <section class="panel current-panel" id="current-issue" aria-labelledby="current-title">
    <div class="section-heading">
      <div><p class="eyebrow">Latest issue in this archive</p><h2 id="current-title">Volume {latest[0]} · Issue {latest[1]}</h2></div>
      <span class="issue-tag">{latest_year}</span>
    </div>
    <div class="current-bottom">
      <strong>{len(groups[latest])} articles</strong>
      <a class="btn" href="/{issue_path(latest)}">View Issue {latest[1]}</a>
    </div>
  </section>
  {archive}
  {directory}
  <section class="panel search-panel" id="search" aria-labelledby="search-title">
    <h2 id="search-title">Search the article archive</h2>
    {search_controls}
    <div id="results"></div>
  </section>
</main>
{footer()}"""
write_page("index.html", f"{JOURNAL} | {year_range} Archive",
           f"Browse the {JOURNAL} archive for {year_range}. Access abstracts, DOI records, and full-text PDFs.",
           home, script=search_script)

write_page("archives.html", archive_title, "Browse AJNM by volume and issue.", section_page("Volumes and issues", archive))
write_page("articles.html", "All articles | AJNM Archive", "Browse all AJNM article records.",
           section_page("All articles", directory.replace('<h2 id="all-articles-title">All articles</h2>',
                        '<h2 id="all-articles-title">Article directory</h2>')))
year_options = "".join(f"<option>{year}</option>" for year in years)
volume_options = "".join(f"<option>{volume}</option>" for volume in volumes)
filters = f"""<div class="search-filters">
  <label>Year <select id="search-year"><option value="">All years</option>{year_options}</select></label>
  <label>Volume <select id="search-volume"><option value="">All volumes</option>{volume_options}</select></label>
  <button type="button" id="clear-search">Clear filters</button>
</div>"""
write_page("search.html", "Search articles | AJNM Archive", "Search AJNM article records.",
           section_page("Search articles", f'<section class="panel search-panel">{search_controls}'
                        f'{filters}<div id="results">{directory_cards}</div></section>'), script=search_script)

for key in keys:
    group = groups[key]
    volume, issue = key
    year = group[0]["date"][:4]
    label = f"Volume {volume} · Issue {issue}"
    description = f'{year} · Pages {group[0]["firstpage"]}–{group[-1]["lastpage"]} · {len(group)} articles'
    issue_cards = "\n".join(card(record) for record in group)
    write_page(issue_path(key), f"AJNM {label} ({year})", f"{JOURNAL}. {label}. {description}.", f"""<header class="top">
  <small><a href="/">AJNM Archive</a> / Volume {volume}</small>
  <h1>{label}</h1>
  <p>{description}</p>
</header>
<main class="wrap">
  <section class="panel" aria-label="Issue contents">
    <div class="crumb"><a href="/#archive">Archive home</a> / Volume {volume} / Issue {issue}</div>
    <a href="{escape(group[0]['source_issue'])}">Publisher issue</a>
    {issue_cards}
  </section>
</main>
{footer()}""")
    for position, record in enumerate(group):
        path = article_path(record)
        pdf_url = BASE + "/" + record["pdf"]
        keywords = ", ".join(record["keywords"])
        pairs = [
            ("title", record["title"]),
            *(("author", author) for author in record["authors"]),
            ("publication_date", record["date"].replace("-", "/")),
            ("journal_title", JOURNAL), ("volume", str(volume)), ("issue", str(issue)),
            ("firstpage", record["firstpage"]), ("lastpage", record["lastpage"]),
            ("doi", record["doi"]), ("pdf_url", pdf_url), ("issn", record["issn"]),
            ("publisher", record["publisher"]), ("language", "en"),
            ("abstract", record["abstract"]), ("keywords", keywords),
        ]
        metadata = "".join(f'  <meta name="citation_{key}" content="{escape(value)}">\n'
                           for key, value in pairs if value)
        issue_url = "/" + issue_path(key)
        adjacent = []
        if position:
            adjacent.append(f'<a href="/{article_path(group[position - 1])}" rel="prev">Previous article</a>')
        if position + 1 < len(group):
            adjacent.append(f'<a href="/{article_path(group[position + 1])}" rel="next">Next article</a>')
        keyword_section = ""
        if keywords:
            keyword_section = f"""<section class="article-keywords" aria-labelledby="keywords-heading">
      <h2 id="keywords-heading">Keywords</h2>
      <p>{escape(keywords)}</p>
    </section>"""
        write_page(path, f"{record['title']} | {JOURNAL}", record["abstract"][:200], f"""<header class="article-top">
  <div class="article-top-inner">
    <nav class="article-breadcrumb" aria-label="Breadcrumb"><a href="/">AJNM Archive</a> / <a href="{issue_url}">{label}</a></nav>
    <h1>{escape(record['title'])}</h1>
    <p class="article-authors">{text_authors(record)}</p>
  </div>
</header>
<main class="article-main">
  <article class="article-card">
    <div class="article-metadata">
      <span><strong>Volume:</strong> {volume} ({year}), Issue {issue}</span>
      <span><strong>Pages:</strong> {pages(record)}</span>
      <span><strong>DOI:</strong> {doi_link(record)}</span>
    </div>
    <section aria-labelledby="abstract-heading">
      <h2 class="article-section-heading" id="abstract-heading">Abstract</h2>
      <p class="article-abstract">{escape(record['abstract'])}</p>
    </section>
    {keyword_section}
    <div class="article-actions">
      <a class="btn article-download" href="/{record['pdf']}">Download full-text PDF</a>
      <a class="btn article-return" href="{issue_url}">Back to issue contents</a>
      <a href="{escape(record['source'])}">Publisher record</a>
    </div>
    <nav class="article-bottom-nav" aria-label="Article navigation">
      <a href="{issue_url}">{label} contents</a>
      {' '.join(adjacent)}
    </nav>
  </article>
</main>""", metadata=metadata)

write_page("about.html", "About this archive | AJNM", "Scope and sources for the AJNM archive.",
           section_page("About this archive", f"""<section class="panel">
  <p>This archive includes {len(records)} articles across {len(keys)} issues published in {year_range} by Sami Publishing Company.</p>
  <p>Each record includes a link to the publisher, the DOI, and the archived full-text PDF.</p>
  <p><a href="{PUBLISHER}">Publisher website</a> · <a href="/data/articles.json">Article metadata (JSON)</a></p>
</section>"""))
write_page("404.html", "Page not found | AJNM", "AJNM archive page not found.",
           section_page("Page not found", '<p><a href="/">Browse the AJNM archive</a></p>'))

(OUT / ".nojekyll").touch()
(OUT / "data").mkdir(exist_ok=True)
published_records = [dict(record, pdf=f'{BASE}/{record["pdf"]}') for record in ordered]
(OUT / "data/articles.json").write_text(json.dumps(published_records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
paths = ["", "archives.html", "articles.html", "about.html", "search.html",
         *(issue_path(key) for key in keys), *(article_path(record) for record in ordered)]
entries = "".join(f"  <url><loc>{escape(BASE + '/' + path)}</loc></url>\n" for path in paths)
(OUT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + entries + '</urlset>\n', encoding="utf-8")
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
print(f"Built {len(records)} articles, {len(keys)} issues, {len(paths)} sitemap URLs")
