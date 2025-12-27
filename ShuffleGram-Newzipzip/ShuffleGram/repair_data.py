#!/usr/bin/env python3
"""
repair_data.py

Usage:
    python repair_data.py "data.json"

This script attempts to repair a corrupted JSON file conservatively and
writes a repaired file named `data_repaired.json` in the same folder.
Always keep the original backup.
"""
import sys, os, json, re

def safe_write(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)

def try_load(text):
    try:
        return json.loads(text)
    except Exception as e:
        return None

def conservative_fixes(text):
    s = text

    # 1) Remove common BOMs / non-printable control chars
    s = s.replace('\ufeff', '')
    s = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s)

    # 2) Remove JavaScript-style comments // ... and /* ... */
    s = re.sub(r"//.*?$", "", s, flags=re.MULTILINE)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.DOTALL)

    # 3) Remove trailing commas before } or ]
    s = re.sub(r",\s*(\}|\])", r"\1", s)

    # 4) Replace single-quoted JSON-like strings with double quotes
    #    but only for values (a conservative heuristic)
    s = re.sub(r"(?P<prefix>[:\s,\[])\s*'([^'\\]*(?:\\.[^'\\]*)*)'\s*(?=[,\}\]])",
               lambda m: m.group('prefix') + '"' + m.group(2).replace('"', '\\"') + '"', s)

    # 5) Quote simple unquoted keys:  key:  ->  "key":
    #    This is risky for some cases, but we try to do only "safe" keys (alphanum and _)
    s = re.sub(r'([\{\s,])([A-Za-z0-9_+-]{1,50})\s*:', lambda m: m.group(1) + '"' + m.group(2) + '":', s)

    return s

def extract_object_by_key(text, key):
    """Attempt to extract JSON object text for "key": { ... } by simple brace matching."""
    m = re.search(r'"' + re.escape(key) + r'"\s*:\s*\{', text)
    if not m:
        m = re.search(r'\b' + re.escape(key) + r'\b\s*:\s*\{', text)
        if not m:
            return None
    start = m.end() - 1
    depth = 0
    i = start
    L = len(text)
    while i < L:
        ch = text[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return text[start:i+1]
        i += 1
    return None

def salvage_top_level(text):
    # Attempt to build a minimal JSON with keys we expect: users, posts, reports, admins
    keys = ["users", "posts", "reports", "admins", "referrals"]
    salvage = {}
    for k in keys:
        obj_text = extract_object_by_key(text, k)
        if obj_text:
            # Try to load the object after conservative fixes
            fixed = conservative_fixes('{"tmp":' + obj_text + '}')
            try:
                loaded = json.loads(fixed)
                salvage[k] = loaded.get("tmp")
                continue
            except:
                # try smaller attempts: remove trailing commas in region
                obj_text2 = re.sub(r",\s*(\}|\])", r"\1", obj_text)
                try:
                    salvage[k] = json.loads(obj_text2)
                    continue
                except:
                    salvage[k] = None
        else:
            salvage[k] = None
    return salvage

def main():
    if len(sys.argv) < 2:
        print("Usage: python repair_data.py data.json")
        return
    path = sys.argv[1]
    if not os.path.exists(path):
        print("File not found:", path)
        return
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    # Try direct load
    try:
        obj = json.loads(text)
        print("File parsed OK — no repair needed.")
        out = os.path.join(os.path.dirname(path), "data_repaired.json")
        safe_write(out, obj)
        print("Saved copy to", out)
        return
    except Exception as e:
        print("Initial JSON load failed:", e)

    # Apply conservative fixes and try again
    fixed1 = conservative_fixes(text)
    obj = try_load(fixed1)
    if obj is not None:
        out = os.path.join(os.path.dirname(path), "data_repaired.json")
        safe_write(out, obj)
        print("Conservative fixes succeeded. Saved repaired JSON to", out)
        return

    # If still failing, try to salvage by extracting main objects
    print("Conservative fixes failed — attempting partial salvage of main objects (users, posts, ...).")
    salvage = salvage_top_level(text)

    rebuilt = {}
    # Prefer salvage pieces if successfully parsed, otherwise create empty placeholders
    rebuilt["users"] = salvage.get("users") if salvage.get("users") else {}
    rebuilt["posts"] = salvage.get("posts") if salvage.get("posts") else {}
    rebuilt["reports"] = salvage.get("reports") if salvage.get("reports") else {}
    rebuilt["admins"] = salvage.get("admins") if salvage.get("admins") else []
    rebuilt["referrals"] = salvage.get("referrals") if salvage.get("referrals") else {}

    out = os.path.join(os.path.dirname(path), "data_repaired.json")
    safe_write(out, rebuilt)
    print("Partial salvage finished. A minimal repaired file was written to", out)
    print("PLEASE check it manually before using it in production.")
    print("If many fields show 'null' or empty, you may need a targeted manual repair.")

if __name__ == "__main__":
    main()