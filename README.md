# Advanced Journal of Nanochemistry and Medicine archive

Static article archive published by Sami Publishing Company on GitHub Pages from `main /docs`. The archive uses the [EJST archive](https://ejst-journal.github.io/) as a reference for article citation metadata, PDF paths, and sitemap coverage.

Run `python scripts/build.py` and `python scripts/validate.py` to regenerate and check the archive. Article records live in `data/articles.json`. PDF inputs under `docs/articles/` also serve the original public URLs. The build copies them byte for byte to `docs/assets/pdf/` for the article pages and citation metadata.

Run `python scripts/validate.py --live` after deployment to check the published sitemap, article pages, and both public PDF paths against the local build. Article pages link to the previous and next article in the same issue.
