import glob, os, re

src = r'F:\AgentX\_decompile\source'
py_files = glob.glob(src + '/**/*.py', recursive=True)

# === total import, sleep, finally counts ===
total_import = 0
total_sleep = 0
total_finally = 0
total_try = 0
prototype_count = 0
async_count = 0
sync_fn_count = 0

for f in py_files:
    content = open(f, encoding='utf-8', errors='replace').read()
    total_import += content.count("__import__(")
    total_sleep += content.count("time.sleep(")
    total_finally += content.count("finally:")
    total_try += content.count("try:")
    if "class ProtoType" in content:
        prototype_count += 1

print("=== Global metrics ===")
print(f"try: {total_try}")
print(f"finally: {total_finally}")
print(f"__import__(): {total_import}")
print(f"time.sleep(): {total_sleep}")

# === tools.py tools ===
tools_file = os.path.join(src, 'services', 'tools.py')
if os.path.exists(tools_file):
    content = open(tools_file, encoding='utf-8').read()
    async_fns = re.findall(r'async def (_\w+)\(', content)
    sync_fns = re.findall(r'^def (_\w+)\(', content, re.MULTILINE)
    print(f"\n=== tools.py ({len(content.splitlines())} lines) ===")
    print(f"Async tools: {len(async_fns)} -> {async_fns}")
    print(f"Sync tools: {len(sync_fns)} -> {sync_fns}")

# === schemas.py models ===
schema_file = r'F:\AgentX\source_complete\schemas.py'
if os.path.exists(schema_file):
    content = open(schema_file, encoding='utf-8').read()
    models = re.findall(r'^class (\w+)\(', content, re.MULTILINE)
    print(f"\n=== schemas.py ({len(content.splitlines())} lines) ===")
    print(f"Models: {len(models)}")
    for m in models:
        print(f"  {m}")

# === data/prompts ===
data_prompts = r'F:\AgentX\data\prompts'
if os.path.exists(data_prompts):
    prompt_files = sorted(glob.glob(data_prompts + '/*'))
    print(f"\n=== data/prompts/ ({len(prompt_files)} files) ===")
    for pf in prompt_files:
        lines = len(open(pf, encoding='utf-8', errors='replace').read().splitlines())
        sz = os.path.getsize(pf)
        print(f"  {os.path.basename(pf)}: {lines} lines, {sz:,} bytes")

# === model_configs.json ===
mc_path = r'F:\AgentX\data\model_configs.json'
if os.path.exists(mc_path):
    print(f"\n=== model_configs.json EXISTS: {os.path.getsize(mc_path):,} bytes ===")
else:
    print(f"\n=== model_configs.json: NOT FOUND ===")

# === chat.py try/finally ===
chat_path = os.path.join(src, 'routes', 'chat.py')
if os.path.exists(chat_path):
    content = open(chat_path, encoding='utf-8').read()
    ct_try = content.count("try:")
    ct_finally = content.count("finally:")
    ct_except = content.count("except")
    print(f"\n=== chat.py ({len(content.splitlines())} lines) ===")
    print(f"try: {ct_try}, except: {ct_except}, finally: {ct_finally}")
