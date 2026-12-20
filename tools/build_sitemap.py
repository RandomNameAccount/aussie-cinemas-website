#!/usr/bin/env python3
"""Write sitemap.xml for search engines.

Lists every published page that search engines may index: pages with a robots noindex tag
(the whole prototype today, and merged-record redirect pages always) are left out.
While every page is noindex, no sitemap is written and any old sitemap.xml is removed.

  BASE   the site's public address (filmcinemas.au once the domain is connected)
Run by tools/build_genuine.py, before the cache-busting stamp. Robots.txt points to the sitemap at launch.
"""
import glob, os, re
from datetime import date

BASE = os.environ.get("FCA_BASE", "https://filmcinemas.au/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SKIP_DIRS = ("research/", "tools/", "supabase/")
NOINDEX = re.compile(r'<meta name="robots" content="[^"]*noindex', re.I)

urls = []
for p in sorted(glob.glob("**/*.html", recursive=True)):
    if p.startswith(SKIP_DIRS) or p == "404.html":
        continue
    head = open(p, encoding="utf-8").read(4000)
    if NOINDEX.search(head):
        continue
    urls.append(BASE + ("" if p == "index.html" else p))

if not urls:
    if os.path.exists("sitemap.xml"):
        os.remove("sitemap.xml")
    print("sitemap: every page is noindex (prototype), so no sitemap.xml is published")
else:
    today = date.today().isoformat()
    body = "".join(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    open("sitemap.xml", "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")
    print(f"sitemap.xml written: {len(urls)} pages")
