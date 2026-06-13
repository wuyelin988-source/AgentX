import os, re
f = open(os.path.join(r'F:\AgentX\_decompile\source\services', 'knowledge_base.py'), encoding='utf-8').read()
lines = f.splitlines()
print('knowledge_base.py')
print(f'Lines: {len(lines)}')
cl = re.findall(r'^class (\w+)', f, re.MULTILINE)
fn = re.findall(r'^(async )?def (\w+)\(', f, re.MULTILINE)
print(f'Classes: {cl}')
print(f'Functions: {[fn[1] for fn in fn]}')

if 'BM25' in f:
    idx = f.find('BM25')
    print(f'\nBM25 starts at char {idx}')
    print(f'Context: {f[idx:idx+200]}')

if 'jieba' in f:
    print(f'jieba refs: {f.count("jieba")}')
    
sw = sum(1 for l in lines if 'stopword' in l.lower())
print(f'stopword refs: {sw}')

if 'freshness' in f.lower() or 'decay' in f.lower():
    print('FRESHNESS DECAY: YES')

rxc = len(re.findall(r"re\.(?:search|match|findall|compile|sub)", f))
print(f'Regex uses: {rxc}')

for l in lines:
    if 'doc_count' in l or 'def add_document' in l:
        print(f'  {l.strip()[:120]}')
        break
