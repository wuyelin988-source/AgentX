"""
对话导出 API - 支持 Markdown / HTML / DOCX 格式
"""
import io
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from schemas import ExportDocxRequest

router = APIRouter(prefix="/api/export", tags=["export"])

@router.post("/docx")
async def export_docx(body: ExportDocxRequest):
    """将对话内容导出为 DOCX 文件"""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise HTTPException(status_code=500, detail="python-docx 未安装")

    doc = Document()

    # 标题
    title = body.title
    heading = doc.add_heading(title, level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 元信息
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(body.metadata)
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    doc.add_paragraph()  # 空行

    # 消息
    for msg in body.messages:
        role_p = doc.add_paragraph()
        run = role_p.add_run(f"{msg.get('role', '')} ({msg.get('time', '')})")
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(0x33, 0x33, 0x99)

        content_p = doc.add_paragraph(msg.get("content", ""))
        content_p.paragraph_format.space_after = Pt(12)

    # 写入内存
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    return Response(
        content=buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename={title}.docx"},
    )
