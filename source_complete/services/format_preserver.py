"""
Format-Preserving Document Editor

Modifies DOCX/PPTX/XLSX content while keeping original formatting intact.
Solves the python-docx limitation where simple paragraph editing strips styles.

Strategy:
  1. Clone the original document
  2. Extract content → AI modifies text only
  3. Apply text changes while preserving run-level formatting (font, size, color, bold, etc.)
  4. For PPTX: preserve shape positions, animations, master slide
  5. For XLSX: preserve cell styles, conditional formatting, merged cells
"""
from __future__ import annotations

import copy
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Optional

from logger import logger


# ── DOCX: Run-level format preservation ──

class DOCXPreserver:
    """Edit DOCX content while preserving character-level formatting."""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")

    def extract_text_with_positions(self) -> list[dict]:
        """Extract text with precise position tracking for later reconstruction."""
        from docx import Document

        doc = Document(str(self.file_path))
        segments = []

        for pi, para in enumerate(doc.paragraphs):
            for ri, run in enumerate(para.runs):
                if run.text.strip():
                    segments.append({
                        "para_index": pi,
                        "run_index": ri,
                        "text": run.text,
                        "style": para.style.name if para.style else "Normal",
                        "font_name": run.font.name,
                        "font_size": run.font.size,
                        "bold": run.font.bold,
                        "italic": run.font.italic,
                        "underline": run.font.underline,
                        "color": str(run.font.color.rgb) if run.font.color and run.font.color.rgb else None,
                        "alignment": str(para.alignment) if para.alignment else None,
                    })

        return segments

    def apply_text_changes(self, changes: list[dict], output_path: str | None = None) -> str:
        """Apply text-only changes while preserving all formatting.

        changes format: [{"para_index": 0, "run_index": 0, "new_text": "..."}, ...]
        """
        from docx import Document
        from docx.shared import Pt, RGBColor

        output = output_path or str(self.file_path)
        if output == str(self.file_path):
            # Work on a copy
            with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
                shutil.copy2(self.file_path, f.name)
                work_path = f.name
        else:
            shutil.copy2(self.file_path, output)
            work_path = output

        try:
            doc = Document(work_path)
            change_map = {(c["para_index"], c["run_index"]): c for c in changes}

            for pi, para in enumerate(doc.paragraphs):
                for ri, run in enumerate(para.runs):
                    key = (pi, ri)
                    if key in change_map:
                        change = change_map[key]
                        new_text = change.get("new_text", "")
                        if new_text != run.text:
                            # Preserve run formatting
                            old_font = run.font
                            font_name = old_font.name
                            font_size = old_font.size
                            bold = old_font.bold
                            italic = old_font.italic
                            underline = old_font.underline
                            color = old_font.color.rgb if old_font.color and old_font.color.rgb else None

                            run.text = new_text

                            # Re-apply formatting (text assignment can reset it)
                            if font_name:
                                run.font.name = font_name
                            if font_size:
                                run.font.size = font_size
                            if bold is not None:
                                run.font.bold = bold
                            if italic is not None:
                                run.font.italic = italic
                            if underline is not None:
                                run.font.underline = underline
                            if color:
                                run.font.color.rgb = color

            doc.save(work_path)

            if work_path != output:
                shutil.move(work_path, output)

            logger.info(f"[FormatPreserver] DOCX saved: {output} ({len(changes)} changes)")
            return output

        finally:
            if work_path != output and os.path.exists(work_path):
                try:
                    os.unlink(work_path)
                except OSError:
                    pass

    def get_style_summary(self) -> dict:
        """Get document style inventory for AI context."""
        segments = self.extract_text_with_positions()
        styles = list(set(s["style"] for s in segments))
        fonts = list(set(s["font_name"] for s in segments if s["font_name"]))
        has_bold = any(s["bold"] for s in segments)
        has_italic = any(s["italic"] for s in segments)
        has_color = any(s["color"] for s in segments)

        return {
            "file": str(self.file_path),
            "paragraph_count": max((s["para_index"] for s in segments), default=-1) + 1,
            "run_count": len(segments),
            "styles_used": styles,
            "fonts_used": fonts,
            "has_bold": has_bold,
            "has_italic": has_italic,
            "has_color": has_color,
            "text_preview": " ".join(s["text"] for s in segments[:5])[:200],
        }


# ── PPTX: Shape-level format preservation ──

class PPTXPreserver:
    """Edit PPTX content while preserving shapes, positions, and animations."""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"Presentation not found: {file_path}")

    def extract_text_with_positions(self) -> list[dict]:
        """Extract all text with shape/slide tracking."""
        from pptx import Presentation

        prs = Presentation(str(self.file_path))
        segments = []

        for si, slide in enumerate(prs.slides):
            for shi, shape in enumerate(slide.shapes):
                if shape.has_text_frame:
                    for pi, para in enumerate(shape.text_frame.paragraphs):
                        for ri, run in enumerate(para.runs):
                            if run.text.strip():
                                segments.append({
                                    "slide_index": si,
                                    "shape_index": shi,
                                    "para_index": pi,
                                    "run_index": ri,
                                    "text": run.text,
                                    "shape_name": shape.name,
                                    "shape_type": str(shape.shape_type),
                                    "font_name": run.font.name,
                                    "font_size": run.font.size,
                                    "bold": run.font.bold,
                                    "italic": run.font.italic,
                                    "color": str(run.font.color.rgb) if run.font.color and run.font.color.rgb else None,
                                })

        return segments

    def apply_text_changes(self, changes: list[dict], output_path: str | None = None) -> str:
        """Apply text changes while preserving all shape formatting."""
        from pptx import Presentation

        output = output_path or str(self.file_path)
        if output == str(self.file_path):
            with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as f:
                shutil.copy2(self.file_path, f.name)
                work_path = f.name
        else:
            shutil.copy2(self.file_path, output)
            work_path = output

        try:
            prs = Presentation(work_path)
            change_map = {
                (c["slide_index"], c["shape_index"], c["para_index"], c["run_index"]): c
                for c in changes
            }

            for si, slide in enumerate(prs.slides):
                for shi, shape in enumerate(slide.shapes):
                    if shape.has_text_frame:
                        for pi, para in enumerate(shape.text_frame.paragraphs):
                            for ri, run in enumerate(para.runs):
                                key = (si, shi, pi, ri)
                                if key in change_map:
                                    change = change_map[key]
                                    run.text = change.get("new_text", run.text)
                                    # Preserve font
                                    if run.font.name:
                                        run.font.name = run.font.name
                                    if run.font.size:
                                        run.font.size = run.font.size

            prs.save(work_path)

            if work_path != output:
                shutil.move(work_path, output)

            logger.info(f"[FormatPreserver] PPTX saved: {output} ({len(changes)} changes)")
            return output

        finally:
            if work_path != output and os.path.exists(work_path):
                try:
                    os.unlink(work_path)
                except OSError:
                    pass


# ── XLSX: Cell-level format preservation ──

class XLSXPreserver:
    """Edit XLSX content while preserving cell styles, merges, and conditional formatting."""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"Workbook not found: {file_path}")

    def apply_formula_changes(self, changes: list[dict], output_path: str | None = None) -> str:
        """Apply formula changes with preserving cell formatting.

        changes format: [{"sheet": "Sheet1", "cell": "B10", "formula": "=SUM(B2:B9)"}, ...]
        """
        from openpyxl import load_workbook

        output = output_path or str(self.file_path)
        shutil.copy2(self.file_path, output)

        try:
            wb = load_workbook(output)

            for change in changes:
                sheet_name = change.get("sheet", wb.sheetnames[0])
                cell_ref = change.get("cell", "")
                formula = change.get("formula", "")
                value = change.get("value")

                if sheet_name not in wb.sheetnames:
                    continue

                ws = wb[sheet_name]
                cell = ws[cell_ref]

                if formula:
                    cell.value = formula  # openpyxl auto-detects formulas starting with =
                elif value is not None:
                    cell.value = value

            wb.save(output)
            logger.info(f"[FormatPreserver] XLSX saved: {output} ({len(changes)} changes)")
            return output

        except Exception as e:
            logger.error(f"[FormatPreserver] XLSX error: {e}")
            raise


# ── Unified API ──

def preserve_and_edit(
    file_path: str,
    changes: list[dict],
    output_path: str | None = None,
) -> str:
    """Auto-detect format and apply changes with format preservation.

    Args:
        file_path: Path to the document
        changes: List of changes (format depends on file type)
        output_path: Output path (defaults to overwriting original)

    Returns:
        Path to the modified document
    """
    ext = Path(file_path).suffix.lower()

    if ext == ".docx":
        preserver = DOCXPreserver(file_path)
        return preserver.apply_text_changes(changes, output_path)

    elif ext == ".pptx":
        preserver = PPTXPreserver(file_path)
        return preserver.apply_text_changes(changes, output_path)

    elif ext in (".xlsx", ".xlsm"):
        preserver = XLSXPreserver(file_path)
        return preserver.apply_formula_changes(changes, output_path)

    else:
        raise ValueError(f"Unsupported format for format-preserving edit: {ext}")


def get_style_inventory(file_path: str) -> dict:
    """Get document style inventory for AI to understand available formatting."""
    ext = Path(file_path).suffix.lower()

    if ext == ".docx":
        return DOCXPreserver(file_path).get_style_summary()
    elif ext == ".pptx":
        segments = PPTXPreserver(file_path).extract_text_with_positions()
        return {
            "file": file_path,
            "slide_count": max((s["slide_index"] for s in segments), default=-1) + 1,
            "shape_count": len(set(s["shape_index"] for s in segments)),
            "text_preview": " ".join(s["text"] for s in segments[:5])[:200],
        }
    elif ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(file_path, read_only=True, data_only=True)
        sheets = wb.sheetnames
        wb.close()
        return {
            "file": file_path,
            "sheets": sheets,
            "sheet_count": len(sheets),
        }
    else:
        raise ValueError(f"Unsupported format: {ext}")
