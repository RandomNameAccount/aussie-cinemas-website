#!/usr/bin/env python3
"""Publish accepted member memories from the moderation page's download.

  usage   python3 tools/import_member_stories.py ~/Downloads/member-stories-2027-01-15.json
          then  python3 tools/build_genuine.py   (rebuilds the pages, with the Memories sections)

The download ("Download stories for the editor" on moderation.html#stories) holds every accepted or published
story. This tool:
  * writes assets/data/member-stories.json: the memories to show, each attached to an existing cinema,
    archive or research-lead page. The file is replaced each time, so a story a member withdrew, or a moderator
    declined, drops off the site at the next update.
  * writes a review report to private/ (git-ignored): identification requests, offers of material and memories
    that can't be shown yet (no cinema page attached, or the page no longer exists), for follow-up.
  * prints the stories that are new, so the moderator can mark them "published" after the site updates.

Only the text a moderator approved, the cinema page, the "about when" and the credit the member chose are
published. Keep the downloaded file out of the repository (it is public): leave it in Downloads or private/.
"""
import json, os, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OUT = "assets/data/member-stories.json"
FOLDER = {"record": "cinemas", "archive": "archive", "lead": "leads"}

if len(sys.argv) != 2:
    sys.exit(__doc__)
src = json.load(open(sys.argv[1], encoding="utf-8"))
if not isinstance(src, dict) or "stories" not in src:
    sys.exit("That file isn't a stories download from the moderation page (expected member-stories-<date>.json).")
old = {s["id"]: s for s in json.load(open(OUT, encoding="utf-8"))} if os.path.exists(OUT) else {}
today = date.today().isoformat()

def page(s):
    return f'{FOLDER.get(s.get("target_type"), "?")}/{s.get("target_id")}.html'

def redirected(path):
    """A merged research lead's old page redirects; follow it to the kept record."""
    if not os.path.exists(path):
        return None
    head = open(path, encoding="utf-8").read(600)
    if 'http-equiv="refresh"' not in head:
        return path
    import re
    m = re.search(r'url=([^"]+)"', head)
    return os.path.normpath(os.path.join(os.path.dirname(path), m.group(1))) if m else None

publish, follow_up, problems = [], [], []
remove = set(src.get("remove", []))
for s in src["stories"]:
    if s["id"] in remove or s.get("status") not in ("accepted", "published"):
        continue
    if s.get("kind") != "memory":
        follow_up.append(s); continue
    text = (s.get("text") or "").strip()
    if len(text) < 20:
        problems.append((s, "the text to publish is empty or too short")); continue
    if not s.get("target_id"):
        problems.append((s, "no cinema page attached: attach one on the moderation page and download again")); continue
    path = redirected(page(s))
    if not path:
        problems.append((s, f"the page {page(s)} doesn't exist")); continue
    folder, pid = path.split("/")[0], os.path.basename(path)[:-5]
    ttype = {v: k for k, v in FOLDER.items()}[folder]
    publish.append({"id": s["id"], "target_type": ttype, "target_id": pid, "text": text, "credit": s.get("credit") or None,
                    "when_text": s.get("when_text") or None, "added": old.get(s["id"], {}).get("added", today)})

publish.sort(key=lambda s: (s["target_type"], s["target_id"], s["added"], s["id"]))
json.dump(publish, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
new = [s for s in publish if s["id"] not in old]
gone = [i for i in old if i not in {s["id"] for s in publish}]

os.makedirs("private", exist_ok=True)
rep = f"private/stories-review-{today}.md"
with open(rep, "w", encoding="utf-8") as f:
    f.write(f"# Member stories: review report {today}\n\nFrom `{os.path.basename(sys.argv[1])}`. Private: do not commit or share.\n\n")
    f.write(f"- Memories to publish: {len(publish)} ({len(new)} new)\n- Taken off the site: {len(gone)}\n"
            f"- For follow-up: {len(follow_up)}\n- Can't be shown yet: {len(problems)}\n\n")
    f.write("## New memories: mark these published on the moderation page after the site updates\n\n")
    f.writelines(f"- {s['id']} → {FOLDER[s['target_type']]}/{s['target_id']}.html\n" for s in new) if new else f.write("None.\n")
    f.write("\n## Taken off the site (withdrawn or declined)\n\n")
    f.writelines(f"- {i}\n" for i in gone) if gone else f.write("None.\n")
    f.write("\n## Follow-up: identification requests and offers of material (never published as stories)\n\n")
    for s in follow_up:
        f.write(f"### {s['kind']}: {s.get('target_name') or s.get('place') or 'place not given'}\n\n"
                f"- Story id {s['id']}, sent {s.get('created_at', '')[:10]}, about: {s.get('when_text') or 'not given'}\n"
                f"- Material: {', '.join(s.get('materials') or []) or 'none listed'} · rights: {s.get('rights')}\n"
                f"- Contact the member through the moderation page (note to the member).\n\n> " + (s.get("text") or "").replace("\n", "\n> ") + "\n\n")
    if not follow_up:
        f.write("None.\n")
    f.write("\n## Can't be shown yet\n\n")
    f.writelines(f"- {s['id']} ({s.get('target_name') or s.get('place') or '?'}): {why}\n" for s, why in problems) if problems else f.write("None.\n")

print(f"{len(publish)} memories ready to publish ({len(new)} new, {len(gone)} taken off); "
      f"{len(follow_up)} for follow-up; {len(problems)} can't be shown yet. Report: {rep}")
print("Next: python3 tools/build_genuine.py, check the pages, then publish the update.")
