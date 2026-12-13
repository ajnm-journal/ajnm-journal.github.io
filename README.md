# Advanced Journal of Nanochemistry and Medicine — Archive (2025–2026)

Sami Publishing Company publishes the AJNM archive on GitHub Pages. It covers **43 articles across seven issues**, with 24 articles in Volume 1 (2025) and 19 in Volume 2 (2026).

[Browse the AJNM archive](https://ajnm-journal.github.io/)

## Deploy

GitHub Pages publishes the **`main` branch from `/docs`**. Run the following from the repository root before committing regenerated files.

```sh
python scripts/build.py
python scripts/validate.py
```

## Included

| Path | Contents |
| --- | --- |
| [docs/articles/](docs/articles/) | Individual article pages and the original public PDF paths |
| [docs/assets/pdf/](docs/assets/pdf/) | Full-text PDFs linked from article pages and `citation_pdf_url` |
| [docs/issues/](docs/issues/) | Seven issue pages |
| [docs/articles.html](docs/articles.html) and [docs/search.html](docs/search.html) | The article directory and archive-wide search |
| [data/articles.json](data/articles.json) and [docs/data/articles.json](docs/data/articles.json) | Source records and public metadata |
| [docs/sitemap.xml](docs/sitemap.xml) and [docs/robots.txt](docs/robots.txt) | Crawl configuration and 55 public page URLs |
| [scripts/](scripts/) | Archive generation and validation scripts |

Article pages include author and citation metadata, a DOI link, a link to the publisher, and navigation to adjacent articles in the same issue.

## Pagination corrections

| Manuscript | Volume and issue | Verified pages |
| --- | --- | --- |
| [AJNM-2507-1000](docs/articles/227939.html) | Vol. 1, Issue 1 | 30–50 |
| [AJNM-2507-1008](docs/articles/230010.html) | Vol. 1, Issue 2 | 124–132 |

## PDF provenance

The archive hosts copies of the publisher PDFs. The repository records corrections to embedded titles and author names, removal of obsolete template text, and the pagination corrections above. The build copies each archive PDF from `docs/articles/` to `docs/assets/pdf/` byte for byte, keeping both public paths available.

## Quality assurance

The validator checks article metadata, issue membership, adjacent article links, matching PDF copies, canonical URLs, and sitemap coverage. To compare the deployed archive with a local build, run:

```sh
python scripts/validate.py --live
```

The last full deployment audit checked **146 public files**, including all 43 article PDFs at both public paths.

[EJST reference archive](https://ejst-journal.github.io/)
