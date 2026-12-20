#!/usr/bin/env python3
"""Add the "Memories" section to cinema, archive and research-lead pages.

  input   assets/data/member-stories.json   published member memories (written by tools/import_member_stories.py)
  output  cinemas/*.html, archive/*.html, leads/*.html   a Memories block at the end of each record's article,
          between <!-- MEMORIES:START --> and <!-- MEMORIES:END --> (replaced on every run)

Every page gets a short invitation to share a memory; pages with published memories list them, with the credit
the member chose. Run by tools/build_genuine.py after the record, archive and lead pages are written.
Memories are personal recollections checked by a moderator, not verified facts, and are labelled that way.
"""
import glob, html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
E = html.escape
DATA = "assets/data/member-stories.json"
STORIES = json.load(open(DATA, encoding="utf-8")) if os.path.exists(DATA) else []
FOLDER = {"record": "cinemas", "archive": "archive", "lead": "leads"}
SHARE_PARAM = {"record": "cinema", "archive": "archive", "lead": "lead"}
by_page = {}
for s in STORIES:
    by_page.setdefault(f'{FOLDER[s["target_type"]]}/{s["target_id"]}.html', []).append(s)
BLOCK = re.compile(r"\n?<!-- MEMORIES:START -->.*?<!-- MEMORIES:END -->", re.S)

def paras(text):
    parts = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    return "".join(f"<p>{E(p)}</p>" for p in parts)

def block(path, kind, pid, name):
    items = sorted(by_page.get(path, []), key=lambda s: s.get("added", ""))
    share = f'../share.html?{SHARE_PARAM[kind]}={pid}' + (f'&amp;place={E(name, quote=True)}' if kind != "record" else "")
    out = ['<!-- MEMORIES:START -->', '<h2 id="memories-title">Memories</h2>']
    if items:
        out.append('<p class="cite-meta">Shared by members of the public and checked by a volunteer moderator. '
                   'Memories are personal recollections, not verified facts.</p><ul class="site-memories">')
        for s in items:
            meta = " · ".join(x for x in (E(s["credit"]) if s.get("credit") else "A member of the public",
                                          f'about {E(s["when_text"])}' if s.get("when_text") else "") if x)
            out.append(f'<li id="memory-{E(s["id"][:8])}"><blockquote>{paras(s["text"])}</blockquote><p class="cite-meta">{meta}</p></li>')
        out.append("</ul>")
        out.append(f'<p><a href="{share}">Share your own memory of this cinema</a></p>')
    else:
        out.append(f'<p>Do you remember this cinema, or did you work there? <a href="{share}">Share your story</a>.</p>')
    out.append("<!-- MEMORIES:END -->")
    return "\n  ".join(out)

n = shown = 0
for kind, folder in FOLDER.items():
    for path in sorted(glob.glob(f"{folder}/*.html")):
        s = open(path, encoding="utf-8").read()
        if '<meta http-equiv="refresh"' in s[:600]:
            continue  # merged-record redirect page
        t = BLOCK.sub("", s)
        i = t.rfind("</article>", 0, t.rfind("</main>"))
        if i < 0:
            continue
        m = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)
        name = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""
        pid = os.path.basename(path)[:-5]
        t = t[:i] + "  " + block(path, kind, pid, name) + "\n  " + t[i:]
        if t != s:
            open(path, "w", encoding="utf-8").write(t)
        n += 1
        shown += len(by_page.get(path, []))
missing = [p for p in by_page if not os.path.exists(p)]
print(f"memories: {shown} published on {sum(1 for p in by_page if os.path.exists(p))} pages; invitation on {n} pages"
      + (f"; {len(missing)} not shown (page no longer exists: {', '.join(missing)})" if missing else ""))
