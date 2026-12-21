"""生成《纪检监察数据智能辅助系统 使用说明书》DOCX。

运行：<bundled python> scripts/build_user_guide.py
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
IMG = ROOT / "docs" / "images"
OUT = ROOT / "docs" / "系统使用指南.docx"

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
r = fp.add_run("纪检监察数据智能辅助系统 · 使用说明书　　")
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
set_run(p.add_run("系统使用指南"), size=9, color="BBD7F5")
p = cell.add_paragraph()
p.paragraph_format.space_before = Pt(10)
set_run(p.add_run("纪检监察数据智能辅助管理台"), size=23, bold=True, color="FFFFFF")
p = cell.add_paragraph()
set_run(p.add_run("使用说明书"), size=18, bold=True, color="FFFFFF")
p = cell.add_paragraph()
set_run(p.add_run("本地演示版 · 实操指南"), size=10.5, color="DCEBFF")

para("")
para("")
para("版本：V1.5　｜　日期：2026-12-21", size=11, color=BLUE_DARK, bold=True)
para("用途：系统演示、操作培训与内部方法验证", size=10.5, color=MUTED)
para("数据：公开法规与公开采购公告 + 程序生成的合成业务数据", size=10.5, color=MUTED)
para("")
callout(
    "使用前必读",
    "本演示系统只做方法验证，不代表任何纪检监察机关的正式系统。\n"
    "所有业务数据均为程序生成的合成数据；法规与采购数据来自公开渠道。\n"
    "系统输出只作检索、草稿和线索辅助，不能替代人工调查、审核与定性量纪。",
)
para("")
para("视觉风格：蓝白高对比金融风（仅作视觉风格参考，不代表与任何金融机构存在关联）。", size=8.5, color=MUTED)
para("本手册随系统版本更新；如界面或配置有调整，以运行中的系统和 README 为准。", size=8.5, color=MUTED)
page_break()

# ---------------------------------------------------------------------------
# Document info
# ---------------------------------------------------------------------------
h1("文档信息")
add_table(
    ["项目", "内容"],
    [
        ["文档名称", "纪检监察数据智能辅助管理台 使用说明书"],
        ["版本 / 日期", "V1.5 / 2026-12-21"],
        ["适用系统", "纪检监察数据智能辅助管理台（jiwei-demo 本地演示版，Streamlit 单页应用）"],
        ["适用对象", "演示讲解人员、系统使用人员、内部评审人员"],
        ["默认模型", "Qwen2.5-Coder-3B（本地 Ollama）；DeepSeek API 已配置可选；0.5B 可用作降级"],
        ["数据范围", "7 部公开法规（827 条）、369 条公开采购公告、合成监督业务数据（人员 320、补贴 664、公车模拟表 180）；无真实案件数据"],
        ["文档性质", "内部演示/培训资料；不是正式制度、不是法律意见、不是办案指南"],
    ],
    widths=[3.4, 12.8],
    font_size=9.5,
)
callout(
    "本版更新（V1.5）",
    "1. P2 新增法规内容变更示例：“最近新增的法规条文”“最近修改的法规条文”（来自 regulation_content_updates）；\n"
    "2. 新增领域守卫：法规问题不会再被强行映射成补贴/采购/公车统计，未收录问题给出明确引导；\n"
    "3. 自由 SQL 的表结构说明与数据字典加入法规内容三表/变更视图，支持更自由的只读分析；\n"
    "4. 明确“语义层不是自动把整库 schema 交给模型”：新表/新指标需先登记语义层并评测；\n"
    "5. 继承 V1.4 的内容维护（新增/修改/停用/回滚、保存即重建 BM25）与前版全部能力。",
)
callout(
    "阅读建议",
    "第一次使用：先读第 1–4 章，了解边界、架构和界面；\n"
    "准备演示：重点读第 5–9 章，按 P1→P2→P3→P4→数据资产顺序操作，再看第 11 章；\n"
    "系统维护与内网部署：重点读第 10、12–14 章和附录。",
)
page_break()

# ---------------------------------------------------------------------------
# TOC
# ---------------------------------------------------------------------------
h1("目录")
toc_items = [
    ("1", "文档说明", "目的、对象、范围与术语约定"),
    ("2", "系统概述", "功能总览、架构、技术选型与边界"),
    ("3", "启动与访问", "环境、一键启动、停止与健康检查"),
    ("4", "管理台导览", "工作台、快捷入口、最近操作、系统状态与导航"),
    ("5", "P1 法规检索", "按条检索、引用原文核对"),
    ("6", "P2 语义问数", "规则、领域守卫、法规内容变更查询、QueryPlan、SQL 与评测"),
    ("7", "P3 文书辅助", "结构化生成、事实/引用绑定、校核与导出"),
    ("8", "P4 线索筛查", "三条规则、明细、自检与 AI 核查提示"),
    ("9", "数据资产、新表接入与内容维护", "数据目录、质检、落库、语义扩展、法规维护与回滚"),
    ("10", "模型、接口与内网部署", "本地 Ollama、DeepSeek API、离线模式与部署清单"),
    ("11", "使用指南与系统说明", "快速上手、说明书下载、系统信息与评测"),
    ("12", "数据与维护", "数据目录、重建命令、评测与日志"),
    ("13", "常见问题排查", "启动、模型、页面、数据接入、导出等问题处理"),
    ("14", "安全与合规", "数据边界、密钥管理与人工复核"),
    ("15", "附录", "示例问题、关键命令、文件清单与修订记录"),
]
for num, title, desc in toc_items:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.left_indent = Cm(0.1)
    set_run(p.add_run(f"{num}　"), size=11, bold=True, color=BLUE)
    set_run(p.add_run(title), size=11, bold=True, color=BLUE_DARK)
    set_run(p.add_run(f"　　{desc}"), size=9.5, color=MUTED)
para("")
callout(
    "8 分钟演示动线",
    "工作台 → 法规检索问“党员违纪的处分种类有哪些？” → 语义问数问“各村领取补贴的人数”与“哪些人去世后仍在领取补贴” → "
    "新表接入后问“各车辆的行驶里程合计” → 文书辅助生成初核报告 → 线索筛查看命中与核查提示 → 数据资产看接入流程 → 模型与接口讲内网部署。",
)
page_break()

# ---------------------------------------------------------------------------
# 1. 文档说明
# ---------------------------------------------------------------------------
h1("1 文档说明")
h2("1.1 编写目的")
para("本手册用于说明“纪检监察数据智能辅助系统”本地演示版的功能、操作步骤、技术边界与维护方式，帮助使用者在较短时间里完成一次完整、可解释、可复核的演示，并在后续扩展时知道应当从哪里入手。")
h2("1.2 适用对象")
bullets([
    "演示讲解人员：按本手册第 5–9 章操作，可完成 P1–P4 与数据资产演示。",
    "系统使用人员：了解查询方式、结果含义、引用核对与导出方法。",
    "内部评审/技术人员：查看架构、模型模式、评测结果、安全边界与维护命令。",
])
h2("1.3 使用范围与免责声明")
bullets([
    "系统仅用于公开数据与合成数据上的方法演示、培训和内部评审，不是任何机关或单位的正式业务系统。",
    "系统输出（检索结果、SQL、草稿、规则命中、AI 摘要）仅作辅助参考，不构成违纪违法认定、处分决定或法律意见。",
    "任何定性量纪、处分决定都必须由有权机关和人员依规依纪依法作出。",
    "不要将真实案件材料、未公开举报、个人敏感信息录入本演示环境或发送到未经批准的外部模型。",
    "配色采用蓝白高对比金融视觉风格，仅作视觉风格参考，不代表与任何金融机构存在合作、隶属或授权关系。",
])
h2("1.4 术语与约定")
add_table(
    ["术语", "本手册中的含义"],
    [
        ["P1", "法规检索问答：基于本地法规索引的检索与大模型回答。"],
        ["P2", "语义问数：模型输出 QueryPlan JSON，程序编译 SQL 后执行的聚合问数。"],
        ["P3", "文书辅助：结构化生成《初步核实情况报告》草稿并做事实/引用校验。"],
        ["P4", "线索筛查：对合成补贴数据运行可解释规则，输出命中与核查提示。"],
        ["QueryPlan", "语义层的查询计划对象，包括 domain、metrics、dimensions、filters、sort、limit。"],
        ["DuckDB", "本地嵌入式列式分析数据库，本系统用只读连接承接 P2/P4 查询。"],
        ["Ollama", "本地大模型运行时，默认加载 qwen2.5-coder:3b。"],
        ["LLM", "大语言模型；本系统支持本地 Ollama、DeepSeek API、离线规则三种方式。"],
    ],
    widths=[3.4, 12.8],
)

# ---------------------------------------------------------------------------
# 2. 系统概述
# ---------------------------------------------------------------------------
h1("2 系统概述")
h2("2.1 功能总览")
add_table(
    ["编号", "模块", "输入", "输出", "关键约束"],
    [
        ["P1", "法规检索问答", "中文问题、可选限定法规", "回答 + [编号] 引用 + 检索原文", "回答只能引用检索到的条文；不编造条款"],
        ["P2", "语义问数", "中文聚合问题 / 示例问题", "QueryPlan + SQL + 表格/图表", "只支持聚合/分组问数；只读 DuckDB；明细类走示例回退"],
        ["P3", "文书辅助", "合成线索事实（可编辑）", "结构化草稿 + 事实/引用绑定 + 校核 + Word", "不编造事实、不作定性量纪；人工定稿"],
        ["P4", "线索筛查", "合成补贴数据；三条规则", "命中证据表、统计、CSV、核查提示", "命中是线索，不是违纪违法认定；R3 为弱信号"],
    ],
    widths=[1.1, 2.8, 4.0, 5.0, 3.5],
    font_size=8.8,
)
h3("管理台产品化页面")
add_table(
    ["页面", "职责", "关键内容"],
    [
        ["工作台", "任务入口与运行态", "快捷入口、数据/模型状态、最近操作、推荐流程"],
        ["数据资产", "数据目录与接入", "资产清单、字段、质量、新表接入模拟、验收查询"],
        ["内容维护", "法规内容运营", "新增法规/法条、修改、停用、变更记录、回滚；P1/P3 即时生效"],
        ["模型与接口", "模型服务与部署", "本地 Ollama、DeepSeek API、离线兜底、语义问数数据流、内网部署清单"],
        ["使用指南", "帮助与交付", "快速开始、说明书 Word/PDF 下载、常见问题"],
        ["系统说明", "架构与边界", "技术选型、P2 评测、数据合规边界"],
    ],
    widths=[2.8, 3.8, 9.8],
    font_size=8.8,
)
h2("2.2 系统架构与数据流")
para("系统采用“数据层 → 数据资产 / 能力层 → 管理台展示层”的单机结构：")
bullets([
    "数据层：7 部公开法规的逐条 JSONL；DuckDB 中的公开采购表、合成人员表、合成补贴发放表、模拟接入的 vehicle_usage，以及法规内容三表（documents / articles / change_log）；YAML 语义层（可在 extensions/ 扩展）；40 题评测集。",
    "数据资产：数据目录 data/catalog/datasets.json 记录来源、敏感等级、记录数、质量与用途；新表通过质检、落库、目录登记和语义扩展后，才进入语义问数。法规内容以 DuckDB 为主库，JSONL/BM25 是保存后重建的物化索引。",
    "能力层：BM25 法规检索、P2 语义层与 QueryPlan 编译、P3 结构化文书生成、P4 规则引擎；统一由 LLMClient 选择本地模型、DeepSeek API 或离线模式。",
    "展示层：Streamlit 单页管理台，左侧为模型服务与功能导航，右侧展示工作台、P1–P4、数据资产、模型与接口、使用指南、系统说明。",
    "审计留痕：工作台展示最近操作（演示级）；P2 展示 QueryPlan 与 SQL；P3 展示事实/引用绑定；P4 展示每条命中的 payment_id 与原始字段；模型回答均提示人工核对。",
],)
h2("2.3 技术选型")
add_table(
    ["层", "选型", "原因"],
    [
        ["界面", "Streamlit 1.68", "单页多模块快速搭建；Python 栈便于扩展和演示。"],
        ["分析库", "DuckDB 2.0", "本地单文件、聚合快；只读连接和 SQL 校验易于控制。"],
        ["法规检索", "JSONL + BM25（jieba）", "无向量库依赖，逐条可引用，离线可用。"],
        ["P2 语义层", "YAML + QueryPlan JSON + 程序编译 SQL", "模型不自由写 SQL；指标与口径受控；评测可重复。"],
        ["P3 结构化", "JSON 两字段 + fact_id/cite_id 校验", "模型只写叙述；事实与引用由程序绑定；失败回退模板。"],
        ["数据接入", "CSV → 质检 → DuckDB → 数据目录 → 语义扩展", "新表接入可重复模拟；正式接入需审批、脱敏、权限与审计。"],
        ["默认模型", "Qwen2.5-Coder-3B（本地 Ollama）", "在本地质量与时延之间平衡；16GB 内存可运行。"],
        ["可选模型", "DeepSeek API；Qwen2.5-0.5B", "API 提升效果；0.5B 用于低资源/对照。"],
        ["文档导出", "python-docx", "草稿/说明书可生成 Word 并由 LibreOffice 转 PDF。"],
    ],
    widths=[2.7, 5.7, 7.7],
    font_size=8.8,
)
h2("2.4 模型模式说明")
add_table(
    ["界面选项", "行为", "建议场景"],
    [
        ["自动（本地优先）", "检测到本地 Ollama 模型则优先本地；否则 DeepSeek API；否则离线。", "默认；演示稳定，本地为主。"],
        ["本地 Ollama", "强制使用 OLLAMA_MODEL（默认 qwen2.5-coder:3b）。", "断网、内网或强调数据不出本机。"],
        ["DeepSeek API", "调用 DeepSeek（需 .env 中配置 DEEPSEEK_API_KEY）。", "公开/合成数据演示；需要更好生成效果时。"],
        ["离线规则", "不调用模型：P1 显示检索原文；P2 示例库；P3 模板；P4 规则模板。", "模型不可用、网络不通或只讲规则时。"],
    ],
    widths=[3.2, 8.0, 5.0],
    font_size=8.8,
)
callout(
    "当前环境状态",
    "本机已安装并导入 qwen2.5-coder:3b（默认）与 qwen2.5:0.5b；DeepSeek API 已配置且连通性验证通过。\n"
    "默认显示“自动（本地优先）”；如需让 DeepSeek 参与演示，在左侧“模型服务”中切换为“DeepSeek API”。\n"
    "密钥只保存在本地 .env 文件（权限 600），不在界面、手册、日志中展示。",
)

# ---------------------------------------------------------------------------
# 3. 启动与访问
# ---------------------------------------------------------------------------
h1("3 启动与访问")
h2("3.1 环境要求")
bullets([
    "已验证环境：macOS、Apple M1 Pro、16GB 内存、Python 3.11。",
    "运行依赖：项目 .venv 中的 Streamlit、DuckDB、pandas、rank-bm25、jieba、openai、python-docx、PyYAML 等。",
    "本地模型：Ollama 运行时（项目内置 0.40.23 二进制）与 Qwen2.5-Coder-3B GGUF；模型文件位于 .models/ 和 .ollama/models/。",
    "磁盘：首次运行建议预留约 4GB 可用空间（含模型与数据产物）。",
])
h2("3.2 一键启动")
steps([
    "打开终端，进入项目目录：cd /Users/Zhuanz/Documents/deepseek-harness/default-workspace/jiwei-demo",
    "执行：./run_demo.sh",
    "等待终端显示“[4/4] 启动 Streamlit”；浏览器打开 http://127.0.0.1:8501。",
    "首次启动会自动创建虚拟环境、生成/解析数据、构建 DuckDB、启动本地 Ollama 并导入模型（如尚未导入）。",
])
callout("启动成功标志", "终端出现“Uvicorn server started on 127.0.0.1:8501”；浏览器中能看到蓝白主题的“纪检监察数据智能辅助管理台”。")
h2("3.3 手工启动与离线模式")
code_block([
    "cd /Users/Zhuanz/Documents/deepseek-harness/default-workspace/jiwei-demo",
    "source .venv/bin/activate",
    ".venv/bin/python -m streamlit run streamlit_app.py \\",
    "  --server.port 8501 --server.address 127.0.0.1 --server.headless true",
])
para("不启动模型时，可在界面左侧选择“离线规则”，仍可演示 P1 检索原文、P2 示例库、P3 模板与 P4 规则模板。")
h2("3.4 健康检查、停止与重启")
bullets([
    "健康检查：curl http://127.0.0.1:8501/_stcore/health 应返回 ok。",
    "停止：在运行 ./run_demo.sh 的终端按 Ctrl+C；若以后台方式启动，则结束该项目对应的 Streamlit 进程。",
    "重启：再次执行 ./run_demo.sh；修改 .env 或 .streamlit/config.toml 后需要重启 Streamlit。",
    "端口冲突：PORT=8502 ./run_demo.sh，然后访问 http://127.0.0.1:8502。",
    "局域网临时访问：HOST=0.0.0.0 ./run_demo.sh；正式内网应由 Nginx/SSO 反向代理并配置防火墙，不建议直接裸露端口。",
    "Linux 服务器：脚本自动寻找 python3.11 / python3，也可用 PYTHON_BIN=/path/to/python3.11 ./run_demo.sh 指定；Ollama 需安装 Linux 版本。",
    "运行日志：Streamlit 输出在终端；Ollama 日志在项目 .run/ollama.log。",
])
h2("3.5 首次初始化与模型准备")
bullets([
    "如果 data/processed/ 缺少 regulations.jsonl 或 jiwei_demo.duckdb，run_demo.sh 会自动执行生成与构建脚本。",
    "如果模型未导入，脚本优先使用 .models/ 中已下载的 GGUF 导入 Ollama；若本机有其他 Ollama 模型，也可改 .env 中 OLLAMA_MODEL。",
    "模型下载受网络影响较大；本机使用 ModelScope 下载 3B GGUF 约 2.1GB，导入后模型名为 qwen2.5-coder:3b。",
])

# ---------------------------------------------------------------------------
# 4. 管理台导览
# ---------------------------------------------------------------------------
h1("4 管理台导览")
h2("4.1 左侧边栏")
bullets([
    "品牌区：显示“监督执纪 / 数据智能辅助”；顶部蓝色细条为主题色。",
    "模型服务：下拉选择自动（本地优先）、本地 Ollama、DeepSeek API、离线规则。下方显示当前服务与模型；若 DeepSeek API 已配置会给出提示。",
    "功能导航：依次为工作台、法规检索、语义问数、文书辅助、线索筛查、数据资产、内容维护、模型与接口、使用指南、系统说明。",
    "演示声明：固定提示公开/合成数据、演示用途和人工复核要求。",
    "底部状态：法规 7 部 / 827 条、数据资产项数；当前数据资产为 5 项（含模拟接入的公车表）。",
])
h2("4.2 工作台与主区结构")
bullets([
    "页面顶部：深蓝渐变标题条，包含栏目名、页面标题与一句话说明；右侧为装饰性圆弧，不影响阅读。",
    "工作台：顶部为工作区上下文条（工作区、数据模式、模型服务、数据资产、目录更新时间）；其下为 5 个 KPI、4 个快捷入口卡片、最近操作与系统状态面板。",
    "快捷入口：进入法规检索、语义问数、文书辅助、线索筛查；卡片和按钮均支持直接跳转。",
    "最近操作：读取 data/processed/activity_log.jsonl 中最近 6 条记录，显示时间、模块、动作、状态；仅作演示审计，真实环境需接入统一审计。",
    "系统状态：展示模型服务、DeepSeek API、数据资产数量、公车模拟表接入状态与版本；可一眼看到当前运行态。",
    "内容卡片：白底、浅蓝边框、顶部蓝色强调线；普通说明文字为深蓝灰色，对比度满足正常阅读。",
    "状态胶囊：语义层 QueryPlan、结构化模型 + 程序校验等使用浅蓝/绿色胶囊；风险等级使用浅红/浅琥珀；离线/回退使用灰色。",
    "主要操作按钮：深蓝底白字（主题主按钮）；次要按钮为白底蓝字；下载按钮为白底蓝字。",
    "颜色与主题：本版强制浅色主题（.streamlit/config.toml，base=light），背景 #F3F7FC、主文字 #102A43、主色 #005BAC，避免原先深色环境影响导致文字不清。",
])
add_image("01_工作台.png", "图 4-1　工作台：上下文条、5 个 KPI、4 个快捷入口、最近操作与系统状态（本机 2026-12-21 截图）")
h2("4.3 推荐演示顺序")
steps([
    "工作台：说明当前工作区、数据范围、模型服务与最近操作。",
    "P1：先建立“可引用、可核对”的信任。",
    "P2：展示从 QueryPlan 到程序编译 SQL 的可控问数；再展示明细回退。",
    "P3：展示事实/引用绑定与失败回退；下载 Word。",
    "P4：展示规则命中、证据明细和自检，说明异常不等于违纪。",
    "数据资产：查看数据目录，并演示新表接入模拟与验收查询。",
    "模型与接口 / 使用指南 / 系统说明：讲内网部署、操作边界和评测结果。",
])

# ---------------------------------------------------------------------------
# 5. P1
# ---------------------------------------------------------------------------
h1("5 P1 法规检索")
h2("5.1 功能说明")
para("P1 把 7 部公开法规切分为 827 条逐条索引，使用 BM25 检索相关条文，再由模型基于给定片段回答。回答中的 [1] 等编号对应下方“检索原文”列表；模型不允许引用列表外的条款。若未检索到相关条文，会明确说明，而不是编造条款。")
h2("5.2 操作步骤")
steps([
    "点击左侧“法规检索”。",
    "在“示例问题（点击填入）”中点击一个问题，或在“检索问题”中直接输入；可修改文本。",
    "如只查某一部法规，在“限定法规（可选）”中选择；默认“全部法规”。",
    "点击“检索并回答”。",
    "阅读“回答”区：顶部会显示“模型生成 · 本地 Ollama / DeepSeek API”或“离线检索结果”；依据中带有 [编号]。",
    "展开下方“检索原文”，逐条核对 [1] [2] … 对应条文；每条的来源 URL 在图注中。",
])
add_image("02_法规检索.png", "图 5-1　P1 检索“党员违纪的处分种类有哪些？”：回答显示《纪律处分条例》第八条，附原文检索")
h2("5.3 结果解读")
bullets([
    "“回答”是模型根据片段生成的辅助解读；“检索原文”才是需要核对的依据。",
    "如果回答中的编号与原文对不上，或出现“引用编号对应下方检索原文，请以原文为准”的提示，应逐条核对；系统只检查编号是否越界，不判断法条是否被正确适用。",
    "若使用离线模式，回答区直接列出信息检索结果与条文摘要，不调用模型。",
    "P1 只检索本地快照；法规正式版本请以官方最新文本为准。",
])
h2("5.4 示例问题")
add_table(
    ["示例问题", "预期检索方向"],
    [
        ["党员违纪的处分种类有哪些？", "《纪律处分条例》第八条：警告、严重警告、撤销党内职务、留党察看、开除党籍。"],
        ["监督执纪工作规则对问题线索处置方式是怎么规定的？", "《监督执纪工作规则》第二十一条：谈话函询、初步核实、暂存待查、予以了结。"],
        ["监察机关在调查中可以采取哪些措施？", "《监察法》/《监察法实施条例》相关调查措施条文。"],
        ["公职人员收受可能影响公正行使公权力的礼品礼金，会有什么后果？", "《政务处分法》相关条款。"],
    ],
    widths=[6.3, 9.9],
    font_size=9,
)
h2("5.5 使用限制")
bullets([
    "回答不替代人工审核、定性量纪或官方法律意见；涉及具体案件时须核对事实、证据和最新条款。",
    "检索采用 BM25，不是向量语义检索；同义表述可能影响召回，复杂问题可拆小、换关键词。",
    "法规网页为公开转载页快照，正式使用前应核对官方版本。",
])

# ---------------------------------------------------------------------------
# 6. P2
# ---------------------------------------------------------------------------
h1("6 P2 语义问数")
h2("6.1 功能与流水线")
para("P2 默认不让模型直接写 SQL，而是先输出受约束的 QueryPlan JSON，再由程序编译 DuckDB SQL。基本流程如下：")
code_block([
    "中文问题 → 3B 模型输出 QueryPlan JSON",
    "        → metrics / dimensions / filters / sort / limit 校验",
    "        → 程序编译 SQL → 只读 DuckDB 执行",
    "        → 展示 QueryPlan、SQL、表格/图表、来源；失败回退示例库",
])
para("注意：数据已经预先保存在 DuckDB 中；模型只负责理解问题、输出查询计划，不负责生成数据，也不直接连接数据库。详细数据流见 6.9。")
h2("6.2 查询方式")
add_table(
    ["查询方式", "行为", "什么时候用"],
    [
        ["自动（语义层优先，失败回退）", "3B 下默认：先语义层；失败则匹配已校验示例；仍失败再尝试自由 SQL。", "日常演示、聚合问数。"],
        ["语义层 QueryPlan", "只走语义层；失败直接提示，不回退。", "专门验证语义层能力或排查问题。"],
        ["校验示例库", "只用固定示例 SQL；不在示例中的问题提示未收录。", "现场要稳、不依赖模型时。"],
        ["自由 SQL（实验）", "让模型直接生成 SQL，经 AST 校验后执行；失败回退示例库。", "长尾问题研究；不作为默认主路径。"],
    ],
    widths=[4.5, 8.0, 3.7],
    font_size=8.8,
)
para("0.5B 模型下，界面默认选择“校验示例库”；3B/DeepSeek 下默认“自动（语义层优先）”。明细/记录类问题（如“哪些人”“列出”“记录”“账号”等）会自动绕开语义层，使用已校验示例库。")
h2("6.3 操作步骤（聚合问数示例）")
steps([
    "点击左侧“语义问数”。",
    "“查询方式”保持“自动（语义层优先，失败回退）”。",
    "在“问题（可修改或自拟）”中输入：各村领取补贴的人数；或从“示例问题”选择后点击“填入示例”。",
    "点击“生成 SQL 并查询”。",
    "查看“查询结果”：顶部有“语义层 QueryPlan”胶囊；展开 QueryPlan 查看模型选择的 metrics/dimensions/filters；下方显示程序编译的 SQL、表格与蓝色柱状图；可下载 CSV。",
])
add_image("03_语义问数_QueryPlan.png", "图 6-1　P2 语义层：QueryPlan 由模型生成，SQL 由程序编译")
add_image("03b_语义问数_SQL结果.png", "图 6-2　P2 结果：SQL、来源说明、各村领取人数表与柱状图")
h2("6.4 QueryPlan 字段")
add_table(
    ["字段", "含义"],
    [
        ["domain", "benefit（合成补贴数据）、procurement（公开采购数据）；模拟接入公车表后还有 vehicle（公务用车）。"],
        ["metrics", "一个或多个指标 ID，如 benefit_total_amount、payment_count、person_count、deceased_person_count 等。"],
        ["dimensions", "分组维度，如 village、project、month、province、phase、industry、it_type。"],
        ["filters", "等值筛选，如 project=农村低保金、month=2026-03、province=北京。"],
        ["sort", "仅排名/前 N 题使用；field 必须是已选指标或维度，direction 为 asc/desc。"],
        ["limit", "前 N 条记录数（1–200）；只有问题明确要求前 N/最高 N 时才应设置。"],
    ],
    widths=[3.2, 12.8],
    font_size=8.8,
)
h2("6.5 语义层可用指标与筛选（当前版本）")
add_table(
    ["domain", "指标（metrics）", "维度（dimensions）", "筛选（filters）"],
    [
        ["benefit", "benefit_total_amount、payment_count、person_count、deceased_payment_count、deceased_amount、deceased_person_count、avg_amount", "village、project、month", "village、project、month"],
        ["procurement", "project_count、budget_total_wan、avg_budget_wan、min_budget_wan、max_budget_wan", "province、phase、industry、it_type、month", "province、phase、industry、it_type、month"],
        ["vehicle（模拟接入后）", "trip_count、mileage_total_km、avg_mileage_km、weekend_trip_count", "vehicle_id、purpose、month", "vehicle_id、purpose、month"],
    ],
    widths=[2.0, 7.2, 4.0, 3.2],
    font_size=8.2,
)
para("语义层只支持聚合/分组问数；明细、记录、名单、账号等查询请使用示例库或自由 SQL（实验）。明细分组的“哪些人”“同一银行账号…”“重复领取记录”等已经在示例库中人工校验。")
h2("6.6 结果与来源")
bullets([
    "公开采购数据来源提示会写明“公开政府采购数据（ccgp_data.json）”；合成补贴数据会提示“合成补贴数据（虚构人员与账号）”；模拟接入的公车表会提示“合成公务用车使用记录（模拟接入，180 条）”。",
    "公开采购数据只覆盖文宣/文旅行业信息化采购（369 条），且预算/中标字段覆盖有限；不要把它理解为全部政府采购。",
    "所有结果都需核对口径；结果表可以下载 CSV（UTF-8 BOM，便于 Excel 打开）。",
    "SQL 使用只读 DuckDB 连接，AST 校验 + 禁止写操作/外部文件函数，最多返回 200 行。",
])
h2("6.7 40 题评测结果（内部自建）")
add_table(
    ["模型", "原始 QueryPlan 全等", "规范化后", "备注"],
    [
        ["qwen2.5-coder:3b", "37/40 = 92.5%", "40/40", "原始即通过 ≥80% 门槛；3 个原始失败为 2 个冗余维度 + 1 个擅自 limit"],
        ["qwen2.5:0.5b", "低于门槛且不稳定", "—", "不作为 P2 主模型，仅保留作降级/对照"],
    ],
    widths=[3.5, 4.0, 2.6, 6.0],
    font_size=8.8,
)
callout(
    "如何理解“规范化后 40/40”",
    "程序在编译前会移除“已被 filters 等值固定的冗余维度”以及“问题没有要求前 N 时模型擅自加的 limit”。\n"
    "这只修复结构性冗余/误加限制，不会把语义错误变成正确；原始 37/40 仍应作为对模型能力的更严格记录。\n"
    "40 题是项目内部自建演示评测，不是独立基准，也不代表真实业务泛化能力。",
)
para("接入 vehicle 扩展后，基础 40 题评测仍为原始 37/40、规范化 40/40。扩展领域只在问题包含“车辆 / 公车 / 用车 / 里程 / 车牌 / 驾驶员”等提示时启用专用示例，避免对基础问题造成干扰；这不是通用领域路由的最终方案，生产环境应按受控路由和独立评测处理。")
h2("6.8 明细类问题回退示例")
steps([
    "在 P2 输入：哪些人去世后仍在领取补贴。",
    "系统识别为明细/记录类问题，自动使用已校验示例 SQL。",
    "结果显示 16 条、涉及 8 人、金额合计 5,756 元；顶部提示“该问题属于明细/记录类查询，使用已校验示例 SQL（语义层只支持聚合问数）”。",
    "若问题既不在示例库、又属于明细类，界面会建议改用自由 SQL（实验）或换一个聚合问法。",
])
h2("6.9 数据流：模型会不会实时生成数据？")
para("不会。智能问数的数据来自本地 DuckDB 的既有表和视图，不是模型实时“生成”的。默认路径和实验路径如下：")
add_table(
    ["环节", "发生了什么", "模型能看到什么", "数据从哪里来"],
    [
        ["数据准备", "脚本解析公开法规/采购并生成合成数据，写入 DuckDB 表；CSV 新表经质检、落库、目录登记后进入本地库。", "不参与数据生成。", "data/raw → data/processed → DuckDB；可追溯到来源与脚本。"],
        ["默认语义层", "模型输出 QueryPlan JSON；程序校验指标/维度/筛选，编译 SQL，在只读 DuckDB 连接中执行。", "问题 + 语义层指标/维度/筛选定义 + 少量示例；不接收整表数据。", "执行结果来自 DuckDB 中的既有行；结果不回传模型。"],
        ["校验示例库", "匹配问题后直接执行人工校验的示例 SQL。", "不调用模型（或仅用于路由）。", "DuckDB 既有数据。"],
        ["自由 SQL（实验）", "模型生成单条 SELECT；程序做 AST/只读校验后执行；失败回退示例。", "表结构/口径说明，不接收整表数据。", "DuckDB 既有数据；仍需人工核对。"],
    ],
    widths=[2.4, 5.4, 4.2, 4.4],
    font_size=8.5,
)
para("因此，问题的答案不是模型“编”出来的数字，而是查询本地库表得到的结果；模型的职责是理解意图和生成受约束的查询计划/SQL。新库表接入后，需完成数据落地、目录登记与语义映射（见第 9 章），模型才能看到该领域的指标定义。")
add_image("03c_语义问数_公车新表.png", "图 6-3　新表接入后，P2 通过 vehicle 语义扩展查询“各车辆的行驶里程合计”；SQL 与结果均来自 DuckDB 的 vehicle_usage")
h2("6.10 语义问数规则：法规内容类问题怎么问")
para("P2 默认不是“把整个 DuckDB schema 实时交给模型自由写 SQL”，而是“显式语义层 + 程序编译 SQL + 受控示例 + 自由 SQL 实验”的组合。这样做的原因是可控、可评测、可追溯，且模型不直接接触整表数据。")
add_table(
    ["问题类型", "默认走法", "当前例子", "边界 / 说明"],
    [
        ["聚合/分组", "3B 输出 QueryPlan；程序校验并编译 SQL；只读 DuckDB 执行", "各村领取补贴的人数；各车辆的行驶里程合计", "只接受语义层已登记的 domain、指标、维度、筛选；当前领域为 benefit / procurement / vehicle（接入后）"],
        ["明细/记录/条文", "已校验示例库；命中后直接执行固定 SQL", "哪些人去世后仍在领取补贴；最近新增的法规条文", "语义层不做明细；示例库未收录时，自动模式会尝试自由 SQL（实验）"],
        ["法规内容变更", "受控示例：读取 regulation_content_updates 视图", "最近新增的法规条文；最近修改的法规条文（含“最近新增的法规有什么”等别称）", "仅统计“内容维护”中产生的法条级变更；初始化导入的 827 条不计入新增；无记录时返回 0 行并提示先到内容维护新增"],
        ["其他法规问题", "领域守卫：不进入语义层；引导到法规检索/内容维护；可切自由 SQL", "法规一共有多少部？", "避免把法规问题强行套成补贴/采购统计；自由 SQL 可看到 regulation_* 表和视图，仍只读、需人工核对"],
    ],
    widths=[2.4, 4.8, 4.2, 5.0],
    font_size=8.2,
)
bullets([
    "语义层是显式登记的，不是自动 schema 映射：新增表落库后，还要登记数据目录、指标口径、维度/筛选并通过评测，才会进入默认问数；自由 SQL（实验）是探索入口，不是默认主路径。",
    "“最近新增/修改的法条”不等于“数据刚被修改”：新增法规/法条、修改/停用/恢复/回滚都会写入 regulation_change_log；只有保存成功的变更才会出现在 regulation_content_updates。",
    "当前没有通过内容维护新增或修改的法条时，“最近新增的法规条文”返回 0 行是正确结果；请先到“内容维护”新增一条，再回到语义问数重试。",
    "领域守卫：含“法规/法条/条文/条例/法律”且不含补贴/采购/车辆等数据词的问题不进入语义层；如仍想做自由分析，请显式选择“自由 SQL（实验）”。",
])

# ---------------------------------------------------------------------------
# 7. P3
# ---------------------------------------------------------------------------
h1("7 P3 文书辅助")
h2("7.1 功能与输入")
para("P3 基于合成线索与检索到的法规条文，生成《初步核实情况报告》的演示草稿。3B 模型下默认使用结构化生成：模型只输出“核实过程与初步发现”“处理建议”两段 JSON，必须给出 fact_ids 和 cite_ids；报告其他部分由程序直接用线索字段组装。")
add_table(
    ["字段", "ID", "说明"],
    [
        ["报告标题", "F1", "报告标题；默认用线索标题，可编辑。"],
        ["反映对象", "F2", "被反映人；合成姓名。"],
        ["单位职务", "F3", "被反映人单位职务。"],
        ["线索来源", "F4", "群众实名举报、巡察移交等（合成）。"],
        ["收到日期", "F5", "线索收到日期。"],
        ["反映问题", "F6", "线索反映的主要问题。"],
        ["核实过程", "F7", "核查组采取的核实措施。"],
        ["初步核实发现", "F8", "初步比对/核查得到的事实。"],
        ["主要证据", "F9", "证据清单。"],
    ],
    widths=[3.2, 1.5, 11.3],
    font_size=8.8,
)
h2("7.2 操作步骤")
steps([
    "点击左侧“文书辅助”。",
    "打开“选择合成线索（可编辑下方事实）”，选择一条线索；下方“案件事实（合成）”会自动填好字段。",
    "展开“展开/编辑事实字段”，可按需修改；所有内容均为合成。",
    "默认勾选“使用大模型结构化起草（事实 id / 引用 id 绑定，失败自动回退模板）”；如只想用规则模板，可取消勾选。",
    "点击“生成报告草稿”。",
    "等待生成完成后，查看“报告草稿”及顶部状态胶囊；展开“事实 / 引用绑定（模型输出，已通过程序校验）”，可看到 model 输出的 fact_ids 与 cite_ids。",
    "查看“文书校核”，并下载 Markdown 或 Word（.docx）。",
])
add_image("04_文书辅助.png", "图 7-1　P3 输入界面：合成线索事实字段可编辑")
add_image("04b_文书辅助_报告.png", "图 7-2　P3 生成结果：结构化报告、事实/引用校验与校核")
h2("7.3 模型输出与程序校验")
para("模型输出 JSON 结构只有两个字段：verification_narrative（核实叙述）和 handling_suggestion（处理建议），每个字段包含 text、fact_ids、cite_ids。程序进行以下校验：")
bullets([
    "必须为合法 JSON，字段结构完整；",
    "fact_ids 只能来自 F1–F9，cite_ids 只能来自本轮检索到的 [1]–[k]；",
    "正文不得直接出现 [编号]；不得出现“构成违纪”“应当给予处分”“开除党籍”等定性量纪式表述；",
    "文本中的数字、日期（兼容 2026年4月8日 与 2026-04-08 格式）、金额、计数必须能回链到所声明的事实或引用条文；",
    "长度与重复率检查：核实叙述 40–500 字，处理建议 15–220 字；明显重复的片段会被拒绝；",
    "校验失败时把错误反馈给模型重试，最多 2 轮；仍失败则自动回退规则模板，并在页面显示原因。",
])
h2("7.4 模板回退与下载")
bullets([
    "离线模式、0.5B 模型、校核失败或未检索到法规片段时，页面使用规则模板草稿。",
    "规则模板会完整展示线索事实与法规检索结果，不含模型自由生成的文字，仍须人工核对。",
    "页面提供“下载 Markdown”和“下载 Word（.docx）”；Word 由 python-docx 生成，可用 Word/WPS 打开。",
    "结构化生成结果和绑定信息只保存在当前 Streamlit 会话；如关闭页面，需重新生成。",
])
h2("7.5 使用限制")
bullets([
    "P3 目前只有 2 条合成线索验证，尚未建立多案例盲评基准；不要用其证明真实文书质量。",
    "校核只保证“有据、格式与用语合规”，不判断条文适用是否贴切、事实是否真实。",
    "所有草稿必须由人核对原始证据、事实和条款后定稿；正式文书不得直接使用本演示产出。",
])

# ---------------------------------------------------------------------------
# 8. P4
# ---------------------------------------------------------------------------
h1("8 P4 线索筛查")
h2("8.1 数据与规则")
para("P4 使用合成数据：320 名虚构人员、664 笔补贴发放记录、5 个村、4 个补贴项目。运行前预先注入三类异常模式，并保留 1 个“疑似家庭成员共用账号”的正常情形作为弱信号对照。")
add_table(
    ["规则", "名称", "定义", "当前命中", "风险"],
    [
        ["R1", "死亡后继续领取", "人员死亡日期之后仍有补贴发放记录。", "16 条，8 人，金额 5,756 元", "高"],
        ["R2", "疑似重复发放", "同一人员、同一项目、同一日期、同一金额出现多笔记录。", "12 条，6 组，金额 2,340 元", "中"],
        ["R3", "多人共用银行账号", "同一银行账号被多个不同人员使用。", "29 条，13 人，5 个账号，金额 15,013 元", "中（弱信号）"],
    ],
    widths=[1.2, 3.0, 6.0, 4.8, 1.7],
    font_size=8.8,
)
h2("8.2 操作步骤")
steps([
    "点击左侧“线索筛查”；页面会自动运行三条规则（也可点击“重新运行规则筛查”）。",
    "查看顶部 KPI：规则命中记录总数（57）、有命中的规则（3/3）、合成自检（3/3 规则命中注入模式）。",
    "查看“命中分布”柱状图与三张规则卡片（命中数、人数/账号、金额、核查方向）。",
    "在“命中明细”标签页查看各规则表格；可逐页浏览、下载单规则 CSV 或全部命中记录 CSV。",
    "点击“生成 AI 核查提示”；等待生成完成后查看核查提示；如使用 3B，按钮为正常状态；0.5B 会标注“实验”。",
    "展开“合成数据自检（仅验证规则链路，不代表真实检出率）”查看召回与注入异常占比。",
])
add_image("05_线索筛查.png", "图 8-1　P4 总览：三条规则命中、KPI、分布图与规则卡片")
add_image("05b_线索筛查_核查提示.png", "图 8-2　P4 命中明细与 AI 核查提示（下方文本区域）")
h2("8.3 结果解读与自检")
bullets([
    "P4 的每个数字都来自 DuckDB 规则查询，每条命中保留 payment_id、person_id、姓名、村、项目、金额、日期等字段；可回溯到原始合成记录。",
    "R1/R2 是相对强信号；R3 是弱信号，家庭成员共用、代领、账户授权等都可能是正常情形，必须人工排除。",
    "自检结果：R1/R2 对注入模式的召回均为 100%；R3 命中 5 个账号，其中 4 个是注入异常、1 个是演示用正常共用账号，命中账号中注入异常占比 0.8。",
    "“合成自检”只验证规则定义与数据链路，不代表真实场景的召回/误报率。",
    "AI 核查提示只基于规则统计生成文字，不参与规则计算；必须逐条核对原始记录。",
])

# ---------------------------------------------------------------------------
# 9. 数据资产与新表接入
# ---------------------------------------------------------------------------
h1("9 数据资产、新表接入与内容维护")
para("数据资产页把“数据在哪里、字段是什么、质量如何、如何接入”集中到一个管理工作区。本页还提供一个可重复的模拟接入流程：把一份新的合成《公务用车使用记录》CSV，走完质检、落库、目录登记、语义扩展与验收查询。")
add_image("06_数据资产.png", "图 9-1　数据资产页：数据目录、字段与质量信息；当前目录共 5 项，含模拟接入的公车表")
h2("9.1 数据目录与字段")
bullets([
    "数据目录来自 data/catalog/datasets.json，记录名称、类型、记录数、敏感等级、状态与主要用途；当前基础资产 4 项（法规、采购、人员、补贴），模拟接入后增加 vehicle_usage 共 5 项。",
    "选择一项资产可查看来源、用途、质量口径、字段清单与数据血缘；正式接入时还应补充责任人、审批人、保留期限和访问范围。",
    "目录中的“来源”与“敏感等级”是产品化的关键信息：公开数据可追溯来源，合成/演示数据必须明确标注，不能与真实业务数据混用。",
])
h2("9.2 新表接入模拟：公务用车使用记录")
steps([
    "在“数据资产”页查看“新表接入模拟：公务用车使用记录（合成）”，默认示例文件为 data/raw/synthetic/vehicle_usage.csv。",
    "查看数据预览（前 5 行）与质检结果：字段完整性、关键字段非空、主键唯一、日期可解析、里程数值等。",
    "点击“执行模拟接入”（已接入后按钮变为“重新执行模拟接入”）；系统会真实写入 DuckDB 的 vehicle_usage 表、更新数据目录，并生成 data/semantic/extensions/vehicle_usage.yaml 语义扩展。",
    "查看接入后的验收查询（按用途统计用车次数与里程）与“去语义问数验证公车问题”入口。",
    "如重复执行，会覆盖模拟表与语义扩展，不影响基础数据；适合演练和答辩时重复演示。",
])
add_image("06b_新表接入模拟.png", "图 9-2　新表接入模拟：预览、质检、写入 DuckDB、目录登记、语义扩展与验收查询")
h2("9.3 本次模拟的实际结果")
add_table(
    ["验收项", "结果"],
    [
        ["源文件", "data/raw/synthetic/vehicle_usage.csv；程序生成的合成数据，180 条、12 个字段"],
        ["质量检查", "字段完整；关键字段缺失 0；record_id 重复 0；日期全部可解析；异常里程 0"],
        ["数据范围", "2026-09-01 至 2026-11-30；8 辆车；周末记录 45 条；空单元格 0"],
        ["落库结果", "DuckDB 新增 vehicle_usage 表；数据目录新增“公务用车使用记录（合成）”，共 5 项资产"],
        ["语义扩展", "新增 vehicle 领域：trip_count、mileage_total_km、avg_mileage_km、weekend_trip_count；维度 vehicle_id、purpose、month"],
        ["验收查询", "调研用车 57 次 / 4105.8 公里；公务出行 32 次 / 2290.4 公里；会议保障 31 次 / 1992.4 公里；应急用车 30 次 / 2222.5 公里；其他 30 次 / 2183.5 公里"],
        ["P2 验收", "“各车辆的行驶里程合计” → 8 行；“周末用车次数最多的 3 辆车” → 3 行；“各用途的用车次数” → 5 行（本地 3B 语义层验证）"],
    ],
    widths=[3.2, 13.2],
    font_size=8.8,
)
para("接入完成后，P2 语义问数可以看到 vehicle 语义领域。基础 40 题评测在加入扩展后仍为原始 37/40、规范化 40/40；扩展示例只在问题带有车辆/公车/用车/里程等提示时启用，以避免干扰基础评测。")
h2("9.4 生产环境正式接入要走什么流程？")
add_table(
    ["阶段", "关键动作", "产出 / 验收"],
    [
        ["1 需求与确权", "业务提出监督场景；数据所有者确认指标口径、使用范围、保留期、责任人。", "需求单、指标口径、责任人。"],
        ["2 分类分级与审批", "区分公开/内部/敏感/涉密；个人信息最小化、脱敏；完成授权、保密和安全评估。", "审批记录、分类分级结论。"],
        ["3 接入与落地", "只读抽取或接收批准的文件/接口；记录来源系统、批次、时间、血缘；先落原始层。", "原始层快照、血缘与批次记录。"],
        ["4 质量与字典", "行数、主键唯一、空值、日期/金额范围、跨表一致性；登记字段含义、类型、口径、示例。", "质检报告、数据字典。"],
        ["5 建库与权限", "建只读表/视图；按角色控制行列权限；访问审计；禁止模型直连生产源库。", "只读副本、权限策略、审计日志。"],
        ["6 语义映射与评测", "登记指标/维度/筛选；补样例与验证题；检查 3B/API 与离线回退；默认只开放聚合问数。", "语义扩展 YAML、评测集与通过记录。"],
        ["7 发布与运维", "目录上架、上线审批；设置刷新、监控告警、版本登记、回滚与定期复核。", "上线单、监控与回滚预案。"],
    ],
    widths=[2.8, 9.0, 4.6],
    font_size=8.6,
)
callout(
    "接入原则",
    "模型只读经过批准的数据副本；原始数据、敏感字段与权限控制不进入模型上下文。\n"
    "“能导入 DuckDB”不等于“可以开放给智能问数”：数据目录、语义映射、权限审计和评测通过后才算完成。",
)

h2("9.5 法规内容维护：在线新增、修改、停用与回滚")
para("V1.4 把法规维护从“改 JSONL 文件”升级为产品化闭环：DuckDB 保存法规文档、法条和变更记录；管理台是唯一写入入口；保存后自动重建 JSONL 与 BM25 索引，P1/P3 下一次检索立即使用新内容；旧值、原因、操作人与时间均保留，可查看并回滚。")
add_table(
    ["DuckDB 表", "保存什么", "关键字段"],
    [
        ["regulation_documents", "法规元数据（全称、简称、来源、状态、版本、顺序）", "doc_id、title、short_title、source_url、status、version、sort_order、updated_at、updated_by"],
        ["regulation_articles", "法条主记录（条号、正文、顺序、状态、版本）", "article_id、doc_id、article_no、article_index、text、status、version、updated_at、updated_by；UNIQUE(doc_id, article_no)"],
        ["regulation_change_log", "每次新增 / 修改 / 停用 / 恢复 / 回滚的版本审计", "change_id、action、before_json、after_json、reason、operator、created_at"],
    ],
    widths=[3.3, 5.4, 7.8],
    font_size=8.3,
)
steps([
    "进入“内容维护”，选择“修改法条 / 新增法条 / 新增法规”。",
    "修改法条：选择法规与目标条款，填写新条号 / 正文、变更说明、操作人，并勾选“我确认保存并立即生效”。",
    "点击“保存并发布修改”；系统在事务中写入 DuckDB、追加变更记录，随后重建 JSONL/meta/全文和 BM25 索引并清理页面缓存。",
    "回到“法规检索”验证：新内容立即可检索，旧内容不再返回；停用法条会从检索中移除；P3 的法规引用同步使用新索引。",
    "在“变更记录”可查看旧值/新值、原因、操作人和时间；对已有旧版本的修改可勾选确认后“回滚此变更”。",
    "新增法规需填写法规编码（小写英文/数字/下划线，唯一）、全称、简称、来源链接与首条法条；其余条款之后在“新增法条”中补充。",
])
add_image("10_内容维护_修改法条.png", "图 9-3　内容维护：修改法条表单；保存后自动重建检索索引，P1/P3 立即生效（本机截图）")
add_image("10b_内容维护_维护矩阵.png", "图 9-4　其他数据资产的维护方式矩阵：法规在线维护；采购/合成/新表/语义层/评测集按各自模式维护")
add_image("10c_内容维护_变更记录.png", "图 9-5　变更记录与回滚：保留变更前/后文本、原因、操作人和时间")
para("其他数据资产不强行共用同一种编辑方式：采购公开数据适合批次刷新与快照；合成人员/补贴建议按种子重新生成或整批导入；公车表走新表接入模拟；语义层与评测集必须版本化并重跑评测；数据目录随接入/内容变更同步。完整矩阵见图 9-4 与 docs/content-maintenance.md。")
bullets([
    "当前为单管理员演示：有变更记录与回滚，但没有 SSO/RBAC、双人复核、发布审批单和生效日期调度。",
    "停用为软状态：法条保留在内容库与版本记录中，不进入 P1/P3 检索；新增记录没有旧版本，因此不支持回滚，只能停用或继续修改。",
    "DuckDB 是单写者嵌入式数据库，适合本机低并发演示；正式多用户内容运营建议将写入与审批放到 PostgreSQL/SQLite 等事务库，DuckDB 作为只读分析/索引副本。",
    "法规正式修订仍应以官方发布文本为准；系统提供操作与留痕工具，不替代正式发布程序。",
])
callout(
    "DuckDB 能做与不能做",
    "能做：事务写入、主键/唯一约束、版本记录、视图、只读分析、按需重建物化索引；本次还加上管理台表单、确认、回滚与缓存刷新。\n"
    "不能直接替代：多用户并发编辑、RBAC、审批流、定时生效、正式审计与高可用。生产化应把“写侧与流程”独立，DuckDB 留在读侧。\n"
    "不要让模型直接写库，也不要求业务人员打开数据库客户端；所有变更从产品入口进入。",
)

# ---------------------------------------------------------------------------
# 10. 模型、接口与内网部署
# ---------------------------------------------------------------------------
h1("10 模型、接口与内网部署")
para("当前“本地 Ollama”模式是在演示本机上运行的模型服务，不是云端服务：Ollama 进程监听本机 127.0.0.1:11434，加载 qwen2.5-coder:3b。部署到内网时，Ollama 只是模型运行时，不能单独构成完整交付。")
add_image("07_模型与接口.png", "图 10-1　模型与接口页：当前模型、本地 Ollama、DeepSeek API 与离线兜底状态，以及语义问数数据流")
h2("10.1 当前模型与接口")
add_table(
    ["模型 / 接口", "位置 / 来源", "用途", "状态"],
    [
        ["Qwen2.5-Coder-3B-Instruct Q4_K_M", ".models/ 中的 GGUF（Ollama 名 qwen2.5-coder:3b）", "默认生成模型：P1、P2 语义层、P3 结构化、P4 摘要", "已导入"],
        ["Qwen2.5-0.5B-Instruct Q4_K_M", ".models/ 中的 GGUF（Ollama 名 qwen2.5:0.5b）", "降级、极速对照；不推荐 P2 主模型", "已导入"],
        ["DeepSeek API", "本机 .env DEEPSEEK_API_KEY（不外显）", "公开/合成数据演示的可选云端模型", "已配置并连通"],
        ["离线规则", "代码内置规则与模板", "不调用模型时的检索原文 / 示例 SQL / 模板 / 规则", "始终可用"],
    ],
    widths=[4.0, 6.8, 4.0, 1.8],
    font_size=8.5,
)
h2("10.2 配置文件 .env")
para("项目根目录的 .env 用于保存模型地址与可选的 API 密钥；.env 已在 .gitignore 中排除，文件权限建议保持 600。不要把密钥写进代码、文档、截图或聊天记录。")
code_block([
    "# 模型与 API 配置（示例占位，不要提交真实密钥）",
    "OLLAMA_BASE_URL=http://127.0.0.1:11434",
    "OLLAMA_MODEL=qwen2.5-coder:3b",
    "DEEPSEEK_API_KEY=<已在本机配置，不在界面/文档显示>",
    "DEEPSEEK_BASE_URL=https://api.deepseek.com",
    "DEEPSEEK_MODEL=deepseek-chat",
])
h2("10.3 本地模型导入与运行")
para("run_demo.sh 会自动检查 Ollama 与模型：如已有 .models/ 中的 GGUF，则通过 Ollama 创建模型；否则尝试从模型仓库拉取。macOS 演示可用项目内置的 Ollama 二进制；Linux 内网应安装 Linux 版 Ollama，并使用系统路径。")
code_block([
    "export OLLAMA_MODELS=\"$PWD/.ollama/models\"",
    "printf 'FROM %s\\nPARAMETER num_ctx 4096\\n' \\",
    "  \"$PWD/.models/qwen2.5-coder-3b-instruct-q4_k_m.gguf\" > .run/Modelfile",
    ".ollama/0.40.23/libexec/ollama create qwen2.5-coder:3b -f .run/Modelfile",
    ".ollama/0.40.23/libexec/ollama list",
])
para("Linux 上可执行近似命令：ollama create qwen2.5-coder:3b -f .run/Modelfile && ollama serve；并用 OLLAMA_MODELS 指向内网模型目录。")
h2("10.4 DeepSeek API 使用")
steps([
    "确认 .env 中存在 DEEPSEEK_API_KEY；该文件已加入 .gitignore，权限 600。",
    "重启应用（修改 .env 后 Streamlit 进程需要重新加载环境变量）。",
    "在左侧“模型服务”选择“DeepSeek API”；侧边栏会显示当前服务与模型。",
    "仅使用公开法规、公开采购和合成数据；不得把真实案件、举报或个人信息发送到 API。",
])
callout(
    "密钥安全提示",
    "密钥属于敏感凭据。若曾在聊天、工单或共享文档中明文发送过，建议尽快在 DeepSeek 控制台轮换新密钥并更新本地 .env。\n"
    "不要截图显示 .env 内容，也不要把 .env 提交到版本库。",
)
h2("10.5 内网部署还需要做什么？")
add_image("07b_内网部署步骤.png", "图 10-2　模型与接口页中的内网部署清单：Ollama 之外还要补齐运行环境、数据、应用、权限审计、评测与运维")
add_table(
    ["阶段", "需要完成的内容"],
    [
        ["运行环境", "内网 Linux 服务器/虚拟机；Python 3.11；离线依赖包或内部镜像；CPU/GPU 与内存评估；run_demo.sh 自动寻找 python3.11/python3，也可用 PYTHON_BIN 指定；macOS 内置 Ollama 二进制需替换为 Linux 版本。"],
        ["模型运行时", "安装内网 Ollama（或 vLLM）；拷贝/内网拉取 GGUF 模型到 OLLAMA_MODELS；注册 systemd 服务；限制监听地址与端口；保留模型版本与回滚；按并发做容量规划。"],
        ["数据接入", "经审批的内部数据通过只读抽取/文件/接口进入；分类分级、脱敏、最小化；构建 DuckDB/视图；登记数据目录、血缘、质量与权限；按第 9 章的 7 步流程执行。"],
        ["应用部署", "复制代码与数据产物；Nginx 反向代理、HTTPS、企业 SSO；绑定内网地址；健康检查、进程守护、日志、备份与升级；默认 HOST=127.0.0.1，不建议直接裸露端口。"],
        ["权限与审计", "角色/最小权限；只读账号；请求、查询、导出和模型调用日志；导出审批；对敏感数据设置行/列权限；演示级 activity_log 需替换为正式审计。"],
        ["模型与数据边界", "严禁内网敏感数据调用公网 API；如必须用 DeepSeek 等 API，仅限经批准的公开/脱敏场景；离线兜底必须可用；网络出口受控并审计。"],
        ["评测与合规", "建内部评测集与红队用例（越权、提示注入、幻觉、拒答）；模型/提示词版本管理；人工复核与责任留痕；完成保密、网信和业务部门审批。"],
        ["运维", "定时刷新、质量监控、容量与延迟监控、模型/规则变更回归、备份恢复和应急回滚；先影子模式，再逐步开放。"],
    ],
    widths=[2.8, 13.6],
    font_size=8.5,
)
callout(
    "结论",
    "Ollama 解决的是“模型在哪里跑”；内网交付还要解决模型版本、离线依赖、数据接入与脱敏、应用部署、权限审计、评测合规和运维。\n"
    "建议先在内网以影子模式只提供检索/模板/规则能力，再逐步开放语义问数和文书辅助，并保留离线回退。",
)
h2("10.6 模型选择建议")
bullets([
    "本机演示、断网或强调数据不出本机：使用自动（本地优先）或本地 Ollama，3B 质量与时延平衡最好。",
    "需要更高质量的自然语言生成且数据仅为公开/合成：可切换 DeepSeek API；每次调用会产生 API 费用；内网敏感场景禁用外网 API。",
    "极低资源或快速对照：可切 0.5B，但 P2 语义层效果明显下降，界面默认改用示例库。",
    "如果模型不可用：切离线规则，P1 仍能检索原文，P2/P3/P4 仍有示例/模板/规则。",
])

# ---------------------------------------------------------------------------
# 11. 使用指南与系统说明
# ---------------------------------------------------------------------------
h1("11 使用指南与系统说明")
h2("11.1 使用指南页")
para("“使用指南”页把快速开始、说明书 Word/PDF 下载和常见问题放在一起，适合首次使用者或演示前准备。页面可直接下载本手册的 Word 与 PDF 文件。")
add_image("08_使用指南.png", "图 11-1　使用指南页：三步开始、使用说明书下载与常见问题")
h2("11.2 系统说明页")
para("“系统说明”页给出架构与数据流、技术选型、P2 语义层 40 题评测、运行方式、数据与合规边界、当前状态等信息，适合向评审人员说明系统边界与验证结果。")
add_image("09_系统说明.png", "图 11-2　系统说明页：架构、技术选型与 P2 语义层验证")
para("当前状态：默认本地 Ollama / qwen2.5-coder:3b；DeepSeek API 已配置；法规索引与 DuckDB 已构建；40 题内部评测原始 37/40（92.5%）、规范化后 40/40；数据资产 5 项；公车模拟表已接入；P3 已接入事实/引用绑定。")

# ---------------------------------------------------------------------------
# 12. Data / maintenance
# ---------------------------------------------------------------------------
h1("12 数据与维护")
h2("12.1 目录结构")
add_table(
    ["路径", "内容"],
    [
        ["data/raw/regulations/", "7 部法规的公开网页快照。"],
        ["data/raw/procurement/", "ccgp_data.json（369 条公开采购）与上游 LICENSE。"],
        ["data/raw/synthetic/", "persons.csv、benefit_payments.csv、injected_patterns.json、sample_clues.json、vehicle_usage.csv（新表接入模拟）。"],
        ["data/catalog/datasets.json", "数据资产目录：来源、记录数、敏感等级、状态、质量、字段与用途。"],
        ["data/processed/", "regulations.jsonl（827 条，物化索引）、regulations_meta.json、jiwei_demo.duckdb（含法规内容三表）、data_dictionary.md、activity_log.jsonl（演示操作记录）。"],
        ["data/semantic/p2_semantic.yaml", "P2 基础语义层定义（benefit、procurement）。"],
        ["data/semantic/extensions/vehicle_usage.yaml", "模拟接入后生成的 vehicle 语义扩展。"],
        ["data/eval/", "40 题评测集、3B/0.5B 原始与规范化结果、汇总 JSON。"],
        ["data/raw 与 data/processed 各 README", "来源、许可、口径与使用边界。"],
    ],
    widths=[5.2, 11.0],
    font_size=8.8,
)
h2("12.2 数据重建命令")
code_block([
    "cd jiwei-demo",
    ".venv/bin/python scripts/generate_synthetic.py",
    ".venv/bin/python scripts/parse_regulations.py",
    ".venv/bin/python scripts/build_db.py",
    ".venv/bin/python scripts/generate_vehicle_usage.py   # 可选：重生成模拟接入 CSV",
    ".venv/bin/python scripts/init_regulation_db.py       # 初始化/同步法规内容主库与检索索引",
])
bullets([
    "重新生成合成数据后，P4 的注入模式会随随机种子重新生成；如需重跑 P2 评测，先执行 build_p2_eval.py 重建标准结果，再执行 eval_p2_semantic.py。",
    "修改语义层 YAML 后，务必重跑 P2 评测并更新相关文档；vehicle 扩展只在模拟接入后存在。",
    "法规标题、来源 URL 若更新，需要重新抓取并检查解答质量；日常新增/修订请在“内容维护”中操作，不要直接改 regulations.jsonl（它是会从 DuckDB 重建的物化索引）。",
    "若按原始 HTML 重置法规内容，请先备份/清理 regulation_* 三表后再运行 parse_regulations.py 与 init_regulation_db.py；否则 init 会以现有 DuckDB 内容为准重建索引。",
    "新表接入请通过“数据资产 → 新表接入模拟”执行；正式数据的接入流程见第 9 章的 7 步清单。",
])
h2("12.3 P2 评测命令")
code_block([
    ".venv/bin/python scripts/build_p2_eval.py",
    "OLLAMA_MODEL=qwen2.5-coder:3b .venv/bin/python scripts/eval_p2_semantic.py",
    "OLLAMA_MODEL=qwen2.5:0.5b .venv/bin/python scripts/eval_p2_semantic.py",
])
h2("12.4 日志与备份")
bullets([
    "Ollama 日志：.run/ollama.log；Streamlit 日志：终端输出；模型/数据产物在 .models、.ollama、data/processed。",
    "演示操作记录：data/processed/activity_log.jsonl（只保存时间、模块、动作、状态、摘要；不保存真实敏感内容）。",
    "备份 data/raw、data/semantic、data/eval、data/catalog 以及 .env（仅本地、妥善保管）；大模型文件可按需重新下载。",
    "演示级 activity_log 不等同于正式审计；法规维护另有 regulation_change_log（旧值/新值/原因/操作人/时间），正式环境仍需接入统一审计、审批与留存策略。",
    "备份时把 DuckDB（含 regulation_* 三表）与 regulations.jsonl / meta / 全文件一起备份，避免内容主库与索引不同步。",
    "不要在备份或共享目录中明文扩散密钥。",
])

# ---------------------------------------------------------------------------
# 13. Troubleshooting
# ---------------------------------------------------------------------------
h1("13 常见问题排查")
add_table(
    ["现象", "可能原因", "处理方式"],
    [
        ["浏览器打不开 127.0.0.1:8501", "服务未启动、端口被占用", "查看终端日志；执行 curl http://127.0.0.1:8501/_stcore/health；必要时 PORT=8502 ./run_demo.sh。"],
        ["页面长时间只显示 Loading", "Streamlit 会话尚未完成、模型首次加载较慢", "等待 10–30 秒；刷新页面；查看终端是否有错误。"],
        ["文字看不清/颜色异常", "旧版 CSS 或深色环境覆盖文字颜色", "本版已强制浅色主题并改用蓝白高对比配色；重启应用并强制刷新浏览器（Cmd+Shift+R）。"],
        ["左侧导航没有数据资产/模型与接口/使用指南", "旧 Streamlit 进程、浏览器缓存或页面未刷新", "重启 ./run_demo.sh；刷新浏览器；确认从工作台能看到 9 个功能导航项。"],
        ["P1 没有回答、只有检索结果", "模型不可用或选择离线；模型无依据时拒答", "检查侧边栏模型服务状态；切自动或 DeepSeek；核对检索是否命中。"],
        ["P2 报“只能聚合/分组”", "问题属于明细/记录类（如哪些人、记录、账号）", "使用示例问题，或切“校验示例库/自由 SQL（实验）”；可改为聚合问法。"],
        ["P2 结果为空", "筛选值不存在/月份写错/模型语义偏差", "展开 QueryPlan 看筛选条件；修改问题；换示例或自由 SQL；检查数据口径。"],
        ["新表接入后 P2 查不到公车", "未执行接入、问题未带车辆提示词、语义扩展缺失", "确认数据资产页显示“已接入”；重跑模拟接入；试问“各车辆的行驶里程合计”；检查 extensions/vehicle_usage.yaml。"],
        ["数据来源提示“未识别”", "SQL 使用了未登记来源映射的表", "确认车辆相关 SQL 含 vehicle_usage；更新 text2sql._source_note 的来源映射并回归。"],
        ["P3 生成的是模板", "离线、0.5B、校验失败或模型不可用", "查看页面提示；可按提示检查绑定或切 3B/DeepSeek 后重试。"],
        ["P3 下载 Word 失败", "python-docx 未安装或写入权限不足", "确认 .venv 中有 python-docx；检查磁盘与目录权限；先下载 Markdown。"],
        ["P4 AI 核查提示没有出现", "还在生成、模型加载中或按钮被点太早", "等待并确认页面无 Stop；0.5B 点击后可能较慢；可直接使用离线模板。"],
        ["DeepSeek 调用失败", "Key 无效/过期、网络或 .env 未加载", "检查 .env 与网络；重启应用；不要显示/粘贴密钥；必要时切本地/离线。"],
        ["模型列表为空", "Ollama 未启动或模型未在指定 OLLAMA_MODELS 目录", "查看 .run/ollama.log；用 ollama list 确认 qwen2.5-coder:3b；重新导入模型。"],
        ["Linux 启动时报 Python/路径错误", "服务器 Python 或 Ollama 路径与 macOS 不同", "安装 Python 3.11；用 PYTHON_BIN=/path/to/python3.11 ./run_demo.sh 指定；安装 Linux 版 Ollama。"],
        ["局域网其他电脑打不开", "服务默认只监听 127.0.0.1", "临时验证可 HOST=0.0.0.0 ./run_demo.sh；正式内网应通过 Nginx/SSO 反向代理并配置防火墙。"],
        ["内网可否继续用 DeepSeek API", "外部 API 涉及数据出网", "敏感数据严禁出网；只有经批准的公开/脱敏场景才可使用外部 API，并保留审批与审计。"],
    ],
    widths=[4.1, 4.4, 8.1],
    font_size=8.0,
)

# ---------------------------------------------------------------------------
# 14. Security / compliance
# ---------------------------------------------------------------------------
h1("14 安全与合规")
h2("14.1 数据边界")
bullets([
    "当前环境只使用公开法规、公开采购公告和合成业务数据（含模拟接入的公车使用记录）；不接收真实案件、举报、个人信息。",
    "不要把真实数据录入本演示系统或发送给公网模型；若要做真实数据试点，必须先完成数据分类分级、权限审批、内网部署、日志审计和保密评估。",
    "合成数据中的姓名、身份证号、手机号、银行账号、车辆与驾驶员均为程序生成，不对应真实主体。",
])
h2("14.2 凭据与密钥")
bullets([
    "DeepSeek API Key 仅保存在本地 .env（权限 600），不写入源码、文档、截图或版本库。",
    "不要把密钥发到聊天或工单；若已暴露，请尽快轮换。",
    "共享屏幕演示时，避免打开 .env 或包含密钥的窗口。",
])
h2("14.3 人工复核与责任")
bullets([
    "P1 的条文引用、P2 的 SQL 与结果、P3 的草稿与引用、P4 的规则命中都需人工复核。",
    "AI 不替代事实认定、定性量纪、处分决定；系统只提供线索与草稿。",
    "重要操作保留 QueryPlan、SQL、命中的 payment_id、citation 编号、模型版本与生成结果，便于回溯。",
])
h2("14.4 内网/生产化清单")
bullets([
    "接入 SSO 与最小权限；按部门、案件、数据分级授权；只读账号；导出审批。",
    "模型私有化/内网部署；禁止公网 API 接收敏感数据；模型与提示词版本登记。",
    "数据资产目录、数据血缘、质量校验、语义映射与验收记录纳入版本管理。",
    "正式审计日志、数据留存策略、异常回滚与离线兜底；演示级 activity_log 不能直接作为生产审计。",
    "评测集、红队（提示注入、越权、幻觉）和人工复核流程；影子模式上线。",
    "与保密、信息技术、案件监督管理等部门完成备案/审批。",
])

# ---------------------------------------------------------------------------
# 15. Appendix
# ---------------------------------------------------------------------------
h1("15 附录")
h2("附录 A　示例问题清单")
h3("P1")
bullets([
    "党员违纪的处分种类有哪些？",
    "监督执纪工作规则对问题线索处置方式是怎么规定的？",
    "监察机关在调查中可以采取哪些措施？",
    "公职人员收受可能影响公正行使公权力的礼品礼金，会有什么后果？",
])
h3("P2（聚合，语义层）")
bullets([
    "各村领取补贴的人数",
    "各村领取补贴的人数和总金额",
    "各补贴项目的发放总额、发放人次和领取人数",
    "各省政府采购项目数量和预算总额排名",
    "各采购阶段的项目数量",
    "政府采购预算总额最高的5个省份",
])
h3("P2（明细/记录，示例库）")
bullets([
    "哪些人去世后仍在领取补贴",
    "同一银行账号被多个不同人员使用的账号",
    "同一人同一项目同一天同一金额重复领取的记录",
    "预算金额最高的5个政府采购项目",
])
h3("P2（新表接入后，vehicle 扩展）")
bullets([
    "各车辆的行驶里程合计",
    "周末用车次数最多的3辆车",
    "各用途的用车次数",
])
h2("附录 B　关键命令")
code_block([
    "./run_demo.sh                         # 一键启动",
    "curl http://127.0.0.1:8501/_stcore/health",
    "PORT=8502 ./run_demo.sh               # 指定端口",
    "HOST=0.0.0.0 ./run_demo.sh            # 局域网临时访问（需防火墙/反代）",
    "PYTHON_BIN=/path/to/python3.11 ./run_demo.sh",
    ".venv/bin/python scripts/smoke_test.py",
    ".venv/bin/python scripts/build_p2_eval.py",
    "OLLAMA_MODEL=qwen2.5-coder:3b .venv/bin/python scripts/eval_p2_semantic.py",
    ".venv/bin/python scripts/generate_vehicle_usage.py",
])
h2("附录 C　主要文件清单")
add_table(
    ["文件/目录", "用途"],
    [
        ["streamlit_app.py", "统一管理台入口：工作台、P1–P4、数据资产、内容维护、模型与接口、使用指南、系统说明。"],
        ["app/rag.py", "P1 法规检索与带引用回答。"],
        ["app/semantic.py", "P2 语义层校验、QueryPlan 规范化、SQL 编译、语义扩展加载。"],
        ["app/p2_service.py", "P2 路由：语义层 → 示例库 → 自由 SQL。"],
        ["app/text2sql.py", "示例库、SQL AST 校验、只读执行与自由 SQL 兜底。"],
        ["app/docgen.py / docgen_structured.py", "P3 模板/结构化生成、校核、Word 导出。"],
        ["app/anomaly.py", "P4 规则筛选、自检、AI/模板摘要。"],
        ["app/llm.py", "Ollama / DeepSeek / 离线 provider。"],
        ["app/ingest.py / catalog.py / activity.py", "新表质检与落库、数据目录、操作记录。"],
        ["app/regulation_admin.py", "法规内容主库、版本记录、BM25 索引重建、回滚。"],
        ["scripts/init_regulation_db.py", "初始化/同步法规内容三表与检索索引。"],
        ["scripts/generate_synthetic.py / parse_regulations.py / build_db.py", "数据生成、法规解析、DuckDB 构建。"],
        ["scripts/generate_vehicle_usage.py", "生成新表接入模拟 CSV。"],
        ["docs/content-maintenance.md", "法规与内容维护设计、DuckDB 边界、其他资产维护矩阵。"],
        ["docs/p2-semantic-validation.md", "P2 验证方法与原始/规范化结果。"],
        ["docs/系统使用指南.docx / .pdf", "本说明书。"],
        ["docs/images/", "使用说明书截图。"],
        ["data/catalog/datasets.json", "数据资产目录。"],
        ["data/semantic/p2_semantic.yaml", "基础语义层定义。"],
        ["data/semantic/extensions/vehicle_usage.yaml", "新表接入后生成的车辆语义扩展。"],
        ["data/eval/p2_semantic_eval.jsonl", "40 题 P2 评测集。"],
    ],
    widths=[7.0, 9.2],
    font_size=8.4,
)
h2("附录 D　修订记录")
add_table(
    ["版本", "日期", "变更"],
    [
        ["V1.0", "2026-12-18", "P1–P4 初始演示版：法规检索、示例问数、模板文书、规则筛查。"],
        ["V1.1", "2026-12-18", "方案 B：Qwen2.5-Coder-3B、P2 语义层 + QueryPlan 编译 + 40 题评测；P3 结构化生成与事实/引用绑定。"],
        ["V1.2", "2026-12-18", "全站蓝白高对比主题，修复文字可读性；配置 DeepSeek API；首版使用说明书与截图。"],
        ["V1.3", "2026-12-18", "中文为主重构；工作台、数据资产、模型与接口、使用指南；新表接入模拟；内网部署清单与本版说明书。"],
        ["V1.4", "2026-12-21", "新增内容维护：DuckDB 法规内容主库、新增/修改/停用/回滚、即时重建 BM25；维护矩阵与 DuckDB 边界。"],
        ["V1.5", "2026-12-21", "语义问数规则：法规内容变更示例、领域守卫、法规内容视图与自由 SQL schema 扩展。"],
    ],
    widths=[1.8, 2.6, 11.8],
    font_size=8.8,
)
para("")
callout(
    "结束语",
    "演示的目标不是让模型替代人，而是让“查法规、问数据、写文书、找线索、管数据”每一步都更可解释、更可复核。\n"
    "请在演示和后续扩展中始终保留：公开/合成数据、引用溯源、人工复核和清晰的边界说明。",
)

doc.save(OUT)
print("wrote", OUT)
