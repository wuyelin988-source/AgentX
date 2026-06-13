"""
Harness - Tool enforcement layer for AgentX.
Ensures the LLM verifies claims with actual commands before presenting output.
"""
import re, json, os, subprocess, asyncio
from pathlib import Path
from typing import Any

# Facts that can be verified with a single command
VERIFICATION_COMMANDS = {
    "py_files": "find {path} -name '*.py' -type f | wc -l",
    "total_lines": "find {path} -name '*.py' -exec cat {} + | wc -l",
    "file_list": "ls {path}",
    "finally_count": "grep -rn 'finally' {path} --include='*.py' | wc -l",
    "import_count": "grep -rn '__import__' {path} --include='*.py' | wc -l",
    "test_files": "find {path} -name 'test_*' -o -name '*_test.py' | wc -l",
}

class Verifier:
    """Post-generation verification. Compares LLM claims against reality."""

    def __init__(self, workspace: str = None):
        self.workspace = workspace or os.getcwd()

    async def verify_claim(self, claim_type: str, path: str, claimed_value: Any) -> dict:
        """Verify a single claim. Returns {match: bool, actual: Any, command: str}."""
        cmd_template = VERIFICATION_COMMANDS.get(claim_type)
        if not cmd_template:
            return {"match": None, "error": f"Unknown claim type: {claim_type}"}

        cmd = cmd_template.format(path=path)
        try:
            proc = await asyncio.create_subprocess_shell(
                cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await proc.communicate()
            actual = stdout.decode().strip()
            # Try to parse as number
            try:
                actual_num = int(actual)
                return {
                    "match": actual_num == int(claimed_value),
                    "actual": actual_num,
                    "claimed": claimed_value,
                    "command": cmd,
                }
            except ValueError:
                return {
                    "match": str(claimed_value) in actual,
                    "actual": actual[:200],
                    "claimed": claimed_value,
                    "command": cmd,
                }
        except Exception as e:
            return {"match": None, "error": str(e), "command": cmd}

    def extract_claims(self, text: str) -> list[dict]:
        """Extract verifiable claims from model output."""
        claims = []
        patterns = [
            (r'(\d+)\s*个?\s*\.py\s*(?:文件|源)', 'py_files'),
            (r'(?:总计|总共|total)[^\d]*(\d{1,6})\s*(?:行|lines)', 'total_lines'),
            (r'(\d+)\s*个?\s*finally', 'finally_count'),
            (r'(\d+)\s*个?\s*__import__', 'import_count'),
            (r'(\d+)\s*个?\s*测试', 'test_files'),
        ]
        for pattern, claim_type in patterns:
            for m in re.finditer(pattern, text, re.IGNORECASE):
                claims.append({
                    'type': claim_type,
                    'value': int(m.group(1).replace(',', '')),
                    'text': m.group(0).strip()[:80],
                })
        return claims

    def generate_verification_prompt(self, path: str) -> str:
        """Generate a system prompt that forces the model to verify before answering."""
        return f"""
## MANDATORY VERIFICATION RULES

Before making any factual claim about files, code, or project structure, you MUST:
1. Use the `exec` tool to run the actual verification command
2. Confirm the output matches your claim
3. If output differs from your expectation, CORRECT your claim

### Verification Commands Reference
- Number of .py files: `find {path} -name '*.py' -type f | wc -l`
- Total lines of code: `find {path} -name '*.py' -exec cat {{}} + | wc -l`
- Count of finally blocks: `grep -rn 'finally' {path} --include='*.py' | wc -l`
- List of directories: `ls -d {path}/*/`

### NEVER DO THIS
- ❌ Report "136 files" without running find first
- ❌ Estimate "about 50K lines" without running wc -l
- ❌ Say "there are X modules" based on memory

### ALWAYS DO THIS
- ✅ Run the command, THEN report the number
- ✅ Cite the exact command you ran
- ✅ If unsure, say "I need to check"
"""


class ToolEnforcer:
    """Enforces tool execution before output generation."""

    def __init__(self):
        self.required_tools = {}  # task_id -> [tool_names]
        self.tools_called = {}     # task_id -> set(tool_names)

    def require(self, task_id: str, tools: list[str]):
        """Declare that these tools MUST be called for this task."""
        self.required_tools[task_id] = tools
        self.tools_called[task_id] = set()

    def record(self, task_id: str, tool_name: str):
        """Record that a tool was called."""
        if task_id in self.tools_called:
            self.tools_called[task_id].add(tool_name)

    def verify(self, task_id: str) -> dict:
        """Check if all required tools were called. Returns {ok, missing}."""
        required = self.required_tools.get(task_id, [])
        called = self.tools_called.get(task_id, set())
        missing = [t for t in required if t not in called]
        return {"ok": len(missing) == 0, "missing": missing, "called": list(called)}
