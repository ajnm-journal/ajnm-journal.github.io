"""Build a portable static archive using only the Python standard library."""
import json, html, os, re
import shutil
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs'
OUT.mkdir(exist_ok=True)
A=json.loads((ROOT/'data/articles.json').read_text(encoding='utf-8'))
TITLE='Advanced Journal of Nanochemistry and Medicine'
BASE=os.environ.get('SITE_URL','https://ajnm-journal.github.io').rstrip('/')
if urlparse(BASE).scheme!='https' or not urlparse(BASE).netloc:
    raise ValueError('SITE_URL must be a full HTTPS URL')
E=lambda v:html.escape(str(v),quote=True)
groups=defaultdict(list)
for a in A:
    for k in ('id','title','authors','journal','volume','issue','doi','pdf','date'):
        if not a[k]: raise ValueError(f'Missing {k}: {a["id"]}')
    if not re.fullmatch(r'\d+',a['id']): raise ValueError('Invalid ID')
    if not re.fullmatch(r'10\.\d{4,9}/\S+',a['doi']): raise ValueError('Invalid DOI')
    legacy_pdf = OUT / 'articles' / (a['doi'].replace('/', '_') + '.pdf')
    pdf = OUT / 'assets' / 'pdf' / (a['doi'].split('/', 1)[1].lower() + '.pdf')
    with legacy_pdf.open('rb') as source:
        if source.read(5) != b'%PDF-':
            raise ValueError(f'Invalid archived PDF: {legacy_pdf}')
    pdf.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(legacy_pdf, pdf)
    a.setdefault('publisher_pdf', a['pdf'])
    a['pdf'] = f'{BASE}/{pdf.relative_to(OUT).as_posix()}'
    groups[(a['volume'],a['issue'])].append(a)
assert len({a['id'] for a in A})==len(A)
assert len({a['doi'].lower() for a in A})==len(A)
keys=sorted(groups,key=lambda k:tuple(map(int,k)),reverse=True)
for g in groups.values(): g.sort(key=lambda a:int(a['firstpage'] or 0))
latest=keys[0]
volumes = sorted({a['volume'] for a in A}, key=int, reverse=True)
years = sorted({a['date'][:4] for a in A}, reverse=True)
ordered = [a for k in keys for a in groups[k]]
def issuepath(k): return f'issues/volume-{k[0]}-issue-{k[1]}.html'
def page(path,title,body,meta='',depth=0,active='',description=''):
    pre='../'*depth
    nav_links = [
        ('Home', 'index.html'), ('Latest issue', issuepath(latest)), ('Archives', 'archives.html'),
        ('All articles', 'articles.html'), ('Search', 'search.html'), ('About', 'about.html'),
    ]
    nav = ''.join(
        '<a {} href="{}{}">{}</a>'.format('aria-current="page"' if active == label else '', pre, link, label)
        for label, link in nav_links
    )
    canonical_url = BASE + '/' + ('' if path == 'index.html' else path)
    canonical = f'<link rel="canonical" href="{E(canonical_url)}">' if path != '404.html' else ''
    description = description or f'{title} — AJNM scholarly article archive, with publisher metadata, DOI and full-text links.'
    output=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{E(title)} | AJNM Repository</title><meta name="description" content="{E(description)}">{canonical}{meta}<link rel="stylesheet" href="{pre}assets/style.css"><script defer src="{pre}assets/search.js"></script><link rel="icon" type="image/png" sizes="96x96" href="/favicon.png"></head><body><a class="skip" href="#main">Skip to content</a><header><div class="brand"><a class="monogram" href="{pre}index.html" aria-label="AJNM home">AJNM<span>REPOSITORY</span></a><div><p class="eyebrow">SAMI PUBLISHING COMPANY · SCHOLARLY ARCHIVE</p><p class="brand-name">{TITLE}</p><i>Adv. J. Nanochem. Med.</i></div></div><nav aria-label="Main navigation">{nav}<a href="https://ajnm.samipubco.com/">Publisher website</a></nav></header><main id="main">{body}</main><footer><strong>AJNM · Research, connected.</strong><p>Article records from <a href="https://ajnm.samipubco.com/">the publisher</a>. Snapshot: 22 November 2026. Full-text PDFs are available in this repository; original publisher records remain linked.</p><p><a href="{pre}about.html">About the archive</a> · <a href="{pre}data/articles.json">Download metadata (JSON)</a></p></footer></body></html>'''
    p=OUT/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(output,encoding='utf-8')
def card(a,pre=''):
    hay=' '.join([a['title'],*a['authors'],*a['keywords'],a['doi'],a['abstract']])
    return f'''<article class="record" data-search="{E(hay)}" data-year="{E(a['date'][:4])}" data-volume="{E(a['volume'])}"><div class="record-meta">{E(a['date'][:4])} · Volume {E(a['volume'])} · Issue {E(a['issue'])} · pp. {E(a['firstpage'])}–{E(a['lastpage'])}</div><h2><a href="{pre}articles/{a['id']}.html">{E(a['title'])}</a></h2><p class="authors">{E('; '.join(a['authors']))}</p><div class="record-links"><a href="https://doi.org/{E(a['doi'])}">DOI: {E(a['doi'])}</a><a href="{E(a['pdf'])}">Full-text PDF</a></div></article>'''
def groupcard(k):
    aa=groups[k]
    return f'<a class="issue-card" href="{issuepath(k)}"><span class="eyebrow">{E(aa[0]["date"][:4])} · VOLUME {k[0]}</span><h3>Issue {k[1]}</h3><p>{len(aa)} articles · pp. {aa[0]["firstpage"]}–{aa[-1]["lastpage"]}</p><span class="issue-link">Browse issue</span></a>'
stats=f'<div class="stats"><div><strong>{len(set(a["volume"] for a in A))}</strong><span>Volumes</span></div><div><strong>{len(groups)}</strong><span>Issues</span></div><div><strong>{len(A)}</strong><span>Article records</span></div><div><strong>{E(years[-1])}–{E(years[0])}</strong><span>Publication years</span></div></div>'
hero=f'''<section class="hero"><div><p class="eyebrow">AJNM / OPEN RESEARCH COLLECTION</p><h1>Explore the journal archive</h1><p class="intro">Browse published research, find an article, and follow its DOI to the original scholarly record.</p><form action="search.html" class="hero-search"><label for="home-query">Search the archive</label><div class="search-row"><input id="home-query" name="q" type="search" placeholder="Title, author, keyword or DOI"><button>Search</button></div></form><div class="quick-links"><a href="#current-issue">Latest issue</a><a href="#archive">Browse all issues</a><a href="#all-articles">All articles</a></div></div><div class="orb" aria-hidden="true"><div class="orbit o1"></div><div class="orbit o2"></div><div class="orbit o3"></div><span class="core">AJNM</span><span class="orb-caption">NANOSCALE SCIENCE<br>CONNECTED KNOWLEDGE</span></div></section>'''
volume_cards=[]
for volume in volumes:
    volume_keys=sorted((k for k in keys if k[0]==volume), key=lambda k:int(k[1]))
    year=groups[volume_keys[0]][0]['date'][:4]
    issue_links=''.join(f'<li><a href="{issuepath(k)}">Issue {k[1]}</a></li>' for k in volume_keys)
    article_count=sum(len(groups[k]) for k in volume_keys)
    volume_cards.append(f'<section class="volume-card"><h3>Volume {volume} · {year}</h3><p>{article_count} articles · {len(volume_keys)} issues</p><ul class="issue-links">{issue_links}</ul></section>')
def issuesummary(k):
    aa = groups[k]
    return f'{aa[0]["date"][:4]} · {len(aa)} articles · pp. {aa[0]["firstpage"]}–{aa[-1]["lastpage"]}'


latest_articles = ''.join(
    f'<li><a href="articles/{a["id"]}.html">{E(a["title"])}</a>'
    f'<p>{E("; ".join(a["authors"]))} · pp. {E(a["firstpage"])}–{E(a["lastpage"])}</p></li>'
    for a in groups[latest]
)
latest_section = f'''<section class="home-panel" id="current-issue" aria-labelledby="latest-title"><p class="eyebrow">LATEST ARCHIVED ISSUE</p><div class="section-title"><h2 id="latest-title">Volume {latest[0]} · Issue {latest[1]}</h2><a class="button" href="{issuepath(latest)}">View issue</a></div><p>{E(issuesummary(latest))}</p><ul class="article-directory" aria-label="Articles in the latest issue">{latest_articles}</ul></section>'''
archive_section = '<section class="home-panel" id="archive" aria-labelledby="volume-browser"><h2 id="volume-browser">Browse by volume and issue</h2><div class="issue-grid">'+''.join(volume_cards)+'</div></section>'

year_options = ''.join(f'<option>{E(year)}</option>' for year in years)
volume_options = ''.join(f'<option>{E(volume)}</option>' for volume in volumes)
controls = f'''<form id="search-form" class="search-panel" role="search"><label for="query">Title, author, keyword or DOI</label><div class="search-row"><input id="query" name="q" type="search" placeholder="Search all article records"><button type="submit">Search</button></div><div class="filters"><label>Year <select id="year" name="year"><option value="">All years</option>{year_options}</select></label><label>Volume <select id="volume" name="volume"><option value="">All volumes</option>{volume_options}</select></label><button type="reset" class="secondary">Clear filters</button></div></form><p id="result-count" role="status" aria-live="polite"></p><p id="empty" hidden>No articles match your search. Try fewer words or clear the filters.</p>'''


def directory_entry(a):
    hay = ' '.join([a['title'], *a['authors'], *a['keywords'], a['doi'], a['abstract']])
    return f'''<li data-search="{E(hay)}" data-year="{E(a['date'][:4])}" data-volume="{E(a['volume'])}">
    <a href="articles/{a['id']}.html">{E(a['title'])}</a>
    <p>{E('; '.join(a['authors']))} · Volume {E(a['volume'])}, Issue {E(a['issue'])} · pp. {E(a['firstpage'])}–{E(a['lastpage'])}</p></li>'''


directory = ''.join(directory_entry(a) for a in ordered)
all_section = f'''<section class="home-panel" id="all-articles" aria-labelledby="directory-title"><h2 id="directory-title">All articles</h2>{controls}<ul id="results" class="article-directory">{directory}</ul></section>'''
back_to_top = '<p><a href="#main">Back to top ↑</a></p>'
page('index.html', TITLE, hero+stats+latest_section+archive_section+all_section+back_to_top, active='Home')
archive = f'<p class="eyebrow">BROWSE THE COLLECTION</p><h1>Volumes & issues</h1><p class="intro">Browse {len(groups)} published issues in {len(volumes)} volumes.</p>'
for v in volumes:
    kk = [k for k in keys if k[0] == v]
    archive += f'<section class="section"><h2>Volume {v} <span class="muted">/ {groups[kk[0]][0]["date"][:4]}</span></h2><div class="issue-grid">'+''.join(groupcard(k) for k in kk)+'</div></section>'
page('archives.html','Volumes & issues',archive,active='Archives')
page('articles.html','All articles','<p class="eyebrow">THE COMPLETE SNAPSHOT</p><h1>All articles</h1><p class="intro">'+str(len(A))+' publisher records, ordered by volume, issue and page.</p>'+''.join(card(a) for a in ordered),active='All articles')
page('search.html','Search articles','<p class="eyebrow">FIND A PUBLICATION</p><h1>Search the archive</h1>'+controls+'<section id="results" aria-label="Search results">'+''.join(card(a) for a in ordered)+'</section>',active='Search')
for k in keys:
    aa = groups[k]
    heading = f'Volume {k[0]}, Issue {k[1]}'
    summary = issuesummary(k)
    body = f'''<p class="breadcrumb"><a href="../archives.html">Volumes & issues</a> / Volume {k[0]}</p><h1>{E(heading)}</h1><p class="intro">{E(summary)}</p><p><a href="{E(aa[0]["source_issue"])}">View publisher issue</a></p><section aria-labelledby="issue-contents"><h2 id="issue-contents">Table of contents</h2>{''.join(card(a,'../') for a in aa)}</section>'''
    page(issuepath(k), heading, body, depth=1, description=f'{TITLE}. {heading} ({summary}).')


def author_details(a):
    institutions = a.get('affiliations', [])
    if institutions and len(institutions) != len(a['authors']):
        raise ValueError(f'Affiliations must follow author order: {a["id"]}')
    visible = []
    tags = []
    people = []
    for index, name in enumerate(a['authors']):
        person = {'@type': 'Person', 'name': name}
        tags.append(f'<meta name="citation_author" content="{E(name)}">')
        label = E(name)
        if institutions:
            affiliation = institutions[index]
            number = index + 1
            label += f'<sup><a href="#affiliation-{number}" aria-label="Affiliation {number}">{number}</a></sup>'
            tags.append(f'<meta name="citation_author_institution" content="{E(affiliation)}">')
            person['affiliation'] = {'@type': 'Organization', 'name': affiliation}
        people.append(person)
        visible.append(label)
    details = ''
    if institutions:
        items = ''.join(f'<li id="affiliation-{i}">{E(value)}</li>' for i, value in enumerate(institutions, 1))
        details = f'<section class="affiliations" aria-labelledby="affiliations-title"><h2 id="affiliations-title">Author affiliations</h2><ol>{items}</ol></section>'
    return ''.join(tags), '; '.join(visible), details, people


for a in A:
    k=(a['volume'],a['issue'])
    pairs={'citation_title':a['title'],'citation_journal_title':a['journal'],'citation_publication_date':a['date'].replace('-', '/'),'citation_volume':a['volume'],'citation_issue':a['issue'],'citation_firstpage':a['firstpage'],'citation_lastpage':a['lastpage'],'citation_doi':a['doi'],'citation_pdf_url':a['pdf'],'citation_issn':a['issn'],'citation_publisher':a['publisher'],
           'citation_language':'en','citation_abstract':a['abstract'],
           'citation_keywords':', '.join(a['keywords'])}
    author_tags, author_names, affiliations, people = author_details(a)
    meta=''.join(f'<meta name="{key}" content="{E(val)}">' for key,val in pairs.items() if val)+author_tags
    issue_articles = groups[k]
    position = issue_articles.index(a)
    article_nav = [f'<a href="../{issuepath(k)}">Issue contents</a>']
    for relation, offset, label in (('prev', -1, 'Previous article'), ('next', 1, 'Next article')):
        neighbor = position + offset
        if 0 <= neighbor < len(issue_articles):
            neighbor_id = issue_articles[neighbor]['id']
            meta += f'<link rel="{relation}" href="{E(BASE)}/articles/{neighbor_id}.html">'
            article_nav.append(f'<a href="{neighbor_id}.html" rel="{relation}">{label}</a>')
    ld={'@context':'https://schema.org','@type':'ScholarlyArticle','headline':a['title'],'author':people,'datePublished':a['date'].replace('/','-'),'identifier':a['doi'],'sameAs':a['source'],'isPartOf':{'@type':'PublicationIssue','issueNumber':a['issue'],'isPartOf':{'@type':'PublicationVolume','volumeNumber':a['volume'],'isPartOf':{'@type':'Periodical','name':a['journal'],'issn':a['issn']}}},'encoding':{'@type':'MediaObject','contentUrl':a['pdf'],'encodingFormat':'application/pdf'},'keywords':a['keywords']}
    meta+='<script type="application/ld+json">'+json.dumps(ld,ensure_ascii=False).replace('<','\\u003c')+'</script>'
    citation=f'{"; ".join(a["authors"])}. {a["title"]}. {a["journal"]}. {a["date"][:4]}; {a["volume"]}({a["issue"]}): {a["firstpage"]}–{a["lastpage"]}. https://doi.org/{a["doi"]}'
    details = ''.join(f'<dt>{label}</dt><dd>{E(a[key])}</dd>' for key, label in (
        ('manuscript_id', 'Manuscript ID'), ('submitted', 'Submitted'),
        ('revised', 'Revised'), ('accepted', 'Accepted'),
    ) if a.get(key))
    if contact := a.get('corresponding_author'):
        details += f'<dt>Corresponding author</dt><dd><a href="mailto:{E(contact["email"])}">{E(contact["name"])}</a></dd>'
    podcast = f'<a href="{E(a["podcast"])}">Article podcast</a>' if a.get('podcast') else ''
    article_type = E(a.get('article_type', 'Article record'))
    body=f'''<p class="breadcrumb"><a href="../archives.html">Archives</a> / <a href="../{issuepath(k)}">Volume {k[0]} · Issue {k[1]}</a></p><p class="eyebrow">{article_type.upper()} · {E(a['date'])} · PP. {E(a['firstpage'])}–{E(a['lastpage'])}</p><h1 class="article-title">{E(a['title'])}</h1><p class="article-authors">{author_names}</p>{affiliations}<div class="actions"><a class="button" href="{E(a['pdf'])}">Read full-text PDF</a><a class="button secondary" href="https://doi.org/{E(a['doi'])}">Resolve DOI</a><a href="{E(a['source'])}">Publisher record</a>{podcast}</div><div class="article-layout"><section><h2>Abstract</h2><p class="abstract">{E(a['abstract']) or 'No abstract supplied by the publisher.'}</p><h2>Keywords</h2><div class="tags">{''.join('<span>'+E(t)+'</span>' for t in a['keywords'])}</div><h2>Cite this article</h2><p class="citation">{E(citation)}</p></section><aside class="details"><h2>Publication details</h2><dl><dt>Journal in source record</dt><dd>{E(a['journal'])}</dd><dt>Publisher</dt><dd>{E(a['publisher'])}</dd><dt>Volume / Issue</dt><dd>{k[0]} / {k[1]}</dd><dt>Publication date</dt><dd>{E(a['date'])}</dd><dt>DOI</dt><dd><a href="https://doi.org/{E(a['doi'])}">{E(a['doi'])}</a></dd>{details}<dt>Source checked</dt><dd>22 November 2026</dd></dl><p>Bibliographic values are reproduced from the publisher. Full text is available in this repository; the DOI links to the original publisher record.</p></aside></div>'''
    body += '<nav class="article-navigation" aria-label="Article navigation">' + ''.join(article_nav) + '</nav>'
    page('articles/'+a['id']+'.html',a['title'],body,meta,1)
page('about.html','About this repository','''<p class="eyebrow">PROVENANCE & SCOPE</p><h1>About the AJNM repository</h1><div class="prose"><h2>A connected scholarly archive</h2><p>This independent repository presents article metadata from <a href="https://ajnm.samipubco.com/">AJNM’s publisher website</a>, with links to the original DOI and full-text PDF. It includes the seven published issues in Volumes 1 and 2, retrieved on 22 November 2026. Articles in press are outside this snapshot.</p><h2>Source and reuse</h2><p>Article titles, authors, abstracts, keywords, dates, pagination and DOI are derived from the publisher’s article pages. PDF links point to archived copies of the published files. Each record includes its original source URL and retrieval date. The publisher describes published articles as <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; consult each original article for specific credits and third-party material. Text has been converted to plain text for display; scholarly content has not been rewritten.</p><h2>Coverage and preservation</h2><p>Counts on this site are calculated from imported records, rather than copied from changing journal statistics. The repository hosts copies of the published PDFs alongside the article records. Original publisher records and DOIs remain linked. This archive is not a guaranteed long-term preservation service.</p><h2>Corrections</h2><p>For changes to the scholarly record, use the <a href="https://ajnm.samipubco.com/journal/contact.us">publisher contact page</a>. Update this repository only after checking the source record.</p></div>''',active='About')
page('404.html','Page not found','<h1>Page not found</h1><p>This record may have moved. Return to the repository home address or use the archive navigation.</p>')
(OUT/'.nojekyll').touch()
(OUT/'data').mkdir(exist_ok=True)
(OUT/'data/articles.json').write_text(json.dumps(A,ensure_ascii=False,indent=2),encoding='utf-8')
paths = ['', 'archives.html', 'articles.html', 'about.html', 'search.html',
         *(issuepath(key) for key in keys), *(f"articles/{a['id']}.html" for a in ordered)]
entries = ''.join(f'  <url><loc>{E(url)}</loc></url>\n' for url in (f'{BASE}/{path}' for path in paths))
(OUT / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + entries + '</urlset>\n', encoding='utf-8')
(OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n', encoding='utf-8')
print(f'Built {len(A)} articles, {len(groups)} issues in {OUT}')
