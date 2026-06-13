import os, re

src = r'F:\AgentX\_decompile\source\services'
with open(os.path.join(src, 'sandbox.py'), encoding='utf-8') as f:
    content = f.read()

lines = content.splitlines()
print(f'Lines: {len(lines)}')

functions = re.findall(r'^(async )?def (\w+)\(', content, re.MULTILINE)
classes = re.findall(r'^class (\w+)', content, re.MULTILINE)
print(f'Functions: {[fn[1] for fn in functions]}')
print(f'Classes: {classes}')

# Find blocked/keyword lists
for section in ['_RED', '_BAN', 'BLOCK', 'ALLOW', 'SAFE', '_DANGER', '_GREEN', 'KEYWORD']:
    idx = content.find(section)
    if idx >= 0:
        end = content.find('\n\n', idx)
        if end < 0 or end - idx > 600:
            end = idx + 500
        snippet = content[idx:end]
        items = re.findall(r"'([^' ]+)'", snippet)
        if items and len(items) > 1:
            print(f'\n  {section} ({len(items)} items): {items[:30]}')
            if len(items) > 30:
                print(f'    ... and {len(items)-30} more')
