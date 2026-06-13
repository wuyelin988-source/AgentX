import re
with open(r'F:\AgentX\_decompile\source\services\skill_loader.py', encoding='utf-8') as f:
    content = f.read()

start = content.find('BUILTIN_SKILLS = {')
end = content.find('class SkillLoader')
block = content[start:end]

keys = re.findall(r'    "(\w+)":', block)
print(f'Inline skills: {len(keys)} -> {keys}')
