"""生成《纪检监察数据智能辅助管理台 用户使用手册》DOCX。

运行：<bundled python> scripts/build_user_manual.py
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "documents" / "images"
OUT = ROOT / "documents" / "用户使用手册.docx"

BLUE = "005BAC"
BLUE_DARK = "00306B"
INK = "17324D"
MUTED = "56718D"
LINE = "D6E4F2"
SOFT = "EAF3FC"

CN_FONT = "Microsoft YaHei"
CODE_FONT = "Consolas"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def set_run(run, size=10.5, bold=False, color=INK, name=CN_FONT, italic=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), name)
    return run


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_borders(cell, color=LINE, size="4"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)


def set_table_borders(table, color=LINE, size="4"):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)


def no_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tbl_pr.append(borders)


def set_row_height(row, height_cm):
    tr_pr = row._tr.get_or_add_trPr()
    tr_height = OxmlElement("w:trHeight")
    tr_height.set(qn("w:val"), str(int(height_cm * 567)))
    tr_height.set(qn("w:hRule"), "atLeast")
    tr_pr.append(tr_height)


def mark_header_row(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def set_repeat(row):  # alias, readability in content
    mark_header_row(row)


# ---------------------------------------------------------------------------
# Document wiring
# ---------------------------------------------------------------------------
doc = Document()
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.top_margin = Cm(2.0)
section.bottom_margin = Cm(1.8)
section.left_margin = Cm(2.1)
section.right_margin = Cm(2.1)
section.different_first_page_header_footer = True

styles = doc.styles
normal = styles["Normal"]
normal.font.name = CN_FONT
normal.font.size = Pt(10.5)
normal.font.color.rgb = RGBColor.from_string(INK)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
normal.paragraph_format.line_spacing = 1.25
normal.paragraph_format.space_after = Pt(3)

for style_name, size, color in [("Heading 1", 16, BLUE_DARK), ("Heading 2", 12.5, BLUE), ("Heading 3", 11, "0B3B6E")]:
    st = styles[style_name]
    st.font.name = CN_FONT
    st.font.size = Pt(size)
    st.font.color.rgb = RGBColor.from_string(color)
    st.font.bold = True
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), CN_FONT)
    st.paragraph_format.space_before = Pt(12 if style_name == "Heading 1" else 8)
    st.paragraph_format.space_after = Pt(4)

# Footer (not on cover)
footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
r = fp.add_run("纪检监察数据智能辅助管理台 · 用户使用手册　　")
set_run(r, size=8, color=MUTED)
r = fp.add_run("第 ")
set_run(r, size=8, color=MUTED)
# PAGE field
fld_begin = OxmlElement("w:fldChar"); fld_begin.set(qn("w:fldCharType"), "begin")
instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
fld_sep = OxmlElement("w:fldChar"); fld_sep.set(qn("w:fldCharType"), "separate")
text = OxmlElement("w:t"); text.text = "1"
fld_end = OxmlElement("w:fldChar"); fld_end.set(qn("w:fldCharType"), "end")
run = fp.add_run()
set_run(run, size=8, color=MUTED)
run._r.append(fld_begin); run._r.append(instr); run._r.append(fld_sep); run._r.append(text); run._r.append(fld_end)
r = fp.add_run(" 页")
set_run(r, size=8, color=MUTED)


def para(text="", size=10.5, color=INK, bold=False, align=None, space_after=3, italic=False, style=None):
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        set_run(p.add_run(text), size=size, bold=bold, color=color, italic=italic)
    return p


def label_para(label, text, size=10.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    set_run(p.add_run(label), size=size, bold=True, color=BLUE_DARK)
    set_run(p.add_run(text), size=size, color=INK)
    return p


def bullets(items, level=1, size=10.5):
    style = "List Bullet" if level == 1 else "List Bullet 2"
    for item in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(2)
        set_run(p.add_run(item), size=size)


def steps(items, size=10.5):
    for i, item in enumerate(items, start=1):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Cm(0.35)
        set_run(p.add_run(f"{i}. "), size=size, bold=True, color=BLUE_DARK)
        set_run(p.add_run(item), size=size)


def h1(text):
    p = doc.add_heading(text, level=1)
    p.paragraph_format.keep_with_next = True
    return p


def h2(text):
    p = doc.add_heading(text, level=2)
    p.paragraph_format.keep_with_next = True
    return p


def h3(text):
    p = doc.add_heading(text, level=3)
    p.paragraph_format.keep_with_next = True
    return p


def add_table(headers, rows, widths=None, font_size=9, header_fill=BLUE_DARK):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)
    hdr = table.rows[0]
    mark_header_row(hdr)
    for i, head in enumerate(headers):
        cell = hdr.cells[i]
        shade(cell, header_fill)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        set_run(p.add_run(str(head)), size=font_size, bold=True, color="FFFFFF")
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cell = cells[i]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if ridx % 2 == 1:
                shade(cell, "F7FAFE")
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            set_run(p.add_run(str(val)), size=font_size, color=INK)
    if widths:
        for i, w in enumerate(widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def callout(title, text, fill=SOFT, border=BLUE):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color=border, size="6")
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.4)
    shade(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    set_run(p.add_run(title), size=10, bold=True, color=BLUE_DARK)
    for i, line in enumerate(text.split("\n")):
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        set_run(p.add_run(line), size=9.5, color=INK)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code_block(lines, size=9):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table, color=LINE)
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.4)
    shade(cell, "F4F8FD")
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0)
        set_run(p.add_run(line if line else " "), size=size, color="1B3A5C", name=CODE_FONT)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_image(filename, caption, width=16.2):
    path = IMG / filename
    if not path.exists():
        para(f"[缺少截图：{filename}]", color=MUTED, italic=True)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width))
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(8)
    set_run(p2.add_run(caption), size=8.5, color=MUTED)


def page_break():
    doc.add_page_break()


# ---------------------------------------------------------------------------
# Cover
# ---------------------------------------------------------------------------
band = doc.add_table(rows=1, cols=1)
band.alignment = WD_TABLE_ALIGNMENT.CENTER
no_table_borders(band)
cell = band.rows[0].cells[0]
cell.width = Cm(16.6)
set_row_height(band.rows[0], 8.2)
shade(cell, BLUE_DARK)
cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
p = cell.paragraphs[0]
p.paragraph_format.space_before = Pt(18)
set_run(p.add_run("用户使用手册"), size=9, color="BBD7F5")
p = cell.add_paragraph()
p.paragraph_format.space_before = Pt(10)
set_run(p.add_run("纪检监察数据智能辅助管理台"), size=23, bold=True, color="FFFFFF")
p = cell.add_paragraph()
set_run(p.add_run("用户使用手册"), size=18, bold=True, color="FFFFFF")
p = cell.add_paragraph()
set_run(p.add_run("V2.3 · 2026-12-21"), size=10.5, color="DCEBFF")

para("")
para("")
para("版本：V2.3　｜　日期：2026-12-21", size=11, color=BLUE_DARK, bold=True)
para("适用对象：业务使用人员、内容管理员、数据管理员", size=10.5, color=MUTED)
para("配套文档：《技术方案与架构设计》（供技术、运维与评审人员）", size=10.5, color=MUTED)
para("")
callout(
    "使用提示",
    "本手册只说明系统使用方法。系统输出仅作检索、统计、文书草稿和线索辅助，\n"
    "不替代人工调查、审核与定性量纪。\n"
    "当前工作区使用公开数据与系统预置数据，不含真实案件信息。",
)
para("")
para("本手册随系统版本更新；如界面或配置有调整，以运行中的系统和实际页面为准。", size=8.5, color=MUTED)
page_break()

# ---------------------------------------------------------------------------
# Document info & contents
# ---------------------------------------------------------------------------
h1("文档信息")
add_table(
    ["项目", "内容"],
    [
        ["文档名称", "纪检监察数据智能辅助管理台 用户使用手册"],
        ["版本 / 日期", "V2.3 / 2026-12-21"],
        ["适用系统", "纪检监察数据智能辅助管理台 V2.3"],
        ["适用对象", "业务使用人员、内容管理员、数据管理员"],
        ["数据范围", "公开法规 7 部（初始导入 827 条；内容管理可维护）、公开采购公告 369 条、系统预置业务数据（人员 320、补贴发放 664、公务用车 180）；不含真实案件信息"],
        ["文档性质", "用户操作说明；不包含系统架构、部署与接口实现"],
        ["配套文档", "documents/技术方案与架构设计.md"],
    ],
    widths=[3.2, 13.0],
    font_size=9.4,
)
callout(
    "本版说明（V2.3）",
    "1. 数据问答新增“全库实时 SQL（实验）”：每次查询前实时读取当前全部表/视图结构、记录数和同名字段关联，由模型生成跨表只读 SQL；\n"
    "2. 新增“当前可查询的全部表（实时读取）”预览；新增表/字段无需保存 schema 映射即可进入全库查询；\n"
    "3. 智能问答遇到明细、法规等内容时可直接回退全库实时 SQL，仍保留指标口径与常用问题；\n"
    "4. 继承 V2.2 交通银行蓝白配色、成功/错误反馈、加载提示与接口连接检查。",
)
callout(
    "阅读建议",
    "第一次使用：第 1–2 章；\n"
    "日常操作：第 4–7 章；\n"
    "数据与法规内容管理：第 8–9 章；\n"
    "模型选择、帮助与系统信息：第 10–11 章；\n"
    "遇到问题或需要快速查问题：第 12–13 章。",
)
page_break()

h1("目录")
contents = [
    ("1  手册说明", "系统功能、适用范围与使用前须知"),
    ("2  开始使用", "打开系统、界面布局、模型选择、更多菜单、加载与操作反馈、功能入口"),
    ("3  工作台", "工作概况、快速开始、最近操作与系统状态"),
    ("4  法规检索", "查询法规、查看参考回答与法规原文"),
    ("5  数据问答", "查询方式、全库实时 SQL 与实时表结构、常用问题、结果与来源"),
    ("6  文书起草", "填写线索、生成报告草稿、内容核验与下载"),
    ("7  线索核查", "三条规则、命中明细、核查提示与规则校验"),
    ("8  数据资产", "数据目录、字段说明、新增数据表"),
    ("9  法规内容管理", "修改/停用法条、新增法条/法规、变更记录与回滚"),
    ("10  模型服务与使用帮助", "切换模型、下载手册"),
    ("11  系统信息", "版本、数据范围与使用边界"),
    ("12  常见问题", "按使用场景整理的问题解答"),
    ("13  附录：常用问题速查", "常用问题与界面术语"),
]
for title, desc in contents:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    set_run(p.add_run(title), size=11, bold=True, color=BLUE_DARK)
    set_run(p.add_run("　" + desc), size=9.5, color=MUTED)
para("")
callout(
    "如何使用本手册",
    "本手册按“进入系统 → 日常业务 → 数据与内容管理 → 帮助”的顺序编排。\n"
    "每个功能章节先说明用途，再给出操作步骤和结果查看方法；页面截图来自 V2.3。\n"
    "若只关心某一项操作，可从目录直接跳到对应章节；遇到问题请先查阅第 12 章。",
)
page_break()

# ---------------------------------------------------------------------------
# 1 Manual guide
# ---------------------------------------------------------------------------
h1("1 手册说明")
para("本手册面向纪检监察数据智能辅助管理台的业务使用人员、内容管理员和数据管理员，介绍系统各功能的操作方法和常见问题。")
h2("1.1 系统能帮您做什么")
add_table(
    ["功能", "主要用途"],
    [
        ["法规检索", "输入业务问题，查找相关法规条文，查看带引用编号的参考回答和法规原文。"],
        ["数据问答", "用自然语言查询统计数据，查看表格、图表、数据来源和查询过程。"],
        ["文书起草", "根据线索记录起草《初步核实情况报告》，查看内容核验结果并下载 Word。"],
        ["线索核查", "按三条规则筛查补贴发放记录，查看命中明细，生成核查提示。"],
        ["数据资产", "查看数据目录、字段、质量和来源；接入新数据表并验证查询结果。"],
        ["内容管理", "新增、修改、停用、恢复法规和法条，查看变更记录并回滚。"],
        ["模型服务", "查看当前模型服务状态，切换本地模型、DeepSeek API 或离线模式。"],
        ["使用帮助", "查看快速上手、常见问题，下载本手册。"],
        ["系统信息", "查看系统版本、数据范围和使用边界。"],
    ],
    widths=[3.0, 13.2],
    font_size=9.2,
)
h2("1.2 使用前须知")
bullets([
    "系统输出只作检索、统计、文书草稿和线索辅助，不能替代人工调查、审核与定性量纪；正式文书、定性量纪和处分决定须由有权机关和人员依规依纪依法作出。",
    "当前工作区使用公开法规、公开采购公告与系统预置数据，不含真实案件信息；正式业务数据由管理员按制度完成审批、脱敏和权限配置后接入。",
    "法规内容请以官方最新文本为准；系统检索结果可能包含相似但并非直接适用的条文。",
    "处理内部敏感数据时，请遵守保密与权限规定；不得将敏感数据切换到公网 API 或未经批准的外部模型。",
    "首次使用建议先阅读第 2–3 章；进行法规检索或数据问答前，先确认左侧“模型选择”和当前工作区。",
])
callout(
    "一个重要区别",
    "“数据问答”用于查询已经接入的统计数据；“法规检索”用于查法规全文。\n"
    "如果您想找“最近新增/修改的法规条文”，可在“数据问答”中选择对应的常用问题；\n"
    "如果法规库还没有新增或修改记录，可以先到“内容管理”发布内容，再回来查询。",
)
page_break()

# ---------------------------------------------------------------------------
# 2 Getting started
# ---------------------------------------------------------------------------
h1("2 开始使用")
h2("2.1 打开系统")
para("在浏览器中访问管理员提供的系统地址。本机使用时，默认地址为 http://127.0.0.1:8501 。进入后默认显示“工作台”。")
h2("2.2 界面布局")
add_image("01_工作台.png", "图 2-1　工作台界面：左侧为模型选择与功能导航，右侧为当前页面内容")
para("左侧固定区域包含：")
bullets([
    "模型选择：选择当前使用的模型服务方式（详见 2.3）。",
    "功能导航：工作台、法规检索、数据问答、文书起草、线索核查、数据资产、内容管理、模型服务、使用帮助、系统信息。",
    "使用提示：系统输出仅供辅助参考，请结合原始材料人工复核。",
    "底部信息：当前法规条数与数据资产数量。",
])
para("右侧为当前功能页面。页面顶部显示页面名称、用途与分隔线；下方按“填写/选择 → 查看结果”的顺序排列。页面右上角常驻“更多”菜单，详见 2.5。")
h2("2.3 选择模型")
para("在左侧“模型选择”中选择服务方式；切换后，后续查询和起草会使用新的服务。")
add_table(
    ["选项", "适用场景", "说明"],
    [
        ["自动（本地优先）", "日常使用（推荐）", "优先使用本地可用模型；不可用时按配置回退。"],
        ["本地 Ollama", "本地模型已就绪", "使用本地安装的模型，数据不离开本机。"],
        ["DeepSeek API", "公开数据或经批准的脱敏数据", "使用云端模型；敏感数据不得使用。"],
        ["离线模式", "模型暂时不可用或不便调用模型", "不调用模型；使用本地检索、预置查询和标准模板继续工作。"],
    ],
    widths=[3.6, 5.2, 7.4],
    font_size=9,
)
para("左侧会显示当前模型状态。若当前显示“不可用”或需要离线工作，请直接切换到“离线模式”。")
h2("2.4 按任务选择入口")
add_table(
    ["我想……", "进入"],
    [
        ["查某条法规、处分规定或条文依据", "法规检索"],
        ["查统计数字、各村补贴人数、采购数据或最近新增/修改的法规条文", "数据问答"],
        ["起草《初步核实情况报告》", "文书起草"],
        ["查看补贴发放异常线索和核查提示", "线索核查"],
        ["查看数据目录或接入一张新数据表", "数据资产"],
        ["新增、修改、停用或回滚法规内容", "内容管理"],
        ["切换模型或查看模型状态", "模型服务"],
        ["下载用户手册、查看常见问题", "使用帮助"],
        ["查看系统版本和数据范围", "系统信息"],
    ],
    widths=[10.2, 6.0],
    font_size=9.2,
)
h2("2.5 右上角“更多”菜单")
para("页面右上角常驻一个“更多”菜单，点击后显示以下中文操作：")
add_table(
    ["菜单项", "作用"],
    [
        ["重新加载本页", "刷新当前页面内容；数据刷新或界面显示异常时可使用。"],
        ["使用帮助", "打开“使用帮助”页面，查看常见问题并下载手册。"],
        ["下载用户使用手册（PDF）", "将本手册的 PDF 版本保存到本地。"],
    ],
    widths=[5.6, 11.0],
    font_size=9.2,
)
add_image("11_更多菜单.png", "图 2-2　右上角“更多”菜单：菜单项全部为中文")
callout(
    "说明",
    "系统已移除原英文开发者菜单（包括 Rerun、Auto rerun、Clear cache、Print、Record screen 等）。\n"
    "这些入口主要面向开发与调试，不属于日常业务操作；如需刷新页面，请使用“重新加载本页”。\n"
    "如需录屏，请使用操作系统自带工具：macOS 可使用 Shift+Command+5 或 QuickTime Player，Windows 可使用系统自带录屏工具。",
)
h2("2.6 加载提示与操作反馈")
para("提交查询、生成草稿、生成核查提示或接入数据后，页面会显示一张加载提示卡片：左侧为旋转圆环，右侧为当前操作和骨架占位线。操作完成后，加载提示会自动替换为结果。")
add_image("12_加载状态.png", "图 2-3　加载提示：查询期间显示“正在理解问题并查询数据…”和骨架占位")
callout(
    "等待时怎么做",
    "请耐心等待，不要重复点击提交；如果等待时间较长，请先确认网络和“模型选择”中的服务状态。\n"
    "可点击右上角“更多 → 重新加载本页”重试；仍无法完成时，请联系系统管理员并提供操作时间与页面截图。",
)
h2("2.7 成功与错误提示")
para("每次查询、生成、接入或发布后，页面会在结果上方显示一条操作反馈。绿色表示操作成功，蓝色为信息提示，黄色为需要留意，红色表示操作未完成；反馈中会写明发生了什么以及下一步可以怎么做。")
add_image("13_成功提示.png", "图 2-4　成功提示：数据查询成功，显示返回行数与查询方式")
add_image("14_错误提示.png", "图 2-5　错误提示：说明原因并给出下一步建议")
para("部分错误提示下方可展开“查看技术详情（管理员）”。该区域面向系统管理员排查问题，普通用户无需展开。")
callout(
    "如何理解反馈",
    "绿色：操作已完成，例如“查询成功”“报告草稿已生成”“数据接入成功”。\n"
    "蓝色：信息提示；黄色：需要留意，例如引用提示或回退说明；红色：操作未完成，请按提示调整后重试。\n"
    "如果红色提示持续出现，请记录操作时间并联系系统管理员。",
)
page_break()

# ---------------------------------------------------------------------------
# 3 Workbench
# ---------------------------------------------------------------------------
h1("3 工作台")
para("工作台是进入系统后的默认页面，用于快速了解当前工作区状态并进入常用功能。")
h2("3.1 页面内容")
add_table(
    ["区域", "说明"],
    [
        ["顶部信息条", "显示当前工作区、数据范围、模型服务、数据资产数量和目录更新时间。"],
        ["统计卡片", "法规条文、数据资产、公开采购项目、补贴发放记录、当前模型。"],
        ["快速开始", "四个业务入口卡片：法规检索、数据问答、文书起草、线索核查；点击按钮直接进入。"],
        ["最近操作", "显示当前工作区最近 6 条操作记录：时间、模块、动作、状态。"],
        ["系统状态", "显示模型服务、DeepSeek API、数据资产、公务用车数据和系统版本。"],
    ],
    widths=[3.2, 13.0],
    font_size=9.2,
)
h2("3.2 开始使用建议")
steps([
    "如果第一次使用，先点击“快速开始”中的“法规检索”，体验一次查询或查看常用问题。",
    "需要统计数据时进入“数据问答”；若问题属于明细记录，可在“常用问题”中选择对应的固定问题。",
    "有线索需要形成报告时进入“文书起草”；需要核查异常补贴线索时进入“线索核查”。",
    "数据或法规内容发生变化时，分别到“数据资产”或“内容管理”处理。",
])
h2("3.3 最近操作与系统状态")
para("“最近操作”只显示当前工作区最近 6 条记录，用于快速回顾刚完成的操作；它属于工作台辅助信息，不替代正式审计。")
para("“系统状态”可快速确认模型是否就绪、数据资产是否完整、公务用车数据是否已接入以及当前系统版本。")
callout(
    "页面底部提示",
    "系统只提供检索、统计、草稿和线索辅助，不替代人工定性量纪；业务数据接入前应完成来源确认、脱敏与权限审批。",
)
page_break()

# ---------------------------------------------------------------------------
# 4 Regulation search
# ---------------------------------------------------------------------------
h1("4 法规检索")
para("法规检索用于根据业务问题查找相关法规条文，并给出带引用编号的参考回答。适合查询处分规定、监督执纪程序、监察措施等法规内容。")
add_image("02_法规检索.png", "图 4-1　法规检索：输入问题后查看参考回答与法规原文")
h2("4.1 操作步骤")
steps([
    "点击左侧“法规检索”。",
    "在“常用问题”中点击一个问题，或在“查询问题”中自行输入问题。",
    "如有需要，在“法规范围（可选）”中选择某一部法规；默认是“全部法规”。",
    "点击“查询法规”，等待参考回答和法规原文出现。",
])
h2("4.2 查看结果")
bullets([
    "参考回答：先看结论和依据；回答中的 [编号] 表示所依据的法规条文。",
    "法规原文：在下方“法规原文”中，按编号查看对应法规的标题、条号和条文正文；前两条默认展开。",
    "来源信息：每条原文下方显示法规全称和来源链接。",
    "“智能回答”与“法规检索结果”：前者表示由模型生成回答，后者表示当前只展示检索到的原文。",
])
h2("4.3 常用问题")
bullets([
    "党员违纪的处分种类有哪些？",
    "监督执纪工作规则对问题线索处置方式是怎么规定的？",
    "监察机关在调查中可以采取哪些措施？",
    "公职人员收受可能影响公正行使公权力的礼品礼金，会有什么后果？",
])
callout(
    "小提示",
    "如果没有找到相关条文，可换一个更具体的关键词，或把“法规范围”改为“全部法规”后再试。\n"
    "如参考回答与法规原文不一致，请以法规原文及官方最新文本为准。",
)
page_break()

# ---------------------------------------------------------------------------
# 5 Data Q&A
# ---------------------------------------------------------------------------
h1("5 数据问答")
para("数据问答用于用自然语言查询统计数据。它既支持已登记的指标口径和常用问题，也支持跨表分析：系统会在每次全库查询前实时读取当前所有表和视图的结构，由模型生成只读 SQL。结果来自当前工作区数据，并显示数据来源。")
add_image("03_数据问答.png", "图 5-1　数据问答：选择常用问题或输入问题，选择查询方式")
h2("5.1 操作步骤")
steps([
    "点击左侧“数据问答”。",
    "在“常用问题”中选择一个问题后点击“填入问题”，或直接在“问题”输入框中输入自己的问题。",
    "在“查询方式”中选择查询方式（默认“智能问答（推荐）”）；跨表关联或未登记指标可选“全库实时 SQL（实验）”。",
    "点击“开始查询”，在下方查看结果。",
])
h2("5.2 查询方式怎么选")
add_table(
    ["查询方式", "何时使用", "说明"],
    [
        ["智能问答（推荐）", "大多数情况", "系统自动选择合适的方式理解问题并返回结果。"],
        ["按指标口径查询", "希望使用已配置的统计指标", "按已登记的指标、维度和筛选条件查询。"],
        ["常用问题（固定查询）", "常用问题中有相同或相近的问题", "使用预置查询，结果稳定、便于核对。"],
        ["全库实时 SQL（实验）", "跨表关联、未登记指标或综合分析", "每次查询前实时读取当前全部表/视图结构、记录数及同名字段关联，由模型生成只读 SQL；需人工核对。"],
    ],
    widths=[3.9, 5.2, 7.1],
    font_size=9,
)
add_image("03b_数据问答_结果.png", "图 5-2　数据问答结果：查看数据来源、表格、图表并下载 CSV")
h2("5.3 常用问题")
bullets([
    "各省政府采购项目数量和预算总额排名；政府采购各采购阶段的项目数量和预算总额；",
    "预算金额最高的 5 个政府采购项目；",
    "各补贴项目的发放总额、发放人次和领取人数；各村领取补贴的人数和总金额；",
    "哪些人去世后仍在领取补贴；",
    "同一银行账号被多个不同人员使用的账号；同一人同一项目同一天同一金额重复领取的记录；",
    "最近新增的法规条文；最近修改的法规条文。",
])
h2("5.4 查看结果")
bullets([
    "结果上方的“数据来源”说明结果来自哪一类数据。",
    "结果表可以复制；有下载按钮时，可点击“下载结果 CSV”。",
    "结果超过 200 行时只展示前 200 行，请缩小查询范围。",
    "“查看查询过程（高级）”可展开查看查询计划和 SQL（供核对使用）；“数据表与口径说明”查看字段定义。",
])
callout(
    "关于“最近新增/修改的法规条文”",
    "这两个常用问题只统计在“内容管理”中新增或修改法条产生的记录；系统初始导入的 827 条不计入新增。\n"
    "如果当前返回 0 行，请先到“内容管理”新增或修改一条法条，再回到“数据问答”重新查询。\n"
    "如果暂时无法回答，请尝试常用问题或换一种更具体的问法；法规全文请使用“法规检索”。",
)
h2("5.5 全库实时 SQL 与实时表结构")
para("当问题需要跨表关联（例如人员、补贴、采购、车辆、法规之间），或者涉及尚未登记为指标口径的内容时，选择“全库实时 SQL（实验）”。系统会在每次查询前实时读取当前数据库的全部表和视图结构，包括字段类型、记录数、说明和同名字段关联，再由模型生成一条只读 SQL。")
para("在“当前可查询的全部表（实时读取 · N 个对象）”中，可以查看本次读取到的表名、类型、记录数、字段、说明，以及自动发现的同名字段关联（并标注唯一/多行）。新增或修改表后，不需要保存一份手工表结构映射：刷新页面或重新查询就会看到新结构。")
add_image("16_实时表结构.png", "图 5-3　实时表结构：全部表/视图、记录数、字段与同名字段关联")
bullets([
    "所有当前表/视图默认都在结构读取范围内；模型只看到结构、类型和少量说明，不接收业务明细数据。",
    "模型对跨表问题会尝试使用显式 JOIN；默认连接可参考自动发现的同名字段。",
    "“智能问答”在指标口径/常用问题不适用时，也会回退到全库实时 SQL；仍会显示结果来源与查询方式。",
    "模型生成的 SQL 仍经过只读连接、AST 校验、禁止写操作和最多 200 行限制。",
])
callout(
    "使用提示",
    "全库实时 SQL 属于实验能力，算法会尝试跨表关联，但关联字段、统计口径和行数放大仍需人工核对（例如一对多 JOIN 后不要把 COUNT(*) 当人数）。\n"
    "需要稳定口径时优先使用“按指标口径查询”或“常用问题”；涉及法规全文请使用“法规检索”。",
)
page_break()

# ---------------------------------------------------------------------------
# 6 Document drafting
# ---------------------------------------------------------------------------
h1("6 文书起草")
para("文书起草用于根据线索记录生成《初步核实情况报告》草稿，并辅助核对事实和法规依据。系统输出的是草稿，需要人工核对后使用。")
add_image("04_文书起草.png", "图 6-1　文书起草：选择线索记录，核对并编辑线索与核实情况")
h2("6.1 操作步骤")
steps([
    "点击左侧“文书起草”。",
    "在“选择线索记录”中选择一条线索；下方“线索与核实情况”会自动带入内容。",
    "根据需要展开并修改标题、反映对象、单位职务、线索来源、收到日期、反映问题、核实过程、初步核实发现、主要证据。",
    "按需勾选“使用智能起草”（默认勾选）；模型不可用时会自动使用标准模板。",
    "点击“生成报告草稿”，查看报告、内容核验和引用法规。",
])
h2("6.2 线索字段说明")
add_table(
    ["字段", "填写说明"],
    [
        ["报告标题", "报告的名称，默认根据线索标题生成。"],
        ["反映对象 / 单位职务", "被反映人员姓名及其单位职务。"],
        ["线索来源 / 收到日期", "如“群众实名举报”“巡察移交”，以及收到线索的日期。"],
        ["反映问题", "线索反映的主要问题。"],
        ["核实过程", "核查组已开展的核实工作。"],
        ["初步核实发现", "目前初步核实得到的事实和发现。"],
        ["主要证据", "已取得的证据材料清单。"],
    ],
    widths=[3.6, 12.6],
    font_size=9.2,
)
add_image("04b_文书起草_结果.png", "图 6-2　文书起草结果：查看报告草稿、内容核验与引用法规")
h2("6.3 查看与下载")
bullets([
    "报告草稿：正文包含线索来源、初步核实情况、主要证据、相关法规、处理建议、说明等章节。",
    "内容依据：可展开查看事实与法规引用的对应关系，便于核对。",
    "内容核验：列出格式或引用方面需要留意的问题；没有明显格式问题也会提示仍需人工核对。",
    "引用法规：按 [编号] 查看对应条文；请以原文为准。",
    "下载：可下载 Markdown 或 Word（.docx）；文件名默认使用“初步核实情况报告_草稿”。",
])
callout(
    "请务必人工核对",
    "智能起草未通过内容校验时会自动使用标准模板；无论哪种方式，正式使用前均需核对事实、证据、法规条款和程序表述。\n"
    "如需更换线索，请在“选择线索记录”中重新选择，已编辑的内容会被新线索覆盖。",
)
page_break()

# ---------------------------------------------------------------------------
# 7 Clue screening
# ---------------------------------------------------------------------------
h1("7 线索核查")
para("线索核查按规则对补贴发放记录进行筛查，帮助快速定位可能异常、需要进一步核实的线索。规则命中只是线索提示，不是违纪违法认定。")
add_image("05_线索核查.png", "图 7-1　线索核查：规则命中概览、命中分布与三条规则")
h2("7.1 核查规则")
add_table(
    ["规则", "名称", "判断逻辑", "风险提示"],
    [
        ["R1", "死亡后继续领取", "人员死亡日期之后仍有补贴发放记录。", "高"],
        ["R2", "疑似重复发放", "同一人员、同一项目、同一发放日期、同一金额出现多笔记录。", "中"],
        ["R3", "多人共用银行账号", "同一银行账号关联多个不同人员。", "中（弱信号）"],
    ],
    widths=[1.2, 3.4, 8.9, 2.7],
    font_size=9,
)
h2("7.2 操作步骤")
steps([
    "点击左侧“线索核查”，系统自动运行规则并显示结果。",
    "点击“重新筛查”可重新计算；上方显示规则命中记录、有命中的规则和规则校验信息。",
    "查看“命中分布”图和三条规则卡片；在“命中明细”中切换 R1/R2/R3 标签，查看每条记录。",
    "可下载单条规则明细 CSV，或下载全部命中记录 CSV。",
])
h2("7.3 核查提示")
para("在“核查提示”区域点击“生成核查提示”，系统会根据规则命中统计生成一段不超过 250 字的提示；也可以直接查看系统默认的标准提示。")
add_image("05b_线索核查_提示.png", "图 7-2　线索核查提示：根据命中统计生成，内容仅供辅助参考")
para("“规则校验”区域显示预设场景的核对结果，用于确认规则配置与数据链路是否正常；它不代表真实场景的误报率或检出率。")
callout(
    "注意",
    "规则命中只表示值得进一步核实；共用账号等属于弱信号，需要结合家庭共用、代领授权等合理情形逐项排除。\n"
    "核查结论应结合原始材料、证据和有关规定作出，不能仅凭规则命中定性。",
)
page_break()

# ---------------------------------------------------------------------------
# 8 Data assets
# ---------------------------------------------------------------------------
h1("8 数据资产")
para("数据资产页面用于查看当前工作区的数据目录、字段、质量和来源，也可完成新增数据表的质检、接入与查询验证。")
add_image("06_数据资产.png", "图 8-1　数据资产：数据目录、数据级别与查看详情")
h2("8.1 查看数据目录")
bullets([
    "顶部显示数据资产、公开数据、内部数据和公务用车数据接入状态。",
    "“数据目录”列出每项数据资产的名称、类型、记录数、数据级别、状态和主要用途。",
    "在“查看数据资产字段与用途”中选择资产，可查看来源、用途、质量口径、字段和加工链路。",
    "“党纪法规知识库”详情中提供“去内容管理”按钮，便于直接维护法规内容。",
])
h2("8.2 新增数据表")
add_image("06b_数据接入.png", "图 8-2　新增数据表：数据预览、质量检查、接入与查询验证")
steps([
    "在“数据资产”页面找到“新增数据表：公务用车使用记录”。",
    "查看数据预览、记录数、字段数、车辆数和周末记录，确认数据符合预期。",
    "查看“数据质检”结果；当前字段完整性、关键字段非空、主键唯一、日期可解析和里程数值检查均通过。",
    "点击“执行接入”；若已接入，可点击“重新接入”刷新数据。",
    "页面显示接入成功提示后，在“查询验证”中查看按用途统计的用车次数与里程；也可点击“去数据问答验证”，尝试“各车辆的行驶里程合计”等问题。",
])
callout(
    "数据说明",
    "当前工作区数据由公开数据与系统预置数据组成，不含真实案件信息。\n"
    "接入新表前，请确认数据来源、字段口径与使用范围；当前数据文件为 vehicle_usage.csv，共 180 条、12 个字段。",
)
page_break()

# ---------------------------------------------------------------------------
# 9 Regulation content management
# ---------------------------------------------------------------------------
h1("9 法规内容管理")
para("法规内容管理用于维护法规和条文内容。修改保存后，法规检索和文书起草会立即使用新内容；每次变更都会保留记录，可查看并回滚。")
add_image("07_内容管理.png", "图 9-1　法规内容管理：选择操作类型并编辑法条")
h2("9.1 修改或停用法条")
steps([
    "在“操作类型”中选择“修改法条”。",
    "选择“选择法规”，可按条号或关键词筛选，然后选择要修改的法条。",
    "修改“条号”或“法条正文”，填写“变更说明”和“操作人”。",
    "勾选确认项后点击“保存并发布修改”；如果要停用该法条，点击“停用该法条”。",
    "停用后的法条不会出现在法规检索和文书引用中；在“修改法条”中仍可看到，并可点击“恢复该法条”。",
])
para("每个法条下方还提供“该法条的最近版本记录”，可展开查看历史操作。")
h2("9.2 新增法条")
steps([
    "在“操作类型”中选择“新增法条”。",
    "选择所属法规，填写条号、法条正文、变更说明和操作人。",
    "勾选确认项后点击“新增并发布法条”；新法条会自动排在末尾，并立即进入法规检索和文书引用。",
])
h2("9.3 新增法规")
steps([
    "在“操作类型”中选择“新增法规”。",
    "填写法规编码（小写英文、数字或下划线）、法规全称、法规简称、来源链接、备注等。",
    "填写首条法条的条号与正文；其余条款可在创建后到“新增法条”继续补充。",
    "填写变更说明和操作人，勾选确认项后点击“新增法规并发布”。",
])
add_image("07b_内容管理_变更记录.png", "图 9-2　变更记录：查看变更详情、变更前/后内容与回滚")
h2("9.4 查看变更记录与回滚")
steps([
    "在“操作类型”中选择“变更记录”。",
    "在列表中选择一条记录，查看变更编号、操作人、变更说明以及变更前/变更后的内容。",
    "对于有旧版本的法条修改记录，填写“回滚操作人”，勾选确认项后点击“回滚此变更”，该法条会恢复为这次变更之前的版本。",
    "新增记录没有可回滚的旧版本；可到“修改法条”中停用或继续修改。",
])
callout(
    "维护提醒",
    "保存即生效。正式法规修订请以官方发布文本为准，并填写清楚的变更说明；涉及发布审核的，请按单位制度履行审批。\n"
    "法规检索与文书引用会使用最新内容；旧版本仍保留在变更记录中。",
)
page_break()

# ---------------------------------------------------------------------------
# 10 Model service & help
# ---------------------------------------------------------------------------
h1("10 模型服务与使用帮助")
h2("10.1 模型服务")
para("“模型服务”页面显示当前模型、本地模型、DeepSeek API 和离线模式的状态，以及四种服务方式的适用场景。")
add_image("08_模型服务.png", "图 10-1　模型服务：查看状态并了解不同服务方式")
bullets([
    "切换模型：在左侧“模型选择”中选择“自动（本地优先）”“本地 Ollama”“DeepSeek API”或“离线模式”。",
    "当前模型不可用或网络受限时，可切换至“离线模式”，仍可进行法规检索、数据问答常用问题、文书标准模板和线索规则核查。",
    "DeepSeek API 仅用于公开数据或按制度允许的脱敏数据；敏感数据请使用本地模型或离线模式。",
])
callout(
    "测试模型接口",
    "在“模型服务”页面点击“测试当前模型连接”，系统会向当前模型发送一次最小请求。\n"
    "成功时显示“接口连接成功”和响应耗时；失败时显示原因与下一步建议，可切换到“离线模式”继续使用。",
)
add_image("15_模型连接.png", "图 10-2　接口连通性检查：显示“接口连接成功”和响应耗时")
h2("10.2 使用帮助")
para("“使用帮助”页面提供快速上手步骤、用户使用手册下载和常见问题。")
add_image("09_使用帮助.png", "图 10-3　使用帮助：下载用户使用手册、查看常见问题")
para("点击“下载用户使用手册（Word）”或“下载用户使用手册（PDF）”，可保存本手册。页面下方还列出模型不可用、数据问答无结果、新增数据表、维护法规等常见问题的快速入口。")
page_break()

# ---------------------------------------------------------------------------
# 11 System info
# ---------------------------------------------------------------------------
h1("11 系统信息")
para("“系统信息”页面显示系统版本、数据范围、使用边界和文档位置。")
add_image("10_系统信息.png", "图 11-1　系统信息：版本、数据范围、使用边界与文档")
h2("11.1 当前数据范围")
bullets([
    "公开法规：7 部（初始导入 827 条；可在内容管理维护）；公开采购公告：369 条；",
    "补贴发放记录：664 条（320 名人员）；公务用车使用记录：180 条；",
    "当前工作区数据由公开数据与系统预置数据组成，不含真实案件信息；正式使用时由管理员完成数据审批、脱敏和权限配置后接入。",
])
h2("11.2 使用边界")
bullets([
    "系统输出用于法规检索、统计查询、文书草稿与线索辅助，不替代人工调查、审核与定性量纪。",
    "正式文书、定性量纪与处分决定须由有权机关和人员依规依纪依法作出。",
    "法规内容请以官方最新文本为准。",
])
page_break()

# ---------------------------------------------------------------------------
# 12 FAQ
# ---------------------------------------------------------------------------
h1("12 常见问题")
faqs = [
    ("为什么数据问答查不到结果？", "先尝试“常用问题”，或把问题问得更具体，例如说明对象、范围或指标。法规全文请改用“法规检索”。"),
    ("为什么“最近新增的法规条文”返回 0 行？", "系统初始导入的 827 条不算新增；请先到“内容管理”新增或修改一条法条并发布，再回到“数据问答”查询。"),
    ("怎样让新法条出现在法规检索和文书引用中？", "在“内容管理”中保存并发布，页面会立即使用新内容；无需重启系统。"),
    ("模型暂时不可用怎么办？", "在左侧“模型选择”切换至“离线模式”，可继续使用法规检索、常用问题、标准模板和规则核查。"),
    ("在哪里下载查询结果或生成的文件？", "数据问答可下载 CSV；线索核查可下载单条规则或全部命中明细 CSV；文书起草可下载 Markdown 和 Word。"),
    ("如何在表格中查看完整结果？", "数据问答结果超过 200 行时只展示前 200 行，请缩小查询范围（如限定月份、地区或指标）。"),
    ("如何新增一张数据表？", "进入“数据资产”，在“新增数据表”区域查看数据预览与质检，点击“执行接入”，完成后查看查询验证。"),
    ("如何修改或回滚法规内容？", "进入“内容管理”，选择“修改法条/新增法条/新增法规”；历史记录在“变更记录”中，可查看并回滚有旧版本的法条修改。"),
    ("系统能否直接给出定性或处分结论？", "不能。系统只提供检索、统计、草稿和线索辅助；定性量纪应由有权机关和人员依规依纪依法作出。"),
    ("当前数据是真实案件数据吗？", "不是。当前工作区使用公开数据与系统预置数据，不含真实案件信息；正式使用时由管理员接入经审批的数据。"),
    ("右上角“更多”菜单能做什么？", "可以重新加载本页、打开使用帮助、下载用户使用手册（PDF）。原英文开发者菜单已移除。"),
    ("需要录屏时怎么办？", "系统不内置录屏入口。macOS 可使用 Shift+Command+5 或 QuickTime Player；Windows 可使用系统自带录屏工具；请按单位保密要求保存和分享。"),
    ("等待查询结果时页面提示“正在查询…”怎么办？", "请稍候，完成后结果会自动显示；如果等待较长，请确认模型服务和网络状态，也可通过右上角“更多 → 重新加载本页”重试，避免重复提交。"),
    ("页面上的绿色或红色提示是什么意思？", "绿色表示操作成功；红色表示未完成，下方会说明原因和建议。蓝色为信息提示，黄色为需要留意；管理员可展开“查看技术详情”排查。"),
    ("如何确认模型接口是否正常？", "进入“模型服务”，点击“测试当前模型连接”。成功会显示“接口连接成功”和响应耗时；失败会给出原因建议，可切换“离线模式”继续使用。"),
    ("“全库实时 SQL”怎么知道当前有哪些表？", "每次查询前实时读取 DuckDB 的当前全部表/视图结构、记录数和字段唯一性，并自动发现同名字段关联；不需要手工保存数据库映射。"),
    ("新增表或字段后要改代码吗？", "全库实时 SQL 会自动读取新表/字段；如果想纳入指标口径或常用问题，需要按数据接入流程登记并测试。"),
    ("如何联系支持人员？", "请联系系统管理员，并说明操作时间、所在页面、问题描述和截图，便于快速定位。"),
]
for q, a in faqs:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(1)
    set_run(p.add_run("问：" + q), size=10, bold=True, color=BLUE_DARK)
    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(5)
    set_run(p2.add_run("答：" + a), size=10, color=INK)
page_break()

# ---------------------------------------------------------------------------
# 13 Appendix
# ---------------------------------------------------------------------------
h1("13 附录：常用问题速查")
h2("13.1 数据问答常用问题")
add_table(
    ["主题", "可以直接输入的问题"],
    [
        ["政府采购", "各省政府采购项目数量和预算总额排名；政府采购各采购阶段的项目数量和预算总额；预算金额最高的 5 个政府采购项目"],
        ["惠民补贴", "各补贴项目的发放总额、发放人次和领取人数；各村领取补贴的人数和总金额；哪些人去世后仍在领取补贴"],
        ["异常线索", "同一银行账号被多个不同人员使用的账号；同一人同一项目同一天同一金额重复领取的记录"],
        ["法规内容", "最近新增的法规条文；最近修改的法规条文"],
    ],
    widths=[2.8, 13.4],
    font_size=9,
)
h2("13.2 界面术语")
add_table(
    ["术语", "含义"],
    [
        ["常用问题", "系统已配置的固定问题；点击“填入问题”即可使用，结果稳定、便于核对。"],
        ["智能问答（推荐）", "由系统自动选择合适方式理解问题并查询，适合日常使用。"],
        ["按指标口径查询", "按已登记的统计指标、维度和筛选条件查询。"],
        ["全库实时 SQL（实验）", "每次查询前实时读取当前全部表结构，由模型生成只读 SQL；适合跨表分析，需人工核对。"],
        ["智能起草", "由模型生成文书叙述，并关联线索事实和法规依据；失败时使用标准模板。"],
        ["标准模板", "不调用模型时，使用固定结构自动生成的文书草稿。"],
        ["规则命中", "某条补贴发放记录符合核查规则，仅表示需要进一步核实。"],
        ["规则校验", "用于核对规则配置和数据处理是否正常；不代表实际检出率。"],
        ["变更记录", "法规内容新增、修改、停用、恢复或回滚的历史记录。"],
        ["内容依据", "文书中事实和法规引用的对应关系，便于逐项核对。"],
    ],
    widths=[4.0, 12.2],
    font_size=9,
)
para("")
para("本手册仅说明系统使用方法。业务规则、权限要求和数据接入流程以本单位制度及管理员配置为准；技术架构、接口、模型与部署说明请查阅《技术方案与架构设计》。", size=8.5, color=MUTED)
OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(f"wrote {OUT}")
