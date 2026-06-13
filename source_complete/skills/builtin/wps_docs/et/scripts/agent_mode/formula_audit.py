"""
Formula Audit Trail — makes every formula generation traceable and verifiable.

When AI generates a formula, it records:
  1. The intent (what the user asked for)
  2. The reasoning (why this formula was chosen)
  3. The formula itself
  4. Expected behavior (sample inputs → expected output)
  5. Audit verdict (verified / needs review)

This is the core differentiator from industry-standard table agents.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any


class FormulaAuditLog:
    """Records and retrieves formula generation decisions."""

    def __init__(self, workbook_path: str):
        self.workbook_path = Path(workbook_path)
        self.log_path = self.workbook_path.with_suffix(".audit.json")
        self.entries: list[dict] = self._load()

    def _load(self) -> list[dict]:
        if self.log_path.exists():
            try:
                return json.loads(self.log_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return []
        return []

    def _save(self):
        self.log_path.write_text(
            json.dumps(self.entries, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def record(
        self,
        cell: str,
        formula: str,
        intent: str,
        reasoning: str,
        sample_inputs: dict[str, Any] | None = None,
        expected_result: str = "",
        skill_used: str = "",
    ) -> dict:
        """Record a formula generation with full audit trail."""
        entry = {
            "id": f"audit_{int(time.time() * 1000)}",
            "timestamp": datetime.now().isoformat(),
            "cell": cell,
            "formula": formula,
            "intent": intent,
            "reasoning": reasoning,
            "sample_inputs": sample_inputs or {},
            "expected_result": expected_result,
            "skill_used": skill_used,
            "status": "pending_review",
            "verified_at": None,
            "verified_by": None,
            "notes": "",
        }
        self.entries.append(entry)
        self._save()
        return entry

    def verify(self, audit_id: str, verdict: str, verified_by: str = "user") -> dict | None:
        """Mark an audit entry as verified or rejected."""
        for entry in self.entries:
            if entry["id"] == audit_id:
                entry["status"] = verdict  # "verified" | "rejected" | "needs_correction"
                entry["verified_at"] = datetime.now().isoformat()
                entry["verified_by"] = verified_by
                self._save()
                return entry
        return None

    def list_pending(self) -> list[dict]:
        return [e for e in self.entries if e["status"] == "pending_review"]

    def list_all(self) -> list[dict]:
        return self.entries

    def get_summary(self) -> dict:
        total = len(self.entries)
        verified = sum(1 for e in self.entries if e["status"] == "verified")
        rejected = sum(1 for e in self.entries if e["status"] == "rejected")
        pending = sum(1 for e in self.entries if e["status"] == "pending_review")
        return {
            "total_formulas": total,
            "verified": verified,
            "rejected": rejected,
            "pending_review": pending,
            "verification_rate": f"{verified / total * 100:.1f}%" if total > 0 else "N/A",
            "log_path": str(self.log_path),
        }

    def to_markdown(self, entry: dict) -> str:
        """Render a single audit entry as a human-readable Markdown block."""
        return f"""### Formula Audit: `{entry['cell']}`

| Field | Value |
|-------|-------|
| **Cell** | `{entry['cell']}` |
| **Intent** | {entry['intent']} |
| **Formula** | `{entry['formula']}` |
| **Reasoning** | {entry['reasoning']} |
| **Expected Result** | {entry['expected_result'] or '(not specified)'} |
| **Status** | `{entry['status']}` |
| **Generated** | {entry['timestamp'][:19]} |

<details>
<summary>Sample Inputs</summary>

```json
{json.dumps(entry.get('sample_inputs', {}), indent=2)}
```
</details>
"""

    def to_markdown_report(self) -> str:
        """Generate a full audit report for the workbook."""
        summary = self.get_summary()
        lines = [
            "# Formula Audit Report",
            "",
            f"**Workbook**: `{self.workbook_path.name}`",
            f"**Total Formulas**: {summary['total_formulas']}",
            f"**Verified**: {summary['verified']} | **Rejected**: {summary['rejected']} | **Pending**: {summary['pending_review']}",
            f"**Verification Rate**: {summary['verification_rate']}",
            "",
            "---",
            "",
        ]
        for entry in self.entries:
            lines.append(self.to_markdown(entry))
            lines.append("")
        return "\n".join(lines)


# ── Formula reasoning templates ──

FORMULA_REASONING_TEMPLATES: dict[str, str] = {
    "SUMIFS": (
        "SUMIFS selected because: multi-condition sum required. "
        "Syntax: SUMIFS(sum_range, criteria_range1, criteria1, [criteria_range2, criteria2], ...). "
        "All conditions are AND-ed (intersection logic). "
        "Edge cases: empty cells in criteria_range are treated as 0; text comparisons are case-insensitive."
    ),
    "XLOOKUP": (
        "XLOOKUP selected because: modern replacement for VLOOKUP/HLOOKUP. "
        "Syntax: XLOOKUP(lookup_value, lookup_array, return_array, [if_not_found], [match_mode], [search_mode]). "
        "Advantages over VLOOKUP: leftward lookup, no column index, exact match by default, spill ranges supported. "
        "Edge cases: #N/A when not found (use if_not_found to customize); array dimensions must match."
    ),
    "VLOOKUP": (
        "VLOOKUP selected because: vertical lookup with broad compatibility (older Excel versions). "
        "Syntax: VLOOKUP(lookup_value, table_array, col_index_num, [range_lookup]). "
        "Limitations: only rightward search; col_index_num is fragile when columns are inserted. "
        "Consider XLOOKUP for new workbooks. Set range_lookup=FALSE for exact match."
    ),
    "INDEX/MATCH": (
        "INDEX/MATCH selected because: two-dimensional flexible lookup. "
        "INDEX(array, MATCH(lookup_value, lookup_array, 0), [column_num]). "
        "Advantages: leftward/rightward both OK; insert-safe (no column index); faster than VLOOKUP on large data. "
        "Two-function combination — verify both parts independently before combining."
    ),
    "IF": (
        "IF selected because: simple conditional logic. "
        "Syntax: IF(logical_test, value_if_true, value_if_false). "
        "Nested IFs become unreadable beyond 3 levels — use IFS (Excel 2019+) or SWITCH instead. "
        "Edge cases: IF treats 0 as FALSE; empty strings are truthy."
    ),
    "SUM": (
        "SUM selected because: basic addition. "
        "Syntax: SUM(number1, [number2], ...). "
        "Ignores text and empty cells automatically. Use SUMIF/SUMIFS for conditional sums."
    ),
    "AVERAGE": (
        "AVERAGE selected because: arithmetic mean calculation. "
        "Syntax: AVERAGE(number1, [number2], ...). "
        "Ignores text and empty cells; includes zeros. Use AVERAGEIF for conditional means."
    ),
    "COUNTIF": (
        "COUNTIF selected because: single-condition counting. "
        "Syntax: COUNTIF(range, criteria). "
        "Criteria support wildcards (* and ?). For multiple conditions use COUNTIFS."
    ),
    "ARRAYFORMULA": (
        "ARRAYFORMULA selected because: single formula spanning multiple rows. "
        "Enables spill ranges (Excel 365) or array formulas (Ctrl+Shift+Enter in legacy). "
        "Benefits: auto-expands, single source of truth, easier maintenance. "
        "Edge cases: cannot overlap with existing data; some functions don't support array mode."
    ),
}


def get_reasoning_for_formula(formula: str) -> str:
    """Look up standard reasoning for a formula type."""
    for name, reasoning in FORMULA_REASONING_TEMPLATES.items():
        if formula.upper().startswith(f"={name}("):
            return reasoning
    # Generic reasoning
    return (
        f"Formula used: `{formula}`. This was chosen based on the calculation "
        "requirements specified. Verify against sample data before trusting."
    )
