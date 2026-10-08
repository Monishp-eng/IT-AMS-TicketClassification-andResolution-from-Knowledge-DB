from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN

def create_impressive_slide():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    # Colors
    BG_DARK = RGBColor(15, 23, 42)
    CARD_BG = RGBColor(30, 41, 59)
    CARD_BORDER = RGBColor(51, 65, 85)
    ACCENT_CYAN = RGBColor(56, 189, 248)
    ACCENT_GREEN = RGBColor(52, 211, 153)
    ACCENT_AMBER = RGBColor(251, 191, 36)
    ACCENT_PURPLE = RGBColor(192, 132, 252)
    ACCENT_ROSE = RGBColor(251, 113, 133)
    TEXT_WHITE = RGBColor(248, 250, 252)
    TEXT_MUTED = RGBColor(148, 163, 184)
    TEXT_BODY = RGBColor(203, 213, 225)
    METRIC_BG = RGBColor(30, 58, 95)

    # 1. Background
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG_DARK
    bg.line.color.rgb = BG_DARK

    # ═══════════════════════════════════════════
    # 2. HEADER — Title + Subtitle
    # ═══════════════════════════════════════════
    header = slide.shapes.add_textbox(Inches(0.6), Inches(0.25), Inches(8.5), Inches(0.85))
    tf = header.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.text = "IT AMS Ticket Classification & Grounded Resolution"
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = TEXT_WHITE
    p.font.name = "Segoe UI"
    p2 = tf.add_paragraph()
    p2.text = "TCS-SASTRA Hackathon  •  Hybrid RAG + Human-in-the-Loop + Hindsight AI Memory"
    p2.font.size = Pt(10)
    p2.font.color.rgb = ACCENT_CYAN
    p2.font.name = "Segoe UI"
    p2.space_before = Pt(2)

    # ═══════════════════════════════════════════
    # 3. METRICS ROW — 6 Key Stats (top-right area)
    # ═══════════════════════════════════════════
    metrics = [
        ("90%", "Category\nAccuracy", ACCENT_GREEN),
        ("100%", "Top-3 Hit\nRate", ACCENT_GREEN),
        ("0.35", "Match\nThreshold", ACCENT_AMBER),
        ("40/40", "Unit Tests\nPassing", ACCENT_CYAN),
        ("15", "KB Articles\nSeeded", ACCENT_PURPLE),
        ("5×11", "Category\nTaxonomy", TEXT_MUTED),
    ]
    metric_w = Inches(1.15)
    metric_h = Inches(0.7)
    metric_gap = Inches(0.08)
    metric_start_x = Inches(6.2)
    metric_y = Inches(0.2)

    for j, (val, label, color) in enumerate(metrics):
        mx = metric_start_x + j * (metric_w + metric_gap)
        # Metric card background
        mc = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, mx, metric_y, metric_w, metric_h)
        mc.fill.solid()
        mc.fill.fore_color.rgb = METRIC_BG
        mc.line.color.rgb = CARD_BORDER
        mc.line.width = Pt(0.5)

        # Metric text
        mtb = slide.shapes.add_textbox(mx, metric_y + Inches(0.04), metric_w, metric_h - Inches(0.08))
        mtf = mtb.text_frame
        mtf.word_wrap = True
        mtf.margin_left = mtf.margin_top = mtf.margin_right = mtf.margin_bottom = 0
        mp = mtf.paragraphs[0]
        mp.alignment = PP_ALIGN.CENTER
        mp.text = val
        mp.font.size = Pt(16)
        mp.font.bold = True
        mp.font.color.rgb = color
        mp.font.name = "Segoe UI"
        mp2 = mtf.add_paragraph()
        mp2.alignment = PP_ALIGN.CENTER
        mp2.text = label
        mp2.font.size = Pt(6.5)
        mp2.font.color.rgb = TEXT_MUTED
        mp2.font.name = "Segoe UI"
        mp2.space_before = Pt(1)

    # ═══════════════════════════════════════════
    # 4. LEFT COLUMN — Architecture + How It Works (compact text)
    # ═══════════════════════════════════════════
    left_x = Inches(0.6)
    left_w = Inches(5.6)

    # Section A: Architecture Card
    arch_y = Inches(1.15)
    arch_h = Inches(2.55)
    ac = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left_x, arch_y, left_w, arch_h)
    ac.fill.solid()
    ac.fill.fore_color.rgb = CARD_BG
    ac.line.color.rgb = CARD_BORDER
    ac.line.width = Pt(1)

    atb = slide.shapes.add_textbox(left_x + Inches(0.15), arch_y + Inches(0.12), left_w - Inches(0.3), arch_h - Inches(0.24))
    atf = atb.text_frame
    atf.word_wrap = True
    atf.margin_left = atf.margin_top = atf.margin_right = atf.margin_bottom = 0

    # Tag
    ap = atf.paragraphs[0]
    ap.text = "ARCHITECTURE & HYBRID RAG ENGINE"
    ap.font.size = Pt(8)
    ap.font.bold = True
    ap.font.color.rgb = ACCENT_CYAN
    ap.font.name = "Segoe UI"

    arch_lines = [
        ("Modular Monolith:", "FastAPI + PostgreSQL + React 19 (Vite) + Groq LLM (gpt-oss-120b, JSON mode, temp 0)"),
        ("Hybrid Scoring:", "R = 0.35·TF-IDF + 0.25·Keywords + 0.15·ErrorCode + 0.15·Category + 0.10·App"),
        ("Grounded Gate:", "Auto-resolve only when R ≥ 0.35 AND every step cites KB-xxx §Section"),
        ("Contradiction Defense:", "Detects conflicting KB articles; uncited steps are purged before delivery"),
        ("Role-Based Access:", "JWT + bcrypt RBAC — Users see clean steps only; Analysts see scores + heatmaps"),
        ("Hindsight Memory:", "Vectorize.io cognitive memory agent retains, recalls, and reflects across sessions"),
    ]
    for bold, desc in arch_lines:
        lp = atf.add_paragraph()
        lp.space_before = Pt(3)
        r1 = lp.add_run()
        r1.text = "▸ " + bold + " "
        r1.font.bold = True
        r1.font.size = Pt(8)
        r1.font.color.rgb = TEXT_WHITE
        r1.font.name = "Segoe UI"
        r2 = lp.add_run()
        r2.text = desc
        r2.font.size = Pt(7.5)
        r2.font.color.rgb = TEXT_BODY
        r2.font.name = "Segoe UI"

    # Section B: Workflow Card
    wf_y = Inches(3.85)
    wf_h = Inches(2.55)
    wc = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left_x, wf_y, left_w, wf_h)
    wc.fill.solid()
    wc.fill.fore_color.rgb = CARD_BG
    wc.line.color.rgb = CARD_BORDER
    wc.line.width = Pt(1)

    wtb = slide.shapes.add_textbox(left_x + Inches(0.15), wf_y + Inches(0.12), left_w - Inches(0.3), wf_h - Inches(0.24))
    wtf = wtb.text_frame
    wtf.word_wrap = True
    wtf.margin_left = wtf.margin_top = wtf.margin_right = wtf.margin_bottom = 0

    wp = wtf.paragraphs[0]
    wp.text = "END-TO-END WORKFLOW & LEARNING LOOPS"
    wp.font.size = Pt(8)
    wp.font.bold = True
    wp.font.color.rgb = ACCENT_GREEN
    wp.font.name = "Segoe UI"

    # Flow steps
    flow_steps = [
        ("① Intake:", "User describes issue in natural language → regex extracts error codes → app detection"),
        ("② Classify:", "Groq LLM #1 maps to category/subcategory/team with confidence + missing-info scan"),
        ("③ Retrieve:", "5-signal hybrid scoring ranks top-3 KB articles with full evidence breakdown"),
        ("④ Decision Gate:", "R ≥ 0.35 → auto-resolve with cited steps  |  R < 0.35 → route to analyst queue"),
        ("⑤ Analyst Loop:", "Review heatmap → ask 1 clarifying question (AWAITING_USER) → user reply re-runs RAG"),
        ("⑥ Learning Loop:", "Approved reply → save as new KB article → instant TF-IDF re-index → auto-resolve next time"),
        ("⑦ Spike Alerts:", "≥ 6 same-type tickets in 30 min → automatic OPEN alert to Admin dashboard"),
    ]
    for bold, desc in flow_steps:
        fp = wtf.add_paragraph()
        fp.space_before = Pt(2.5)
        r1 = fp.add_run()
        r1.text = bold + " "
        r1.font.bold = True
        r1.font.size = Pt(7.5)
        r1.font.color.rgb = TEXT_WHITE
        r1.font.name = "Segoe UI"
        r2 = fp.add_run()
        r2.text = desc
        r2.font.size = Pt(7)
        r2.font.color.rgb = TEXT_BODY
        r2.font.name = "Segoe UI"

    # ═══════════════════════════════════════════
    # 5. RIGHT COLUMN — 4 UI Screenshots
    # ═══════════════════════════════════════════
    ss_dir = "docs/screenshots/"
    right_x = Inches(6.4)
    img_w = Inches(3.15)
    img_h = Inches(2.15)
    gap_v = Inches(0.15)

    screenshots = [
        (ss_dir + "02-user-auto-resolved.png",  "User View — Auto-Resolved Ticket",    ACCENT_GREEN),
        (ss_dir + "05-analyst-evidence.png",     "Analyst — Evidence Heatmap & Scores",  ACCENT_PURPLE),
        (ss_dir + "11-spike-alert.png",          "Admin — Spike Outage Alert",           ACCENT_ROSE),
        (ss_dir + "14-evaluation.png",           "Admin — Evaluation Dashboard (90%+)",  ACCENT_AMBER),
    ]

    for k, (img_path, caption, cap_color) in enumerate(screenshots):
        col = k % 2
        row = k // 2
        sx = right_x + col * (img_w + Inches(0.12))
        sy = Inches(1.15) + row * (img_h + Inches(0.35))

        # Shadow card behind image
        shadow = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, sx - Inches(0.04), sy - Inches(0.04), img_w + Inches(0.08), img_h + Inches(0.08))
        shadow.fill.solid()
        shadow.fill.fore_color.rgb = CARD_BG
        shadow.line.color.rgb = CARD_BORDER
        shadow.line.width = Pt(1)

        # Image
        slide.shapes.add_picture(img_path, sx, sy, img_w, img_h)

        # Caption label below
        cap_tb = slide.shapes.add_textbox(sx, sy + img_h + Inches(0.02), img_w, Inches(0.2))
        cap_tf = cap_tb.text_frame
        cap_tf.word_wrap = True
        cap_tf.margin_left = cap_tf.margin_top = cap_tf.margin_right = cap_tf.margin_bottom = 0
        cp = cap_tf.paragraphs[0]
        cp.alignment = PP_ALIGN.CENTER
        cp.text = caption
        cp.font.size = Pt(7)
        cp.font.bold = True
        cp.font.color.rgb = cap_color
        cp.font.name = "Segoe UI"

    # ═══════════════════════════════════════════
    # 6. FOOTER
    # ═══════════════════════════════════════════
    footer = slide.shapes.add_textbox(Inches(0.6), Inches(6.65), Inches(12.133), Inches(0.5))
    ftf = footer.text_frame
    ftf.word_wrap = True
    ftf.margin_left = ftf.margin_top = ftf.margin_right = ftf.margin_bottom = 0
    fp = ftf.paragraphs[0]
    fp.text = "Stack: React 19 (Vite) │ FastAPI (Python 3.11) │ PostgreSQL + SQLAlchemy │ Groq LLM (JSON Mode) │ Scikit-Learn TF-IDF │ PyJWT │ Hindsight Memory Agent (Vectorize.io) │ 40/40 Tests"
    fp.font.size = Pt(8)
    fp.font.bold = True
    fp.font.color.rgb = TEXT_MUTED
    fp.font.name = "Segoe UI"

    out = "hindsight_architecture_workflow_one_pager.pptx"
    prs.save(out)
    prs.save(f"docs/{out}")
    print(f"Generated {out} and docs/{out}")

if __name__ == "__main__":
    create_impressive_slide()
