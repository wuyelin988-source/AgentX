import glob, os

src = r'F:\AgentX\_decompile\source'

# === 1. Python file count ===
py_files = glob.glob(src + '/**/*.py', recursive=True)
total_lines = sum(len(open(f, encoding='utf-8', errors='replace').read().splitlines()) for f in py_files)
print("=== 1. Python files ===")
print(f"Total .py files: {len(py_files)}")
print(f"Total lines: {total_lines}")

# === 2. Route modules ===
routes = sorted(glob.glob(src + '/routes/*.py'))
print("\n=== 2. Route modules ===")
print(f"Count: {len(routes)}")
for r in routes:
    print(f"  {os.path.basename(r)}")

# === 3. Skills ===
skills_dir = src + '/skills/builtin'
skill_dirs = sorted([p for p in glob.glob(skills_dir + '/*') if os.path.isdir(p)])
impl, empty = 0, 0
for s in skill_dirs:
    if glob.glob(s + '/**/*.py', recursive=True):
        impl += 1
    else:
        empty += 1
total_s = impl + empty
print(f"\n=== 3. Skill directories ===")
print(f"Total: {total_s}")
print(f"Implemented: {impl}")
print(f"Empty stubs: {empty} ({round(empty/total_s*100)}%)")

# === 4. Self-improvement modules ===
for mod in ['skill_smither', 'learning_loop', 'sub_agent']:
    path = os.path.join(src, 'services', mod, '__init__.py')
    if os.path.exists(path):
        lines = len(open(path, encoding='utf-8', errors='replace').read().splitlines())
        print(f"\n=== 4. Self-improvement: {mod}.__init__.py = {lines} lines ===")
    else:
        print(f"\n=== 4. Self-improvement: {mod} NOT FOUND ===")

# === 5. Frontend bundle ===
dist = src + '/frontend/dist'
if os.path.exists(dist):
    total_size = 0
    for f in glob.glob(dist + '/**/*', recursive=True):
        if os.path.isfile(f):
            total_size += os.path.getsize(f)
    print(f"\n=== 5. Frontend bundle size: {total_size:,} bytes ({round(total_size/1024/1024, 1)} MB) ===")
    
    assets = dist + '/assets'
    for f in sorted(glob.glob(assets + '/*')):
        sz = os.path.getsize(f)
        print(f"  {os.path.basename(f)}: {sz:,} bytes ({round(sz/1024, 1)} KB)")

# === 6. Builtin inline skills in skill_loader.py ===
loader = src + '/services/skill_loader.py'
if os.path.exists(loader):
    content = open(loader, encoding='utf-8').read()
    # Count function definitions
    import re
    funcs = re.findall(r'^(async )?def (\w+)\(', content, re.MULTILINE)
    classes = re.findall(r'^class (\w+)', content, re.MULTILINE)
    print(f"\n=== 6. skill_loader.py ===")
    print(f"Lines: {len(content.splitlines())}")
    print(f"Functions: {[f[1] for f in funcs]}")
    print(f"Classes: {classes}")
