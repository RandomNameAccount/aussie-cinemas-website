#!/usr/bin/env python3
"""Export the Victorian master database (research/vic/vic-master.json) to the website's research-lead format
(assets/data/leads-vic.json), and add Victorian towns to the approximate-location gazetteer.

Every Victorian entry is published to staging as a research lead awaiting editorial review. Records that are the
same venue as an existing website record are not exported (the record already covers them). Facts carry their source;
nothing is filled in that a source does not state.
"""
import json, os, re, unicodedata
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
STATE = os.environ.get("FCA_STATE", "VIC").upper()
M = json.load(open(f"research/{STATE.lower()}/{STATE.lower()}-master.json", encoding="utf-8"))["records"]
HDB = {"VIC": "Victorian Heritage Database", "NSW": "NSW State Heritage Inventory", "QLD": "Queensland Heritage Register"}[STATE]
OUT = {"VIC": "assets/data/leads-vic.json"}.get(STATE, f"assets/data/leads-{STATE.lower()}-expansion.json")
MONTHS = "January February March April May June July August September October November December".split()

def nice_date(d):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", d or "")
    if not m: return ""
    y, mo, da = m.groups()
    if mo == "01" and da == "01": return y                      # CAARP uses 1 January when only the year is known
    return f"{int(da)} {MONTHS[int(mo) - 1]} {y}"

def basis(r):
    srcs = [s["source"] for s in r["sources"]]
    n = len(set(srcs))
    if r["evidence"] == "heritage register names the place":
        return f"A heritage listing ({HDB}) names this place, and the other details come from the sources listed below. Nothing has been checked by an editor yet."
    if n >= 2:
        return f"Recorded independently by {' and '.join(sorted(set(srcs)))}, which agree on the name and place. Dates and other details are as those sources give them and are not yet checked."
    if "CAARP" in srcs:
        return "Recorded in the CAARP research database (Cinema and Audience Research Project), usually from directory and newspaper listings. Not yet checked against a second source."
    if "Cinema Treasures" in srcs:
        return "Listed on Cinema Treasures, a volunteer-edited directory. Needs a primary source for this venue."
    return f"Named in the {HDB}; film exhibition and dates are not yet checked."

def summary(r):
    """One or two plain sentences written from the structured facts (no source text is copied)."""
    kind = {"drive-in": "drive-in", "open-air": "open-air picture venue", "hall": "hall used for film screenings", "theatre": "theatre that screened films"}.get(r["type"], "cinema")
    where = f" at {r['address']}" if r["address"] else ""
    loc = r["locality"] or r.get("locality_note") or ""
    s1 = f"{r['name']} was a {kind}{where}{', ' + loc if loc else ''}."
    if r["status"] == "operating":
        s1 = f"{r['name']} is a {kind}{where}{', ' + loc if loc else ''}, listed as operating."
    out_ = [s1]
    if r["first_listed"] and r["last_listed"]:
        out_.append(f"CAARP lists it from {nice_date(r['first_listed'])} to {nice_date(r['last_listed'])}.")
    elif r["first_listed"]:
        out_.append(f"CAARP first lists it in {nice_date(r['first_listed'])}.")
    if r["capacity"]:
        cap = r["capacity"]
        out_.append(f"Recorded capacity: {cap}." if "car" in cap else f"Recorded capacity: {int(cap):,} seats." if cap.isdigit() else f"Recorded capacity: {cap}.")
    if r["aliases"]:
        out_.append(f"Also known as {', '.join(r['aliases'][:3])}{' and others' if len(r['aliases']) > 3 else ''}.")
    return " ".join(out_)

# earlier leads of this state with no sources at all ("reconstructed from earlier research notes"): a sourced expansion
# record of the same venue replaces them, and the old lead page redirects to the new one
SHELL_F = f"assets/data/leads-{STATE.lower()}.json" if STATE != "VIC" else ""
SHELLS = {l["id"]: l for l in (json.load(open(SHELL_F, encoding="utf-8")) if SHELL_F and os.path.exists(SHELL_F) else [])
          if not l.get("sources") and not l.get("facts")}
SUPERSEDE = {}
_red0 = json.load(open("assets/data/lead-redirects.json", encoding="utf-8")) if os.path.exists("assets/data/lead-redirects.json") else {}
SHELL_TARGETS = {v[:-5] for k, v in _red0.items() if k.startswith(f"{STATE.lower()}-r2-")}   # records that already replaced an earlier lead
out = []
for r in M:
    old = (r.get("existing_record") or "")[5:] if (r.get("existing_record") or "").startswith("lead:") else ""
    one_of_several = old in SHELLS and re.search(r"\b(first|second|third|replacement|original|outdoor|indoor|later|earlier|new|old)\b", SHELLS[old]["name"], re.I)
    if r.get("existing_match") == "same venue" and old in SHELLS and (one_of_several or r["fca_id"].lower() in SHELL_TARGETS):
        r["existing_match"] = "possible, check"      # the earlier lead names one of several buildings: an editor decides which
    if r.get("existing_match") == "same venue" and old in SHELLS and old not in SUPERSEDE:
        SUPERSEDE[old] = r["fca_id"].lower()
        on = SHELLS[old]["name"]
        if on and on.lower() not in {x.lower() for x in [r["name"]] + r["aliases"]}:
            r["aliases"] = r["aliases"] + [on]
    elif r.get("existing_match") == "same venue":
        continue                                   # already on the site as a record, archive listing or research lead
    facts = []
    if r["first_listed"]:
        facts.append(["Opened", f"{nice_date(r['first_listed'])} (first listing in CAARP, not verified)"])
    if r["last_listed"]:
        facts.append(["Closed", f"{nice_date(r['last_listed'])} (last listing in CAARP, not verified)"])
    if r["capacity"]:
        facts.append(["Capacity", f"{r['capacity']}{'' if 'car' in r['capacity'] else ' seats'} (as recorded by {('CAARP' if any(s['source']=='CAARP' for s in r['sources']) else 'Cinema Treasures')})"])
    if r["screens"] and r["screens"] not in ("", "1"):
        facts.append(["Screens", r["screens"]])
    if r.get("style"):
        facts.append(["Architectural style", r["style"] + " (Cinema Treasures)"])
    if r.get("architects"):
        facts.append(["Architects", r["architects"] + " (Cinema Treasures)"])
    if r["operators"]:
        facts.append(["Operators", ", ".join(r["operators"]) + " (Cinema Treasures)"])
    for h in r["heritage"]:
        ref = h.get("vhr") or h.get("ho") or ""
        facts.append(["Heritage listing", f"{h['listing']}{' ' + ref if ref else ''}" + ("" if h["listing"] == HDB else f" ({HDB})")])
    if r["other_addresses"]:
        facts.append(["Other addresses recorded", "; ".join(r["other_addresses"][:4])])
    conflicts = []
    if r.get("existing_match") == "possible, check":
        er = r["existing_record"]
        er_txt = f"the earlier research lead '{SHELLS[er[5:]]['name']}'" if er.startswith("lead:") and er[5:] in SHELLS else f"the website entry '{er}'"
        conflicts.append(f"May be the same venue as, or closely linked to, {er_txt}; an editor needs to check.")
    if len(r["other_addresses"]) >= 1:
        conflicts.append("The sources give more than one address.")
    sources = []
    for s in r["sources"]:
        lab = {"CAARP": f"CAARP venue {s['id']} (CC BY-NC-SA 3.0)", "Cinema Treasures": f"Cinema Treasures theatre {s['id']}",
               "Victorian Heritage Database": f"Victorian Heritage Database place {s['id']}",
               "NSW State Heritage Inventory": f"NSW State Heritage Inventory, {('State Heritage Register item ' + s['id'][4:]) if s['id'].startswith('SHR-') else 'local heritage listing'} (search by name; CC BY 4.0, © State Government of NSW and Heritage NSW)",
               "Queensland Heritage Register": f"Queensland Heritage Register, place {s['id'][4:]} (CC BY 4.0, © State of Queensland)",
               "NSW discovery batch 01": f"NSW discovery batch 01, {s['id']} (catalogue reference)"}[s["source"]]
        sources.append({"label": lab, "url": s["url"]})
    for ref in r.get("caarp_refs", [])[:4]:
        sources.append({"label": "Cited by CAARP: " + ref[:180], "url": ""})
    status_word = {"operating": "Operating cinema", "repurposed": "Building survives (heritage-listed)", "closed": "Closed or not stated"}[r["status"]]
    out.append({
        "aliases": r["aliases"][:8], "address": r["address"], "type": r["type"] if r["type"] != "cinema" else "",
        "facts": facts, "notes": [], "sources": sources, "conflicts": conflicts, "related": [],
        "nationalId": r["fca_id"], "candidateIds": [f"{s['source']}:{s['id']}" for s in r["sources"]],
        "id": r["fca_id"].lower(), "state": STATE, "name": r["name"],
        "locality": r["locality"] or (r.get("locality_note") or ""),
        "basis": basis(r), "published": os.environ.get("FCA_PUBLISHED", "staging, not published"),
        "status": r["status"], "statusNote": f"{status_word} ({r['status_basis'][0].lower() + r['status_basis'][1:] if not r['status_basis'].startswith(('Cinema Treasures', 'CAARP')) else r['status_basis']}; not verified)",
        "region": r["region"] or "", "postcode": r["postcode"],
        "level": r["proposed_level"], "levelReason": r.get("level_reason", ""), "review": r["review"],
        "summary": summary(r),
        "noApprox": False,                         # approximate town-centre markers (Matt, 28 Nov 2026: NSW too)
    })
out.sort(key=lambda l: l["id"])
# leads that existed in the previous export but are now merged: redirect their pages to where the venue now lives
prev = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else []
now_ids = {l["id"] for l in out}
RP = "assets/data/lead-redirects.json"
red = json.load(open(RP, encoding="utf-8")) if os.path.exists(RP) else {}
def target_for(old):
    keys = set(old.get("candidateIds", []))
    for r in M:
        if keys & {f"{s['source']}:{s['id']}" for s in r["sources"]}:
            if r.get("existing_match") == "same venue":
                e = r["existing_record"]
                return (f"{e[5:]}.html" if e.startswith("lead:") else f"../archive/{e[8:]}.html" if e.startswith("archive:") else f"../cinemas/{e}.html")
            if r["fca_id"].lower() in now_ids:
                return f"{r['fca_id'].lower()}.html"
    return None
for o in prev:
    if o["id"] not in now_ids and o["id"] not in red:
        t = target_for(o)
        if t:
            red[o["id"]] = t
        else:
            print("WARNING: no redirect target for", o["id"], o["name"])
for o, n_ in SUPERSEDE.items():
    red[o] = f"{n_}.html"
if SUPERSEDE:
    keep = [l for l in json.load(open(SHELL_F, encoding="utf-8")) if l["id"] not in SUPERSEDE]
    json.dump(keep, open(SHELL_F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(SUPERSEDE)} unsourced earlier leads replaced by sourced ones (old pages redirect)")
json.dump(dict(sorted(red.items())), open(RP, "w", encoding="utf-8"), indent=1)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# Victorian towns for approximate markers (GeoNames, CC BY 4.0), in the format build_approx.py reads
def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bst\.?\s", "saint ", s); s = re.sub(r"\bmt\.?\s", "mount ", s)
    s = s.replace("&", " and "); s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()
L = json.load(open("assets/data/au-localities.json", encoding="utf-8"))
want = {norm(l["locality"]) for l in out if l["locality"]}
add = 0
GF = f"research/{STATE.lower()}/geonames-{STATE.lower()}.json"
for pc, place, lat, lon in (json.load(open(GF, encoding="utf-8"))["rows"] if os.path.exists(GF) else []):
    k = norm(place)
    if k in want:
        key = k + "|" + STATE
        if key not in L or not any(x[2] == place and abs(x[0] - lat) < 1e-4 for x in L[key]):
            L.setdefault(key, []).append([lat, lon, place]); add += 1
# leads known only by postcode ("Sydney (postcode 2010)"): approximate marker at the centre of that postcode's localities
rows = json.load(open(GF, encoding="utf-8"))["rows"] if os.path.exists(GF) else []
for l in out:
    m_ = re.match(r"(.+) \(postcode (\d{4})\)$", l["locality"] or "")
    if not m_:
        continue
    pts = [(lat, lon) for pc, place, lat, lon in rows if pc == m_.group(2)]
    if pts:
        key = norm(l["locality"]) + "|" + STATE
        L[key] = [[round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5), f"postcode {m_.group(2)} area"]]
        add += 1
# a place name shared by several towns: use the one with the lead's postcode; failing that, the centre of the postcode area
import math
def km(a, b):
    return 6371 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * math.cos(math.radians(a[0])))
OTHER_CAPITALS = {"sydney", "melbourne", "brisbane", "perth", "adelaide", "hobart", "darwin", "canberra"} - {norm(CAPITAL) if "CAPITAL" in globals() else ""}
for l in out:
    loc, pc = l["locality"] or "", l.get("postcode") or ""
    if not loc or not pc or "postcode" in loc:
        continue
    c = L.get(norm(loc) + "|" + STATE)
    if c and not any(km(c[0][:2], x[:2]) > 10 for x in c[1:]):
        continue                                       # already unambiguous
    key = norm(loc) + " " + pc + "|" + STATE
    exact = [(lat, lon, place) for p_, place, lat, lon in rows if p_ == pc and norm(place) == norm(loc)]
    pts = [(lat, lon) for p_, place, lat, lon in rows if p_ == pc]
    if exact:
        L[key] = [list(exact[0])]; add += 1
    elif pts and norm(loc) not in OTHER_CAPITALS:
        L[key] = [[round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5), f"postcode {pc} area"]]; add += 1
json.dump(dict(sorted(L.items())), open("assets/data/au-localities.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(f"{len(out)} {STATE} research leads written to {OUT}; {add} locality points added")
