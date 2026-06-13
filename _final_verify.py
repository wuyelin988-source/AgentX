import glob, os, re

src = r'F:\AgentX\_decompile\source'
print("=== AgentX 自检 (从头跑，不靠记忆) ===")

# 1. File count
py_files = glob.glob(src + '/**/*.py', recursive=True)
total_lines = sum(1 for f in py_files for _ in open(f, encoding='utf-8', errors='replace'))
print(f"Python .py 文件: {len(py_files)}")
print(f"总代码行数: {total_lines}")

# 2. Routes
routes = sorted(glob.glob(src + '/routes/*.py'))
print(f"路由模块: {len(routes)}")
for r in routes:
    lc = len(open(r, encoding='utf-8', errors='replace').read().splitlines())
    print(f"  {os.path.basename(r)} ({lc} 行)")

# 3. Skills
skills_d = src + '/skills/builtin'
skill_dirs = sorted([p for p in glob.glob(skills_d + '/*') if os.path.isdir(p)])
impl, empty = 0, 0
for s in skill_dirs:
    if glob.glob(s + '/**/*.py', recursive=True):
        impl += 1
    else:
        empty += 1
print(f"技能目录: {len(skill_dirs)} (有代码 {impl}, 空壳 {empty}, {empty*100//len(skill_dirs)}% 空壳率)")

# 4. try/finally/import/sleep
total_try = 0
total_finally = 0
total_import = 0
total_sleep = 0
for f in py_files:
    content = open(f, encoding='utf-8', errors='replace').read()
    total_try += content.count('try:')
    total_finally += content.count('finally:')
    total_import += content.count("__import__(")
    total_sleep += content.count('time.sleep(')
print(f"try: {total_try}")
print(f"finally: {total_finally}")
print(f"__import__(): {total_import}")
print(f"time.sleep(): {total_sleep}")

# 5. schemas.py
schema_path = r'F:\AgentX\source_complete\schemas.py'
if os.path.exists(schema_path):
    scontent = open(schema_path, encoding='utf-8').read()
    models = re.findall(r'^class (\w+)\(', scontent, re.MULTILINE)
    print(f"Pydantic 模型: {len(models)}")
else:
    print("schemas.py: 未找到")

# 6. model_configs
mc = r'F:\AgentX\data\model_configs.json'
print(f"model_configs.json: {'存在' if os.path.exists(mc) else '缺失'}")

# 7. Self-improvement modules
for mod in ['skill_smither', 'learning_loop', 'sub_agent']:
    p = os.path.join(src, 'services', mod, '__init__.py')
    if os.path.exists(p):
        lc = len(open(p, encoding='utf-8', errors='replace').read().splitlines())
        print(f"自进化模块 {mod}: {lc} 行 OK")
    else:
        print(f"自进化模块 {mod}: 缺失 FAIL")

# 8. tools.py
tools_path = os.path.join(src, 'services', 'tools.py')
if os.path.exists(tools_path):
    tcontent = open(tools_path, encoding='utf-8').read()
    async_fns = re.findall(r'async def (_\w+)\(', tcontent)
    sync_fns = re.findall(r'^def (_\w+)\(', tcontent, re.MULTILINE)
    print(f"工具函数: {len(async_fns)} async + {len(sync_fns)} sync = {len(async_fns)+len(sync_fns)}")

# 9. data/prompts
prompts = r'F:\AgentX\data\prompts'
if os.path.exists(prompts):
    pf = sorted(glob.glob(prompts + '/*'))
    print(f"提示词模板: {len(pf)} 文件")

# 10. Frontend
dist = src + '/frontend/dist'
if os.path.exists(dist):
    total_sz = sum(os.path.getsize(f) for f in glob.glob(dist + '/**/*', recursive=True) if os.path.isfile(f))
    print(f"前端 Bundle: {total_sz:,} bytes ({total_sz/1024/1024:.1f} MB)")
