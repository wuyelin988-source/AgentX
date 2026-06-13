"""Office 文档生成 Mixin：docx/xlsx/pptx/pdf 模板和生成逻辑"""


from typing import Any

from services.skill_executor._shared import datetime, os, re

# Module-level template cache (loaded from data/prompts/office_templates.json)
_office_config: dict | None = None

def _load_office_config() -> dict:
    """Load and cache Office template configuration from external JSON."""
    global _office_config
    if _office_config is None:
        from services.prompt_loader import load_json
        _office_config = load_json("office_templates.json")
        if not _office_config:
            # Fallback defaults if file not found
            _office_config = {"office_sections": {}, "ppt_scenarios": [], "style_patterns": []}
    return _office_config


class OfficeGeneratorMixin:
    """Office 文档解析、模板生成"""

    def _parse_office_request(self, user_input: str, skill_name: str) -> dict[str, Any]:
        text = user_input.strip()
        file_type = "" if skill_name not in {"docx", "xlsx", "pptx", "pdf"} else skill_name
        if re.search(r"\b(ppt|pptx)\b|演示|幻灯片", text, re.I):
            file_type = "pptx"
        elif re.search(r"\b(word|docx)\b|报告|文档|公文", text, re.I):
            file_type = "docx"
        elif re.search(r"\b(excel|xlsx)\b|表格|看板|台账|清单", text, re.I):
            file_type = "xlsx"
        elif re.search(r"\bpdf\b", text, re.I):
            file_type = "pdf"

        style = "通用办公"
        style_patterns = _load_office_config().get("style_patterns", [{"label": "\u901a\u7528\u529e\u516c", "patterns": ""}])
        for label, pattern in style_patterns:
            if re.search(pattern, text, re.I):
                style = label
                break

        topic = self._extract_office_topic(text)
        material = self._extract_office_material(text)
        return {
            "file_type": file_type,
            "topic": topic,
            "style": style,
            "material": material,
            "raw": user_input,
        }


    def _office_missing_fields(self, spec: dict[str, Any]) -> list[str]:
        missing = []
        if not spec.get("file_type"):
            missing.append("file_type")
        if not spec.get("topic"):
            missing.append("topic")
        return missing


    def _format_office_clarification(self, spec: dict[str, Any], missing: list[str]) -> str:
        type_hint = {
            "docx": "Word 报告",
            "pptx": "PPT 演示",
            "xlsx": "Excel 表格",
            "pdf": "PDF 文件",
        }.get(spec.get("file_type") or "", "PPT / Word / Excel")
        return (
            "这是 Office 生成模板，我需要先确认交付物类型和素材。\n\n"
            "请告诉我：\n\n"
            f"- 要生成什么：{type_hint}，也可以说 PPT、Word 报告、Excel 表格，或三者组合\n"
            "- 主题/素材来源：直接给主题，或上传/粘贴素材文件\n"
            "- 风格格式要求：例如正式汇报、政务公文、数据看板、月报模板\n\n"
            "确认后我会选择 `.docx`、`.pptx`、`.xlsx` 等格式生成可编辑文件。"
        )


    def _extract_office_topic(self, text: str) -> str:
        patterns = [
            r"(?:主题|题目|标题|关于|围绕)[:：]?\s*([^，。；;\n]+)",
            r"生成(?:一份|一个)?(?:PPT|ppt|Word|word|Excel|excel|报告|文档|表格|演示)?[:：]?\s*([^，。；;\n]+)",
            r"帮我(?:根据|用|做|生成)[:：]?\s*([^，。；;\n]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                topic = match.group(1).strip(" ：:，。；;[]【】")
                topic = re.sub(r"(并按|按照|输出|生成|做成|风格).*", "", topic).strip()
                topic = re.sub(r"^(一个|一份|一套|一页|一张)\s*", "", topic).strip()
                topic = re.sub(r"(PPT|ppt|Word|word|Excel|excel|报告|文档|表格|演示)$", "", topic).strip()
                if topic and not re.fullmatch(r"(ppt|word|excel|文档|表格|报告|演示)", topic, re.I):
                    return topic[:80]
        cleaned = re.sub(r"\[(docx|pptx|xlsx|pdf|word|ppt|excel)\]", "", text, flags=re.I)
        cleaned = re.sub(r"帮我|请|生成|制作|输出|可编辑文件|文件|PPT|Word|Excel|docx|pptx|xlsx|pdf|一个|一份|一套", "", cleaned, flags=re.I)
        cleaned = cleaned.strip(" ：:，。；;\n")
        return cleaned[:80] if len(cleaned) >= 4 else ""


    def _extract_office_material(self, text: str) -> str:
        material_markers = ["素材", "内容", "资料", "数据", "要求"]
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        selected = []
        for line in lines:
            if any(marker in line for marker in material_markers):
                selected.append(line)
        if selected:
            return "\n".join(selected)[:1200]
        return text[:1200]


    def _office_label(self, skill_name: str) -> str:
        return {"docx": "Word 报告", "pptx": "PPT 演示", "xlsx": "Excel 表格", "pdf": "PDF 文件"}.get(skill_name, skill_name.upper())


    def _office_sections(self, spec: dict[str, Any]) -> list[tuple[str, list[str]]]:
        """Load section templates from external JSON config."""
        topic = spec.get("topic") or "主题"
        style = spec.get("style") or "通用办公"
        cfg = _load_office_config()
        templates = cfg.get("office_sections", {})
        sections_data = templates.get(style, templates.get("通用办公", []))
        if not sections_data:
            return [
                ("项目背景", [f"\u672c\u6587\u4ef6\u56f4\u7ed5\u201c{topic}\u201d\u5c55\u5f00\u3002"]),
                ("核心内容", ["\u63d0\u70bc\u91cd\u70b9\u4fe1\u606f\u3002"]),
                ("执行计划", ["\u62c6\u89e3\u4efb\u52a1\u548c\u8d23\u4efb\u4eba\u3002"]),
            ]
        result = []
        for section in sections_data:
            heading = section.get("heading", "")
            paragraphs = [p.format(topic=topic) if "{topic}" in p else p for p in section.get("paragraphs", [])]
            result.append((heading, paragraphs))
        return result

    def _infer_ppt_scenario(self, title: str, user_input: str, spec: dict[str, Any]) -> str:
        """Infer PPT scenario from external config patterns."""
        text = f"{title}\n{user_input}\n{spec.get('style', '')}" 
        cfg = _load_office_config()
        for scenario_cfg in cfg.get("ppt_scenarios", []):
            name = scenario_cfg.get("name", "")
            pattern = scenario_cfg.get("patterns", "")
            if __import__("re").search(pattern, text):
                return name
        return ""

    def _build_ppt_deck(self, title: str, user_input: str, spec: dict[str, Any], scenario: str) -> list[tuple[str, list[str]]]:
        topic = title or spec.get("topic") or "本主题"
        material_hint = "结合用户提供的素材继续补齐事实、数据和案例。"
        if scenario == "market_research":
            return [
                ("研究结论", [f"围绕“{topic}”形成市场空间、需求变化、竞争格局和机会风险判断。", "当前版本先生成汇报框架和分析口径，后续可接入真实数据源增强。", "建议从客户、供给、渠道、价格/成本、政策或技术变量五个维度验证。"]),
                ("研究范围与方法", [f"明确“{topic}”的研究边界、目标区域、目标客户和时间范围。", "采用桌面研究、公开资料、渠道访谈、竞品对比和数据跟踪相结合。", material_hint]),
                ("市场规模与结构", ["拆分目标市场、细分客群、产品/服务形态和主要应用场景。", "用规模、增速、渗透率、集中度等指标描述市场吸引力。", "标注数据口径，避免不同来源直接混用。"]),
                ("需求侧分析", ["识别客户痛点、采购/使用动机、决策链条和预算来源。", "区分刚性需求、改善型需求和试点探索型需求。", "关注需求变化背后的收入、成本、效率、政策或体验因素。"]),
                ("供给与竞争格局", ["梳理主要参与者、产品能力、价格带、渠道覆盖和服务能力。", "对比头部、腰部、新进入者的优势与短板。", "判断竞争壁垒来自技术、渠道、品牌、资源还是合规。"]),
                ("趋势与机会", ["提炼影响未来 6-12 个月的关键变量。", "识别高增长细分场景、未满足需求和差异化切入点。", "用优先级矩阵区分短期可做与长期布局。"]),
                ("风险与建议", ["列出数据偏差、政策变化、竞争加剧、成本波动和执行落地风险。", "形成进入策略、产品策略、渠道策略和数据跟踪机制。", "下一步补充真实数据后可生成图表版正式报告。"]),
            ]
        if scenario == "monthly_report":
            return [
                ("本期摘要", [f"围绕“{topic}”总结本期目标、完成情况和关键结论。", "突出核心指标、重要交付和管理层需要关注的问题。"]),
                ("目标完成情况", ["按目标拆解完成率、里程碑、交付物和偏差原因。", "区分已完成、推进中、延期和待决策事项。"]),
                ("重点工作复盘", ["回顾关键动作、投入资源、协作情况和产出质量。", "沉淀可复用经验，标出需要优化的流程。"]),
                ("问题与风险", ["列出资源、进度、质量、外部依赖和沟通风险。", "给出当前处理状态、责任人和预计关闭时间。"]),
                ("下期计划", ["明确优先级、时间表、责任人和验收标准。", "把关键事项变成可跟踪的行动清单。"]),
            ]
        if scenario == "data_dashboard":
            return [
                ("指标总览", [f"围绕“{topic}”建立核心指标体系和看板口径。", "建议包含规模、效率、质量、成本、转化和风险类指标。"]),
                ("关键变化", ["用同比/环比、目标差异和结构占比识别异常变化。", "优先解释影响最大的指标，而不是罗列全部数据。"]),
                ("原因拆解", ["从客群、渠道、区域、产品、流程或人员维度拆解原因。", "把数据变化关联到可执行动作。"]),
                ("预警与机会", ["设置阈值、趋势判断和异常预警。", "识别增长机会、降本空间和效率瓶颈。"]),
                ("行动方案", ["明确要调整的指标、动作、负责人和复盘周期。"]),
            ]
        if scenario == "government_report":
            return [
                ("背景依据", [f"说明“{topic}”的政策背景、工作基础和现实必要性。", "突出目标导向、问题导向和结果导向。"]),
                ("总体目标", ["明确总体目标、阶段目标和量化验收标准。", "确保目标可执行、可检查、可复盘。"]),
                ("重点任务", ["按任务模块拆分责任单位、时间节点和交付成果。", "突出协同机制和闭环管理。"]),
                ("保障措施", ["从组织、制度、资源、数据和监督评估层面保障落地。"]),
                ("风险防控", ["识别进度、质量、舆情、合规和协同风险，制定预案。"]),
            ]
        if scenario == "training":
            return [
                ("课程目标", [f"围绕“{topic}”明确学员对象、学习目标和训练成果。", "说明课程结束后应掌握的知识、流程和工具。"]),
                ("知识框架", ["拆分核心概念、关键流程、常见问题和实践步骤。"]),
                ("案例演示", ["设计贴近业务的案例，展示标准做法和错误示范。"]),
                ("练习任务", ["安排可操作练习、检查标准和讲师点评要点。"]),
                ("课后行动", ["给出复习材料、任务清单和持续改进建议。"]),
            ]
        if scenario == "project_plan":
            return [
                ("项目背景", [f"说明“{topic}”的建设背景、业务痛点和目标价值。"]),
                ("目标与范围", ["明确项目边界、交付物、关键指标和不包含事项。"]),
                ("实施路径", ["按阶段拆分启动、设计、开发/执行、验收和运营。"]),
                ("资源与分工", ["明确角色、责任、协作机制和决策节点。"]),
                ("风险与里程碑", ["识别进度、资源、质量和外部依赖风险，设置里程碑。"]),
            ]
        return [(heading, paragraphs) for heading, paragraphs in self._office_sections(spec)]


    def _ppt_next_steps(self, scenario: str) -> list[str]:
        if scenario == "market_research":
            return ["补充真实数据来源和引用", "加入市场规模、竞争对比和趋势图表", "按客户/行业/区域继续细分分析", "生成 Word 调研报告和 Excel 数据底稿"]
        if scenario == "data_dashboard":
            return ["替换真实业务数据", "补充图表、透视表和指标解释", "设置异常预警口径", "同步生成 Excel 看板底稿"]
        if scenario == "monthly_report":
            return ["补充本期真实进度和指标", "确认延期事项和责任人", "完善下期计划与验收标准", "导出 Word 汇报稿"]
        if scenario == "government_report":
            return ["补充政策依据和责任单位", "细化任务台账和时间节点", "确认公文格式要求", "生成 Word 正式稿"]
        if scenario == "training":
            return ["补充学员画像和课程时长", "加入案例、练习和讲师备注", "生成学员手册", "导出培训课件"]
        return ["补充真实素材和数据", "替换为指定品牌/模板风格", "增加图表、图片和附件引用", "继续生成 Word / Excel 配套文件"]


    def _create_basic_docx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from docx import Document
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        spec = spec or self._parse_office_request(user_input, "docx")
        document = Document()
        style = document.styles["Normal"]
        style.font.name = "Microsoft YaHei"
        style.font.size = Pt(11)
        heading = document.add_heading(title[:80] or "Agent X 文档", level=1)
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta = document.add_paragraph()
        meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta.add_run(f"风格：{spec.get('style', '通用办公')} | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
        document.add_paragraph("")
        document.add_heading("摘要", level=2)
        document.add_paragraph(f"本文档由 Agent X 根据用户需求自动生成，主题为“{title}”。文档已按“{spec.get('style')}”结构组织，可继续扩写、替换素材或导出为 PDF。")
        for heading_text, paragraphs in self._office_sections(spec):
            document.add_heading(heading_text, level=2)
            for paragraph in paragraphs:
                document.add_paragraph(paragraph)
        document.add_heading("原始需求与素材", level=2)
        document.add_paragraph(spec.get("material") or user_input)
        document.add_heading("待确认事项", level=2)
        for item in ["补充真实数据/附件素材", "确认最终模板和品牌色", "核对事实、数字和责任分工", "按需增加目录、页眉页脚或审批页"]:
            document.add_paragraph(item, style="List Bullet")
        document.save(output_path)


    def _create_basic_xlsx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, Reference
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        spec = spec or self._parse_office_request(user_input, "xlsx")
        wb = Workbook()
        ws = wb.active
        ws.title = "数据看板"
        rows = [
            ["指标", "本期", "上期", "变化", "状态", "说明"],
            ["任务完成率", 86, 78, "=B2-C2", "正常", f"{title} 进度持续推进"],
            ["交付数量", 42, 35, "=B3-C3", "提升", "产出数量较上期提升"],
            ["风险事项", 5, 3, "=B4-C4", "关注", "需要持续跟踪"],
            ["协作响应", 92, 88, "=B5-C5", "正常", "响应效率保持稳定"],
        ]
        for row in rows:
            ws.append(row)
        thin = Side(style="thin", color="E5E7EB")
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="5D63F0")
            cell.alignment = Alignment(horizontal="center")
        for row in ws.iter_rows(min_row=1, max_row=5, min_col=1, max_col=6):
            for cell in row:
                cell.border = Border(top=thin, left=thin, right=thin, bottom=thin)
                cell.alignment = Alignment(vertical="center")
        widths = {"A": 18, "B": 12, "C": 12, "D": 12, "E": 12, "F": 42}
        for col, width in widths.items():
            ws.column_dimensions[col].width = width
        ws.freeze_panes = "A2"
        ws2 = wb.create_sheet("生成说明")
        ws2.append(["字段", "内容"])
        ws2.append(["主题", title])
        ws2.append(["风格", spec.get("style")])
        ws2.append(["原始需求", user_input])
        ws2.append(["下一步", "可继续替换真实数据、增加透视表、图表和公式"])
        for cell in ws2[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="111827")
        ws2.column_dimensions["A"].width = 16
        ws2.column_dimensions["B"].width = 90
        chart = BarChart()
        chart.title = f"{title[:24]} 指标对比"
        chart.y_axis.title = "数值"
        chart.x_axis.title = "指标"
        data = Reference(ws, min_col=2, max_col=3, min_row=1, max_row=5)
        cats = Reference(ws, min_col=1, min_row=2, max_row=5)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        ws.add_chart(chart, "H2")
        wb.save(output_path)


    def _create_basic_pptx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
        spec = spec or self._parse_office_request(user_input, "pptx")
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        primary = RGBColor(39, 79, 117)
        accent = RGBColor(235, 168, 52)
        dark = RGBColor(30, 41, 59)
        muted = RGBColor(100, 116, 139)
        pale = RGBColor(240, 247, 245)

        def add_text(slide, text: str, x: float, y: float, w: float, h: float, size: int = 18, color=dark, bold: bool = False, align=None):
            box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
            tf = box.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            if align:
                p.alignment = align
            run = p.add_run()
            run.text = text
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
            return box

        def add_title_bar(slide, heading: str, subtitle: str = ""):
            box = slide.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, Inches(0.72))
            box.fill.solid()
            box.fill.fore_color.rgb = primary
            box.line.fill.background()
            add_text(slide, heading, 0.55, 0.16, 8.5, 0.38, 19, RGBColor(255, 255, 255), True)
            if subtitle:
                add_text(slide, subtitle, 9.1, 0.22, 3.5, 0.28, 10, RGBColor(226, 232, 240), False, PP_ALIGN.RIGHT)

        def add_bullets(slide, items: list[str], x: float, y: float, w: float, h: float, size: int = 18):
            box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
            tf = box.text_frame
            tf.clear()
            tf.word_wrap = True
            for index, item in enumerate(items):
                p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
                p.text = item
                p.level = 0
                p.font.name = "Microsoft YaHei"
                p.font.size = Pt(size)
                p.font.color.rgb = dark
                p.space_after = Pt(9)
            return box

        def add_card(slide, heading: str, body: str, x: float, y: float, w: float, h: float, fill=RGBColor(255, 255, 255)):
            shape = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
            shape.fill.solid()
            shape.fill.fore_color.rgb = fill
            shape.line.color.rgb = RGBColor(226, 232, 240)
            add_text(slide, heading, x + 0.18, y + 0.16, w - 0.36, 0.32, 14, primary, True)
            add_text(slide, body, x + 0.18, y + 0.58, w - 0.36, h - 0.72, 12, muted)

        scenario = self._infer_ppt_scenario(title, user_input, spec)
        deck = self._build_ppt_deck(title, user_input, spec, scenario)

        cover = prs.slides.add_slide(prs.slide_layouts[6])
        bg = cover.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = pale
        bg.line.fill.background()
        band = cover.shapes.add_shape(1, Inches(0), Inches(0), Inches(4.1), prs.slide_height)
        band.fill.solid()
        band.fill.fore_color.rgb = primary
        band.line.fill.background()
        add_text(cover, "Agent X", 0.55, 0.45, 2.2, 0.38, 16, RGBColor(255, 255, 255), True)
        add_text(cover, title[:42] or "市场调研报告", 4.65, 2.15, 7.5, 0.9, 34, dark, True)
        add_text(cover, f"{spec.get('style')} / 可编辑 PPT 自动生成", 4.7, 3.18, 6.5, 0.35, 16, muted)
        add_text(cover, datetime.now().strftime("%Y.%m.%d"), 4.7, 5.8, 2.4, 0.28, 12, muted)

        agenda = prs.slides.add_slide(prs.slide_layouts[6])
        add_title_bar(agenda, "目录", "Agenda")
        for idx, (heading, _) in enumerate(deck[:7], 1):
            y = 1.12 + (idx - 1) * 0.72
            add_text(agenda, f"{idx:02d}", 0.85, y, 0.62, 0.35, 16, accent, True)
            add_text(agenda, heading, 1.65, y, 8.5, 0.36, 19, dark, True)

        if scenario == "market_research":
            summary = prs.slides.add_slide(prs.slide_layouts[6])
            add_title_bar(summary, "核心结论", "Executive Summary")
            add_card(summary, "需求侧", f"围绕“{title}”识别目标客户、使用场景、购买/采用动机与需求变化。", 0.75, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_card(summary, "供给侧", "梳理主要参与者、产品/服务供给、渠道能力和交付约束。", 4.85, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_card(summary, "趋势判断", "结合数据、政策、技术、竞争和成本变化形成阶段性判断。", 8.95, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_bullets(summary, deck[0][1], 1.05, 3.5, 10.9, 2.3, 20)

        for index, (heading_text, paragraphs) in enumerate(deck[1 if scenario == "market_research" else 0:], 1):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            add_title_bar(slide, heading_text, f"{index:02d}")
            add_bullets(slide, paragraphs, 0.85, 1.15, 6.0, 4.8, 19)
            panel = slide.shapes.add_shape(1, Inches(7.25), Inches(1.1), Inches(5.2), Inches(4.85))
            panel.fill.solid()
            panel.fill.fore_color.rgb = RGBColor(248, 250, 252)
            panel.line.color.rgb = RGBColor(226, 232, 240)
            add_text(slide, "分析框架", 7.55, 1.42, 2.2, 0.3, 14, primary, True)
            add_text(slide, "数据口径\n价格/库存/开工率\n渠道访谈\n政策与国际市场", 7.55, 1.95, 4.25, 1.55, 18, dark)
            for i, value in enumerate([72, 58, 84], 0):
                bar_bg = slide.shapes.add_shape(1, Inches(7.55), Inches(4.05 + i * 0.42), Inches(3.8), Inches(0.18))
                bar_bg.fill.solid()
                bar_bg.fill.fore_color.rgb = RGBColor(226, 232, 240)
                bar_bg.line.fill.background()
                bar = slide.shapes.add_shape(1, Inches(7.55), Inches(4.05 + i * 0.42), Inches(3.8 * value / 100), Inches(0.18))
                bar.fill.solid()
                bar.fill.fore_color.rgb = accent if i == 1 else primary
                bar.line.fill.background()

        end = prs.slides.add_slide(prs.slide_layouts[6])
        add_title_bar(end, "下一步工作", "Next Steps")
        add_bullets(end, self._ppt_next_steps(scenario), 1.1, 1.45, 10.8, 3.3, 23)
        add_text(end, f"原始需求：{user_input}", 1.1, 5.85, 10.8, 0.5, 12, muted)
        prs.save(output_path)


    def _create_basic_pdf(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        font_name = "Helvetica"
        for font_path in [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simsun.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
        ]:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont("AgentXCN", font_path))
                    font_name = "AgentXCN"
                    break
                except Exception as e:
                    from config import log_warn
                    log_warn(f"字体注册失败 {font_path}: {e}")
        c = canvas.Canvas(output_path, pagesize=A4)
        width, height = A4
        y = height - 72
        c.setFont(font_name, 18)
        c.drawString(56, y, title[:48] or "Agent X PDF")
        y -= 36
        c.setFont(font_name, 11)
        for line in ["由 Agent X 自动生成。", "", "需求：", user_input, "", "下一步：继续补充内容、排版、图表或从附件生成正式 PDF。"]:
            for wrapped in self._wrap_text(line, 42):
                c.drawString(56, y, wrapped)
                y -= 18
                if y < 72:
                    c.showPage()
                    c.setFont(font_name, 11)
                    y = height - 72
        c.save()


    def _wrap_text(self, text: str, width: int) -> list[str]:
        if not text:
            return [""]
        return [text[index:index + width] for index in range(0, len(text), width)]


