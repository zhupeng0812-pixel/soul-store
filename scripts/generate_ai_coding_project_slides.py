from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_VERTICAL_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


OUTPUT = Path("docs/reports/soulstore-ai-coding-playbook-20260311.pptx")
WIDE_WIDTH = Inches(13.333)
WIDE_HEIGHT = Inches(7.5)

BG = "F5F0E8"
SURFACE = "FFFDFC"
INK = "202531"
MUTED = "666E80"
LINE = "D9D3C8"
TEAL = "145B63"
TEAL_SOFT = "DDEDEE"
AMBER = "C88517"
AMBER_SOFT = "F8E9CC"
TERRA = "B85C38"
TERRA_SOFT = "F6DDD2"
NAVY = "27324B"
NAVY_SOFT = "E1E6F1"
GREEN = "2E6A43"
GREEN_SOFT = "E1EFE4"

FONT_CN = "PingFang SC"
FONT_EN = "Aptos"


def rgb(value):
    return RGBColor.from_string(value)


def set_background(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(BG)

    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.5), Inches(-0.7), Inches(3.3), Inches(3.3))
    circle.fill.solid()
    circle.fill.fore_color.rgb = rgb(TEAL)
    circle.fill.transparency = 0.84
    circle.line.fill.background()

    circle2 = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(-0.6), Inches(5.8), Inches(2.8), Inches(2.8))
    circle2.fill.solid()
    circle2.fill.fore_color.rgb = rgb(AMBER)
    circle2.fill.transparency = 0.86
    circle2.line.fill.background()

    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(6.88), Inches(12.25), Inches(0.04))
    band.fill.solid()
    band.fill.fore_color.rgb = rgb(LINE)
    band.line.fill.background()


def style_shape(shape, fill_color=SURFACE, line_color=LINE, radius=True):
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill_color)
    shape.line.color.rgb = rgb(line_color)
    if radius:
        try:
            shape.adjustments[0] = 0.12
        except Exception:
            pass
    return shape


def add_textbox(slide, left, top, width, height):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Pt(8)
    tf.margin_right = Pt(8)
    tf.margin_top = Pt(6)
    tf.margin_bottom = Pt(6)
    return box


def add_paragraph(tf, text, size, color=INK, bold=False, align=PP_ALIGN.LEFT, level=0, font=FONT_CN):
    p = tf.add_paragraph()
    p.text = text
    p.level = level
    p.alignment = align
    p.space_after = Pt(4)
    p.space_before = Pt(0)
    p.line_spacing = 1.16
    run = p.runs[0]
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return p


def set_first_paragraph(tf, text, size, color=INK, bold=False, align=PP_ALIGN.LEFT, font=FONT_CN):
    tf.clear()
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    p.space_after = Pt(4)
    p.line_spacing = 1.12
    run = p.runs[0]
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return p


def add_eyebrow(slide, text):
    box = add_textbox(slide, Inches(0.7), Inches(0.42), Inches(5.4), Inches(0.28))
    set_first_paragraph(box.text_frame, text, 11, TEAL, True, font=FONT_EN)


def add_title(slide, title, subtitle=None):
    box = add_textbox(slide, Inches(0.7), Inches(0.66), Inches(9.0), Inches(0.7))
    set_first_paragraph(box.text_frame, title, 27, INK, True)
    if subtitle:
        sub = add_textbox(slide, Inches(0.7), Inches(1.18), Inches(10.5), Inches(0.5))
        set_first_paragraph(sub.text_frame, subtitle, 12.5, MUTED)


def add_footer(slide, idx, total, sources):
    source = add_textbox(slide, Inches(0.62), Inches(6.93), Inches(10.8), Inches(0.26))
    set_first_paragraph(source.text_frame, f"Sources: {sources}", 8.5, MUTED, font=FONT_EN)
    page = add_textbox(slide, Inches(11.75), Inches(6.9), Inches(0.8), Inches(0.3))
    set_first_paragraph(page.text_frame, f"{idx}/{total}", 10, TEAL, True, PP_ALIGN.RIGHT, FONT_EN)


def add_badge(slide, left, top, width, text, fill_color, text_color=INK):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, Inches(0.38))
    style_shape(shape, fill_color=fill_color, line_color=fill_color)
    tf = shape.text_frame
    tf.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(tf, text, 10.5, text_color, True, PP_ALIGN.CENTER, FONT_EN if text.isascii() else FONT_CN)
    return shape


def add_card(slide, left, top, width, height, title, bullets=None, fill_color=SURFACE, accent=TEAL, bullet_size=13, title_size=17):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    style_shape(shape, fill_color=fill_color, line_color=LINE)
    tf = shape.text_frame
    tf.margin_left = Pt(12)
    tf.margin_right = Pt(12)
    tf.margin_top = Pt(10)
    tf.margin_bottom = Pt(10)
    tf.vertical_anchor = MSO_VERTICAL_ANCHOR.TOP
    set_first_paragraph(tf, title, title_size, accent, True)
    if bullets:
        for bullet in bullets:
            add_paragraph(tf, f"• {bullet}", bullet_size, INK)
    accent_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, Inches(0.08))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = rgb(accent)
    accent_bar.line.fill.background()
    return shape


def add_metric_card(slide, left, top, width, height, label, value, note, fill_color, accent):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    style_shape(shape, fill_color=fill_color, line_color=LINE)
    tf = shape.text_frame
    tf.margin_left = Pt(12)
    tf.margin_right = Pt(12)
    tf.margin_top = Pt(10)
    tf.margin_bottom = Pt(10)
    set_first_paragraph(tf, label, 12, accent, True)
    add_paragraph(tf, value, 24, INK, True, font=FONT_EN if value.isascii() else FONT_CN)
    add_paragraph(tf, note, 11.5, MUTED)
    return shape


def add_step(slide, left, top, width, height, number, title, body, accent):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    style_shape(shape, fill_color=SURFACE, line_color=LINE)
    tf = shape.text_frame
    tf.margin_left = Pt(10)
    tf.margin_right = Pt(10)
    tf.margin_top = Pt(8)
    tf.margin_bottom = Pt(8)
    set_first_paragraph(tf, number, 10.5, accent, True, font=FONT_EN)
    add_paragraph(tf, title, 14, INK, True)
    add_paragraph(tf, body, 11, MUTED)
    return shape


def add_arrow(slide, left, top):
    box = add_textbox(slide, left, top, Inches(0.32), Inches(0.3))
    set_first_paragraph(box.text_frame, "→", 16, MUTED, True, PP_ALIGN.CENTER, FONT_EN)


def build_cover(slide):
    set_background(slide)

    panel = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.6), Inches(0.82), Inches(2.82), Inches(5.35))
    style_shape(panel, fill_color=NAVY, line_color=NAVY)
    tf = panel.text_frame
    tf.margin_left = Pt(14)
    tf.margin_right = Pt(14)
    tf.margin_top = Pt(14)
    tf.margin_bottom = Pt(14)
    set_first_paragraph(tf, "本次分享聚焦", 12, "D7DFEC", True)
    for line in [
        "把 AI Coding 从“能写代码”提升为“能稳定交付项目”",
        "所有经验都来自 SoulStore 仓库里的真实文档链路",
        "重点不是提示词，而是范围、验收、问题与组织记忆",
    ]:
        add_paragraph(tf, f"• {line}", 13, "FFFFFF")

    add_badge(slide, Inches(0.78), Inches(0.74), Inches(2.0), "SoulStore", TEAL_SOFT, TEAL)
    title = add_textbox(slide, Inches(0.75), Inches(1.55), Inches(8.2), Inches(1.3))
    set_first_paragraph(title.text_frame, "用 AI Coding 做软件项目的经验与规范", 29, INK, True)
    sub = add_textbox(slide, Inches(0.78), Inches(2.8), Inches(7.8), Inches(0.55))
    set_first_paragraph(sub.text_frame, "基于 `docs/` 开发规范、需求链路、验收记录与 issue 复盘整理", 13, MUTED)

    add_badge(slide, Inches(0.78), Inches(4.12), Inches(2.5), "Draft → Requirement → Plan", AMBER_SOFT, AMBER)
    add_badge(slide, Inches(3.45), Inches(4.12), Inches(2.26), "Test → Summary", TEAL_SOFT, TEAL)
    add_badge(slide, Inches(5.88), Inches(4.12), Inches(2.95), "Issue-driven feedback", TERRA_SOFT, TERRA)

    note = add_textbox(slide, Inches(0.8), Inches(5.0), Inches(8.0), Inches(0.9))
    set_first_paragraph(note.text_frame, "一句话结论：AI 会先放大开发速度，也会更快放大范围漂移、文档失真和验收缺失。", 18, INK, True)
    add_paragraph(note.text_frame, "真正让项目稳定的不是更多生成，而是更明确的主文档链路和更严格的闭环记录。", 13, MUTED)

    footer_note = add_textbox(slide, Inches(0.78), Inches(6.15), Inches(4.8), Inches(0.35))
    set_first_paragraph(footer_note.text_frame, "2026-03-11", 10.5, TEAL, True, font=FONT_EN)


def build_slide_2(slide):
    set_background(slide)
    add_eyebrow(slide, "Reality Check")
    add_title(slide, "先说结论：AI 会先放大速度，再放大失控", "SoulStore 当前文档给出的真实观察不是“功能不够”，而是“治理能力跟不上功能密度”。")

    quote = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.72), Inches(1.72), Inches(12.0), Inches(0.82))
    style_shape(quote, fill_color="FBF7F1", line_color=LINE)
    tf = quote.text_frame
    tf.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(tf, "功能可演示 ≠ 版本可发布；AI 更容易把这两个阶段混成一件事。", 17, NAVY, True, PP_ALIGN.CENTER)

    add_metric_card(slide, Inches(0.82), Inches(2.82), Inches(2.75), Inches(1.55), "功能完成度", "高", "Web 主平台能力已经非常丰富。", GREEN_SOFT, GREEN)
    add_metric_card(slide, Inches(3.78), Inches(2.82), Inches(2.75), Inches(1.55), "Web 可用性", "高", "主链路闭环已形成。", TEAL_SOFT, TEAL)
    add_metric_card(slide, Inches(6.74), Inches(2.82), Inches(2.75), Inches(1.55), "生产可交付性", "中低", "部署、告警、隔离、配额仍是闸门。", AMBER_SOFT, AMBER)
    add_metric_card(slide, Inches(9.7), Inches(2.82), Inches(2.45), Inches(1.55), "文档一致性", "中", "命名和版本口径需要收敛。", TERRA_SOFT, TERRA)

    add_card(
        slide,
        Inches(0.82),
        Inches(4.68),
        Inches(5.62),
        Inches(1.65),
        "为什么 AI 项目更容易失控",
        [
            "模型很擅长扩展功能，但不会自动收敛范围。",
            "当“最新文档”不唯一时，AI 会把旧结论重新带回实现。",
            "如果没有验收日志，代码完成会被误判为需求完成。",
        ],
        fill_color=SURFACE,
        accent=TERRA,
        bullet_size=12,
    )
    add_card(
        slide,
        Inches(6.65),
        Inches(4.68),
        Inches(5.5),
        Inches(1.65),
        "SoulStore 给出的答案",
        [
            "先把 `work_id + requirement + acceptance log + summary` 定义成最小闭环。",
            "把问题和事故单独成文，逼架构和流程回写。",
            "让文档流转成为 AI Coding 的控制面，而不是附属品。",
        ],
        fill_color=SURFACE,
        accent=TEAL,
        bullet_size=12,
    )

    add_footer(slide, 2, 10, "docs/summary/release-1.0-status-summary-20260307.md")


def build_slide_3(slide):
    set_background(slide)
    add_eyebrow(slide, "Operating System")
    add_title(slide, "项目操作系统：先把闭环定义清楚", "文档规范给出的不是存档格式，而是一套 AI Coding 项目的执行操作系统。")

    steps = [
        ("01", "Draft", "并行探索、方案比选"),
        ("02", "Requirement", "唯一目标与验收定义"),
        ("03", "Plan", "工程拆解与迭代顺序"),
        ("04", "Test", "自动化与手动验收"),
        ("05", "Summary", "偏差、结论、下一步"),
        ("06", "Archive", "沉淀为组织记忆"),
    ]
    left = 0.8
    top = 2.1
    width = 1.76
    for idx, item in enumerate(steps):
        add_step(slide, Inches(left + idx * 2.0), Inches(top), Inches(width), Inches(1.5), item[0], item[1], item[2], TEAL if idx % 2 == 0 else AMBER)
        if idx < len(steps) - 1:
            add_arrow(slide, Inches(left + idx * 2.0 + 1.82), Inches(2.63))

    add_card(
        slide,
        Inches(0.82),
        Inches(4.18),
        Inches(5.8),
        Inches(1.78),
        "闭环中的四条硬规则",
        [
            "一个开发主题必须先有唯一 `work_id`。",
            "一个主题只能保留一份当前有效的 requirement。",
            "范围变更优先更新 requirement，不在 plan 里偷偷改。",
            "测试结论必须回写到 summary。",
        ],
        accent=TEAL,
        bullet_size=12,
    )
    add_card(
        slide,
        Inches(6.82),
        Inches(4.18),
        Inches(5.28),
        Inches(1.78),
        "对 AI Coding 的意义",
        [
            "把“上下文”从聊天记录转成稳定文档对象。",
            "让模型有唯一上游，不必猜哪个版本算最新。",
            "把交付判断从“代码看起来差不多”改成“链路是否闭环”。",
        ],
        accent=TERRA,
        bullet_size=12,
    )

    band = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(6.18), Inches(11.3), Inches(0.42))
    style_shape(band, fill_color=TEAL_SOFT, line_color=TEAL_SOFT)
    band.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(band.text_frame, "AI Coding 的最小治理单元 = `work_id + requirement + acceptance log + summary`", 12.5, TEAL, True, PP_ALIGN.CENTER, FONT_EN)

    add_footer(slide, 3, 10, "docs/helps/documentation-process-spec.md, docs/README.md")


def build_slide_4(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 1")
    add_title(slide, "规则一：一主题一主链，不给 AI 多个“最新版本”", "解决的核心问题不是命名好不好看，而是让人和模型都能稳定找到唯一事实源。")

    add_card(
        slide,
        Inches(0.82),
        Inches(1.95),
        Inches(7.2),
        Inches(3.82),
        "应该怎么做",
        [
            "先创建 `<track>-<nnn>` 形式的 `work_id`，例如 `rls11-002`、`desktop-001`。",
            "所有 requirement / plan / test / summary 都复用同一个 `work_id`。",
            "draft 允许多人并行，但 requirement 阶段必须收敛为唯一主文档。",
            "requirement 不带作者名、不带日期；test-report 必须带日期；plan 必须带迭代名。",
        ],
        accent=TEAL,
    )
    add_card(
        slide,
        Inches(8.25),
        Inches(1.95),
        Inches(3.9),
        Inches(3.82),
        "它解决什么",
        [
            "杜绝 `plan-final-v2` 这类假“最新版”。",
            "降低检索成本和上下文拼接成本。",
            "避免 `phase / sprint / prd` 语义漂移。",
            "让 AI 在读仓库时更容易命中唯一上游。",
        ],
        accent=AMBER,
        bullet_size=12,
    )

    formula = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(5.96), Inches(11.35), Inches(0.78))
    style_shape(formula, fill_color="FBF7F1", line_color=LINE)
    tf = formula.text_frame
    set_first_paragraph(tf, "统一命名公式", 11.5, TERRA, True)
    add_paragraph(tf, "`<work_id>-<slug>-<doc_type>[-<suffix>].md`", 16, INK, True, font=FONT_EN)
    add_paragraph(tf, "例如：`rls11-002-cross-runtime-skills-management-requirement.md`", 11.5, MUTED, font=FONT_EN)

    add_footer(slide, 4, 10, "docs/helps/documentation-process-spec.md")


def build_slide_5(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 2")
    add_title(slide, "规则二：需求写清边界，AI 才不会偷改范围", "在 AI Coding 里，先写“不做什么”和“怎么验收”，价值通常高于再多写几页实现想法。")

    add_card(
        slide,
        Inches(0.82),
        Inches(2.0),
        Inches(5.55),
        Inches(3.98),
        "Requirement 最小结构",
        [
            "背景：为什么值得做。",
            "目标 / 非目标：防止 AI 把旁支功能带进来。",
            "范围 / 用户场景：限定当前版本边界。",
            "验收标准：后续 test 和手验的唯一上游。",
            "依赖与风险：提前暴露系统约束。",
        ],
        accent=TEAL,
    )
    add_card(
        slide,
        Inches(6.6),
        Inches(2.0),
        Inches(5.52),
        Inches(3.98),
        "仓库里的真实做法：`rls11-002`",
        [
            "先评估当前实现和结构性缺口，而不是直接开写代码。",
            "参考外部方案，但明确写出哪些点“不直接照搬”。",
            "把 `rls11-003` 自动化审核拆出去，避免当前版本被拖成无限范围。",
            "结论先收敛成“这次只做什么、不做什么”。",
        ],
        accent=TERRA,
        bullet_size=12,
    )

    note = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(6.2), Inches(11.3), Inches(0.42))
    style_shape(note, fill_color=AMBER_SOFT, line_color=AMBER_SOFT)
    note.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(note.text_frame, "经验：先把边界写进 requirement，再让 AI 参与实现；否则模型会持续把“看起来合理”的扩展带进主线。", 12.2, AMBER, True, PP_ALIGN.CENTER)

    add_footer(slide, 5, 10, "docs/helps/documentation-process-spec.md, docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md")


def build_slide_6(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 3")
    add_title(slide, "规则三：计划按迭代维护，不把原型误判成 1.0", "AI 擅长快速把原型铺开，但版本收敛必须靠 plan 文档把节奏重新拉回工程现实。")

    banner = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(1.78), Inches(11.3), Inches(0.6))
    style_shape(banner, fill_color=NAVY_SOFT, line_color=NAVY_SOFT)
    banner.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(banner.text_frame, "Soul Desktop 的关键动作不是“继续堆功能”，而是先把当前状态重定义为 `Alpha Baseline`。", 14.2, NAVY, True, PP_ALIGN.CENTER, FONT_EN)

    timeline = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(2.65), Inches(6.6), Inches(3.32))
    style_shape(timeline, fill_color=SURFACE, line_color=LINE)
    tf = timeline.text_frame
    tf.margin_left = Pt(12)
    tf.margin_right = Pt(12)
    tf.margin_top = Pt(10)
    tf.margin_bottom = Pt(10)
    set_first_paragraph(tf, "按 Sprint 收敛真实边界", 17, TEAL, True)
    for line in [
        "Sprint A：桌面应用壳、工作区、文件系统、恢复、设置基础",
        "Sprint B：本地 Runtime，ask / plan / agent 三模式和审批闭环",
        "Sprint C：远程工作区、会话恢复、远程文件链路",
        "Sprint D：技能中心、诊断、错误恢复、打包与可交付性",
    ]:
        add_paragraph(tf, f"• {line}", 12.5, INK)

    add_card(
        slide,
        Inches(7.65),
        Inches(2.65),
        Inches(4.47),
        Inches(3.32),
        "这类 plan 对 AI Coding 的价值",
        [
            "停止“一次性完成全部 Sprint”的虚假口径。",
            "明确哪些能力属于页面壳，哪些才算产品级闭环。",
            "每个 Sprint 独立开发、测试、总结、提交。",
            "验收通过后再进入下一个 Sprint，避免无限并行。",
        ],
        accent=TERRA,
        bullet_size=12,
    )

    add_footer(slide, 6, 10, "docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md")


def build_slide_7(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 4")
    add_title(slide, "规则四：工具、资源、Prompt、Skill 必须分层治理", "AI 项目一旦进入“可执行能力”阶段，真正的难点就从生成代码变成运行时治理。")

    add_card(
        slide,
        Inches(0.82),
        Inches(1.95),
        Inches(5.45),
        Inches(1.8),
        "Tools",
        [
            "给模型“做事”的函数接口。",
            "任何会改外部状态的工具都默认是高风险能力。",
        ],
        fill_color=TEAL_SOFT,
        accent=TEAL,
        bullet_size=11.8,
    )
    add_card(
        slide,
        Inches(6.62),
        Inches(1.95),
        Inches(5.5),
        Inches(1.8),
        "Resources",
        [
            "给系统“拿资料”的只读上下文。",
            "适合显式装配上下文，不应和可执行工具混在一起。",
        ],
        fill_color=NAVY_SOFT,
        accent=NAVY,
        bullet_size=11.8,
    )
    add_card(
        slide,
        Inches(0.82),
        Inches(4.02),
        Inches(5.45),
        Inches(1.86),
        "Prompts",
        [
            "用户选择的工作流模板。",
            "非常适合作为第一阶段可控能力封装，而不是直接放任 agent 自由发挥。",
        ],
        fill_color=AMBER_SOFT,
        accent=AMBER,
        bullet_size=11.6,
    )
    add_card(
        slide,
        Inches(6.62),
        Inches(4.02),
        Inches(5.5),
        Inches(1.86),
        "Skill / Release",
        [
            "要被当成可分发工件管理：artifact、checksum、审核、回滚。",
            "普通用户只能看到、下载和安装 `approved release`。",
        ],
        fill_color=TERRA_SOFT,
        accent=TERRA,
        bullet_size=11.6,
    )

    note = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(6.12), Inches(11.3), Inches(0.45))
    style_shape(note, fill_color="FBF7F1", line_color=LINE)
    note.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(note.text_frame, "经验：不要把“AI 能调用”直接等同于“平台可上线”。在 SoulStore 里，Skill 已经收口到 release 粒度审核和 artifact 追溯。", 12, INK, True, PP_ALIGN.CENTER)

    add_footer(slide, 7, 10, "docs/helps/mcp-protocol-best-practices-and-tooling-reference.md, docs/helps/skills-review-rules-current-baseline.md")


def build_slide_8(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 5")
    add_title(slide, "规则五：验收日志是 AI Coding 的控制面", "没有验收日志，项目只是在持续产生代码；有验收日志，项目才开始产生可信的交付证据。")

    lane = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(2.0), Inches(7.0), Inches(3.9))
    style_shape(lane, fill_color=SURFACE, line_color=LINE)
    tf = lane.text_frame
    tf.margin_left = Pt(12)
    tf.margin_right = Pt(12)
    tf.margin_top = Pt(10)
    tf.margin_bottom = Pt(10)
    set_first_paragraph(tf, "Sprint A 的闭环记录模板", 17, TEAL, True)
    for item in [
        "问题 / 调整",
        "修改",
        "自动测试",
        "手动验收",
        "结论",
        "下一步",
    ]:
        add_paragraph(tf, f"• {item}", 14, INK, True if item in {"自动测试", "手动验收", "结论"} else False)

    add_card(
        slide,
        Inches(8.05),
        Inches(2.0),
        Inches(4.06),
        Inches(1.88),
        "记录规则",
        [
            "在同一文档按时间顺序持续追加。",
            "如果只是讨论，没有代码或文档落地，不单独记一条。",
            "需求调整必须写清楚影响范围。",
        ],
        accent=AMBER,
        bullet_size=11.5,
    )
    add_card(
        slide,
        Inches(8.05),
        Inches(4.02),
        Inches(4.06),
        Inches(1.88),
        "为什么有效",
        [
            "逼 AI 输出变成可核对的证据链。",
            "把“看起来修好了”改成“自动测试 + 手验已闭环”。",
            "让下一次迭代直接建立在真实结论上。",
        ],
        accent=TERRA,
        bullet_size=11.5,
    )

    loop = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(6.12), Inches(11.3), Inches(0.45))
    style_shape(loop, fill_color=GREEN_SOFT, line_color=GREEN_SOFT)
    loop.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(loop.text_frame, "AI Coding 最怕“没有关闭动作”。验收日志就是把每一轮输出关上，再决定下一轮是否继续。", 12, GREEN, True, PP_ALIGN.CENTER)

    add_footer(slide, 8, 10, "docs/tests/desktop/desktop-001-sprint-a-acceptance-log-20260308.md")


def build_slide_9(slide):
    set_background(slide)
    add_eyebrow(slide, "Rule 6")
    add_title(slide, "规则六：真实问题单独建档，用 issue 反哺架构", "AI Coding 后期的主要风险不是“写不出来”，而是“写出来后边界不清、约束不明、性能假设失真”。")

    headline = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(1.82), Inches(11.3), Inches(0.52))
    style_shape(headline, fill_color="FBF7F1", line_color=LINE)
    headline.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(headline.text_frame, "把性能评估、竞态、部署事故单独成文，才能让“系统约束”正式进入项目记忆。", 13.5, NAVY, True, PP_ALIGN.CENTER)

    add_card(
        slide,
        Inches(0.82),
        Inches(2.62),
        Inches(5.46),
        Inches(3.36),
        "案例 A：`ISS-002` 100 并发评估",
        [
            "先把“100 并发”拆成 4 类场景，而不是空喊一个数字。",
            "明确当前 `uvicorn --workers 1` 与进程内实时状态冲突。",
            "给出版本决策：这项不纳入 `1.0.0`，延期到 `1.0.x`。",
            "经验：AI 能快速补接口，但不能替你证明系统已经可扩容。",
        ],
        accent=AMBER,
        bullet_size=11.6,
    )
    add_card(
        slide,
        Inches(6.66),
        Inches(2.62),
        Inches(5.46),
        Inches(3.36),
        "案例 B：`ISS-003` SSH 连接池竞态",
        [
            "区分“容器服务未就绪”和“底层 SSH 连接不可用”。",
            "发现文件代理失败不该直接失效整条连接池条目。",
            "修复后补回归测试，把经验固化到共享基础设施层。",
            "经验：共享资源问题必须用 issue 文档显式沉淀，不能只停留在一次修复。",
        ],
        accent=TERRA,
        bullet_size=11.6,
    )

    add_footer(slide, 9, 10, "docs/issues/iss-002-soulstore-core-100-concurrency-performance-assessment-20260309.md, docs/issues/iss-003-openclaw-deploy-ssh-pool-race-20260310.md")


def build_slide_10(slide):
    set_background(slide)
    add_eyebrow(slide, "Checklist")
    add_title(slide, "团队执行清单：AI Coding 项目至少守住这 10 条", "把下面 10 条当成最低工程纪律，项目会比单纯强调“多写提示词”稳定得多。")

    checklist_left = [
        "1. 先建 `work_id`，再开始开发主题。",
        "2. 一主题只保留一份主 requirement。",
        "3. requirement 先写非目标、范围和验收标准。",
        "4. plan 按迭代维护，不复制“最终版”。",
        "5. 范围变化先改文档，再改代码。",
    ]
    checklist_right = [
        "6. 高风险工具默认保留人工确认入口。",
        "7. tool / resource / prompt / skill 分层设计。",
        "8. 验收日志统一沉淀自动测试与手验结论。",
        "9. 缺陷、性能、竞态独立成 issue 文档。",
        "10. 每个主题最终必须写 summary，形成组织记忆。",
    ]

    add_card(slide, Inches(0.82), Inches(2.0), Inches(5.6), Inches(3.9), "执行清单 A", checklist_left, accent=TEAL, bullet_size=12.2)
    add_card(slide, Inches(6.58), Inches(2.0), Inches(5.54), Inches(3.9), "执行清单 B", checklist_right, accent=TERRA, bullet_size=12.2)

    closing = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.82), Inches(6.12), Inches(11.3), Inches(0.45))
    style_shape(closing, fill_color=NAVY, line_color=NAVY)
    closing.text_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    set_first_paragraph(closing.text_frame, "最后一句：AI Coding 不是减少工程，而是把原来隐性的工程工作全部显式化。", 12.3, "FFFFFF", True, PP_ALIGN.CENTER)

    add_footer(slide, 10, 10, "docs/helps/documentation-process-spec.md and current project examples")


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    presentation = Presentation()
    presentation.slide_width = WIDE_WIDTH
    presentation.slide_height = WIDE_HEIGHT

    builders = [
        build_cover,
        build_slide_2,
        build_slide_3,
        build_slide_4,
        build_slide_5,
        build_slide_6,
        build_slide_7,
        build_slide_8,
        build_slide_9,
        build_slide_10,
    ]

    for builder in builders:
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        builder(slide)

    presentation.save(OUTPUT)
    print(f"saved {OUTPUT}")


if __name__ == "__main__":
    main()
