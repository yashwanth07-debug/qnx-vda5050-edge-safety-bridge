#!/usr/bin/env python3
import re, pathlib, json, sys
root = pathlib.Path(".").resolve()
patterns = {
 "github_token": r"gh[pousr]_[A-Za-z0-9]{20,}",
 "github_pat": r"github_pat_[A-Za-z0-9_]{20,}",
 "aws_key": r"AKIA[0-9A-Z]{16}",
 "aws_secret": r"(?i)aws_secret_access_key\s*[:=]\s*['\"]?[A-Za-z0-9/+=]{30,}",
 "openai_key": r"sk-[A-Za-z0-9_-]{20,}",
 "google_api_key": r"AIza[0-9A-Za-z\-_]{35}",
 "slack_token": r"xox[abprs]-[A-Za-z0-9-]{10,}",
 "private_key_block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
 "ssh_password": r"(?i)password\s*[:=]\s*['\"][^'\"]{6,}['\"]",
 "bearer_literal": r"(?i)bearer\s+[A-Za-z0-9._-]{20,}",
 "jwt": r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}",
 "env_file_ref": r"^\.env$",
 "personal_email": r"[A-Za-z0-9._%+-]+@(?:gmail|yahoo|outlook|hotmail|protonmail)\.[a-z]{2,}",
 "devpost_account": r"devpost\.com/submit-to|\bdevpost\b.*account",
}
hits=[]
count=0
for p in sorted(root.rglob("*")):
    if not p.is_file(): continue
    if any(x in p.parts for x in (".git","__pycache__","node_modules")): continue
    if p.name == "secret-scan.py": continue  # this file contains the patterns themselves
    count+=1
    if p.suffix.lower() in {".png",".jpg",".jpeg",".zip",".gz"}: continue
    try: text=p.read_text(encoding="utf-8")
    except Exception: 
        try: text=p.read_bytes().decode("latin-1")
        except Exception: continue
    for label,pat in patterns.items():
        for m in re.finditer(pat, text):
            line = text[:m.start()].count("\n")+1
            hits.append((str(p.relative_to(root)), line, label, m.group(0)[:40]))
print(json.dumps({"files_scanned":count,"matches":hits}, indent=1))
sys.exit(1 if hits else 0)
