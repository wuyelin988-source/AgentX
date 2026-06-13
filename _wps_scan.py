import glob, os, re

src = r'F:\AgentX\_decompile\source\skills\builtin'

# === WPS ecosystem ===
wps_skills = ['wps_docs', 'wps365', 'dbsheet']
for skill in wps_skills:
    path = os.path.join(src, skill)
    if not os.path.exists(path):
        print(f'--- {skill} [NOT FOUND] ---')
        continue
    pyfiles = sorted(glob.glob(path + '/**/*.py', recursive=True))
    total_l = sum(len(open(f, encoding='utf-8', errors='replace').read().splitlines()) for f in pyfiles)
    print(f'--- {skill} ({len(pyfiles)} files, {total_l} lines) ---')
    for f in pyfiles:
        rel = f.replace(path, '')
        lc = len(open(f, encoding='utf-8', errors='replace').read().splitlines())
        print(f'  {rel}: {lc} lines')
    print()

# === kdocs import ===
kd = os.path.join(src, 'wps_docs', 'scripts')
if os.path.exists(kd):
    print(f'--- wps_docs/scripts/ ({len(os.listdir(kd))} items) ---')
    for item in sorted(os.listdir(kd)):
        ipath = os.path.join(kd, item)
        if os.path.isfile(ipath):
            sz = os.path.getsize(ipath)
            print(f'  {item}: {sz:,} bytes')
        else:
            subfiles = glob.glob(ipath + '/**/*.*', recursive=True)
            print(f'  {item}/ ({len(subfiles)} files)')
