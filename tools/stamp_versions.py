"""Cache-busting: stamp the map scripts with a fingerprint of their contents.

Run last in every build. The ?v= stamp changes whenever any map data or map code
changes, so browsers fetch the fresh files instead of reusing an old copy."""
import glob, hashlib, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
LOADER = "assets/map-loader.js"
FILES = sorted(glob.glob("assets/map/*.js")) + ["assets/map.js"]

h = hashlib.sha256()
for f in FILES:
    h.update(f.encode()); h.update(open(f, "rb").read())
loader = open(LOADER, encoding="utf-8").read()
h.update(re.sub(r'var V = "[^"]*";', "", loader).encode())
v = h.hexdigest()[:10]

new = re.sub(r'var V = "[^"]*";', f'var V = "{v}";', loader, count=1)
if new != loader:
    open(LOADER, "w", encoding="utf-8").write(new)
n = 0
for p in glob.glob("**/*.html", recursive=True):
    s = open(p, encoding="utf-8").read()
    t = re.sub(r"(map-loader\.js)\?v=[0-9a-z]+", rf"\1?v={v}", s)
    if t != s:
        open(p, "w", encoding="utf-8").write(t); n += 1
print(f"map files stamped v={v}; {n} pages updated")
