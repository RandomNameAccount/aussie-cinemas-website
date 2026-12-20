#!/usr/bin/env python3
"""Turn accepted member suggestions into an editor's review checklist.

  usage   python3 tools/import_member_updates.py ~/Downloads/accepted-member-updates-2027-01-15.json

The download ("Download accepted suggestions" on moderation.html#updates) holds the suggestions a moderator
accepted. This tool does not change any record by itself: archive records only change after an editor has
checked the evidence and the owner has signed off. It writes private/updates-review-<date>.md (git-ignored),
with, for each suggestion, what the archive says now next to what the member suggests, their evidence and a
checklist. The editor then makes the changes in the staging data (or asks Claude to), rebuilds the site with
tools/build_genuine.py, and the moderator marks each suggestion "applied".

Keep the downloaded file out of the repository (it is public): leave it in Downloads or private/.
"""
import glob, json, os, re, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
TOPIC = {"location": "Where it stood", "name": "Name", "dates": "Dates", "today": "What's there today",
         "description": "Description", "other": "Something else"}
BASIS = {"worked": "worked there", "visited": "went there", "family": "family history", "research": "own research",
         "document": "a document, newspaper or photo", "other": "other"}
FOLDER = {"record": "cinemas", "archive": "archive", "lead": "leads"}

if len(sys.argv) != 2:
    sys.exit(__doc__)
rows = json.load(open(sys.argv[1], encoding="utf-8"))
if not isinstance(rows, list):
    sys.exit("That file isn't an accepted-suggestions download from the moderation page.")

# what the archive says now
LEADS = {}
for f in glob.glob("assets/data/leads-*.json"):
    for l in json.load(open(f, encoding="utf-8")):
        LEADS[l["id"]] = l
ARCHIVE = {a["id"]: a for a in json.load(open("assets/data/archive-listings.json", encoding="utf-8"))} \
    if os.path.exists("assets/data/archive-listings.json") else {}
raw = open("assets/map/cinema-sites.js", encoding="utf-8").read()
SITES = {s["id"]: s for s in json.loads(raw[raw.index("window.APA_SITES = ") + 19:].strip().rstrip(";"))["sites"]}

def now_says(t, i):
    if t == "lead" and i in LEADS:
        l = LEADS[i]
        lines = [f"Name: {l['name']}" + (f" (also {'; '.join(l['aliases'])})" if l.get("aliases") else ""),
                 f"Address: {l.get('address') or 'not recorded'}, {l.get('locality')} {l.get('state')}",
                 f"Status: {l.get('statusNote') or l.get('status')}"]
        lines += [f"{k}: {v}" for k, v in l.get("facts", [])]
        return lines, f"assets/data/leads-*.json (id {i})"
    if t == "archive" and i in ARCHIVE:
        a = ARCHIVE[i]
        return [f"{k}: {v}" for k, v in a.items() if isinstance(v, (str, int)) and k not in ("id",)][:12], "assets/data/archive-listings.json"
    if t == "record" and i in SITES:
        s = SITES[i]
        return [f"{k}: {v}" for k, v in s.items() if isinstance(v, (str, int)) and k not in ("id", "lat", "lng", "lon")][:12], \
            "the record's research write-up (tools/build_genuine.py inputs)"
    return ["(no current record found: check the id, or this is a new cinema)"], "new record"

today = date.today().isoformat()
os.makedirs("private", exist_ok=True)
rep = f"private/updates-review-{today}.md"
with open(rep, "w", encoding="utf-8") as f:
    f.write(f"# Member suggestions: editor's review {today}\n\nFrom `{os.path.basename(sys.argv[1])}`. Private: do not commit or share. "
            f"Nothing here has changed the archive yet.\n\n{len(rows)} accepted suggestion(s).\n\n")
    for n, x in enumerate(rows, 1):
        t, i = x.get("target_type"), x.get("target_id")
        page = f"{FOLDER[t]}/{i}.html" if t in FOLDER and i else "(new cinema)"
        lines, where = now_says(t, i)
        f.write(f"## {n}. {x.get('target_name')} ({t}) · {page}\n\n")
        f.write(f"Suggestion id `{x['id']}` · sent {str(x.get('created_at', ''))[:10]} · about: {', '.join(TOPIC.get(k, k) for k in x.get('topics', []))} · "
                f"basis: {BASIS.get(x.get('basis'), x.get('basis'))}" + (f" · credit: {x['author_name']}" if x.get("author_name") else "") + "\n\n")
        f.write("**The archive says now**\n\n" + "".join(f"- {l}\n" for l in lines) + f"\n_Edit in: {where}_\n\n")
        f.write("**The member suggests**\n\n> " + (x.get("details") or "").replace("\n", "\n> ") + "\n\n")
        if x.get("address") or x.get("locality") or x.get("state"):
            f.write(f"- Address given: {', '.join(v for v in (x.get('address'), x.get('locality'), x.get('state')) if v)}\n")
        if x.get("source_url") or x.get("source_note"):
            f.write(f"- Source: {' · '.join(v for v in (x.get('source_url'), x.get('source_note')) if v)}\n")
        if x.get("moderator_note") or x.get("review_note"):
            f.write(f"- Moderator's note: {x.get('review_note') or x.get('moderator_note')}\n")
        f.write("\n**Checklist**\n\n- [ ] Evidence checked against an independent source\n- [ ] Change made in the staging data, with the source cited\n"
                "- [ ] A new or moved map pin uses official address data (owner's rule)\n- [ ] Owner signed off\n"
                "- [ ] Site rebuilt (tools/build_genuine.py) and published\n- [ ] Marked \"applied\" on the moderation page\n\n")
print(f"{len(rows)} accepted suggestion(s) written to {rep}. Nothing in the archive has changed.")
