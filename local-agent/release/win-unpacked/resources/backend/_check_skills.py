import sys, json
from collections import Counter
sys.path.insert(0, ".")
import config
config.init_dirs()
from services.skill_loader import skill_loader

skills = skill_loader.list_skills()
print(f"Total skills: {len(skills)}")

names = [s["name"] for s in skills]
dupes = {k: v for k, v in Counter(names).items() if v > 1}
print(f"Duplicates: {dupes}" if dupes else "No duplicates")

total_content = sum(len(s.get("content", "")) for s in skills)
print(f"Content size: {total_content / 1024:.1f} KB")

for s in skills:
    s.pop("content", None)
j = json.dumps(skills, ensure_ascii=False)
print(f"Without content: {len(j) / 1024:.1f} KB")

# Check for special chars in names
for s in skills:
    name = s["name"]
    if any(ord(c) < 32 or ord(c) > 126 and ord(c) < 0x4e00 for c in name if ord(c) > 127):
        print(f"WARN: special chars in name: {name}")

print("OK")
