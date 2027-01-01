#!/usr/bin/env python3
import re, pathlib, sys
root = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()
md = sorted(root.rglob("*.md"))
pat = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
ext, local, bad = [], 0, []
for f in md:
    if any(p in f.parts for p in (".git","node_modules",".venv")): continue
    text = f.read_text(encoding="utf-8")
    for m in pat.finditer(text):
        t = m.group(1)
        if t.startswith(("http://","https://","mailto:")):
            ext.append((f, t)); continue
        if t.startswith("#"):
            anchor=t[1:].lower()
            slug = re.sub(r'[^a-z0-9 -]','',text.lower())
            slugs = set(re.sub(r'[^a-z0-9 _-]','',line.lower()).replace(' ','-') for line in text.splitlines() if line.startswith('#'))
            if anchor not in slugs: bad.append((f,"anchor",t))
            continue
        target = (f.parent / t.split('#')[0]).resolve()
        if not target.exists():
            bad.append((f,"missing",t))
        else:
            local += 1
print(f"markdown files: {len(md)}, local links checked: {local}, external links: {len(ext)}")
if bad:
    print("BROKEN:")
    for f,k,t in bad: print(f"  {f.relative_to(root)} -> {k}: {t}")
    sys.exit(1)
print("all local links and images resolve")
