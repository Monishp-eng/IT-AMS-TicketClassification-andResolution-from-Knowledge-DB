import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_workflow_slide():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    # Color Palette
    BG_DARK = RGBColor(15, 23, 42)          # Slate 900
    CARD_BG = RGBColor(30, 41, 59)          # Slate 800
    CARD_BORDER = RGBColor(51, 65, 85)      # Slate 700
    ACCENT_CYAN = RGBColor(56, 189, 248)    # Sky 400
    ACCENT_BLUE = RGBColor(14, 165, 233)    # Sky 500
    ACCENT_GREEN = RGBColor(52, 211, 153)   # Emerald 400
    ACCENT_AMBER = RGBColor(251, 191, 36)   # Amber 400
    ACCENT_PURPLE = RGBColor(192, 132, 252) # Purple 400
    TEXT_WHITE = RGBColor(248, 250, 252)    # Slate 50
    TEXT_MUTED = RGBColor(148, 163, 184)    # Slate 400
    TEXT_BODY = RGBColor(203, 213, 225)     # Slate 300

    # 1. Background Fill
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG_DARK
    bg.line.color.rgb = BG_DARK

    # 2. Header Box
    header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(1.1))
    tf = header_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

    p1 = tf.paragraphs[0]
    p1.text = "End-to-End IT AMS Ticket Resolution Workflow"
    p1.font.size = Pt(24)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_WHITE
    p1.font.name = "Segoe UI"

    p2 = tf.add_paragraph()
    p2.text = "Ingestion → Hybrid RAG Scoring → Grounded Decision → Analyst Human-in-the-Loop → Continuous Learning"
    p2.font.size = Pt(11)
    p2.font.color.rgb = ACCENT_CYAN
    p2.font.name = "Segoe UI"
    p2.space_before = Pt(4)

    # 3. 5 Columns Workflow Stages
    cols = 5
    col_width = Inches(2.18)
    gap = Inches(0.2)
    left_margin = Inches(0.8)
    top_pos = Inches(1.6)
    card_height = Inches(4.7)

    stages = [
        {
            "step": "STEP 01",
            "tag": "INGESTION & ENRICHMENT",
            "tag_color": ACCENT_PURPLE,
            "title": "Intake & Clean",
            "points": [
                ("User Input", "User raises issue in natural language via web UI."),
                ("Normalization", "Text cleaning, casing normalization, and application matching."),
                ("Regex Extraction", "Detects explicit error codes (e.g., AUTH-401, DB-003)."),
                ("Missing-Info Scan", "Flags missing details (timestamp, application, exact error).")
            ]
        },
        {
            "step": "STEP 02",
            "tag": "AI & HYBRID RETRIEVAL",
            "tag_color": ACCENT_CYAN,
            "title": "Classify & Score",
            "points": [
                ("Groq LLM #1", "Maps ticket to category, subcategory, team, and confidence."),
                ("Multi-Factor RAG", "Combines 5 signals: TF-IDF (35%), Keywords (25%), Error Code (15%), Category (15%), App (10%)."),
                ("Top-3 Candidates", "Picks highest-ranking KB articles from knowledge repository."),
                ("Zero Vector DB", "In-memory Scikit-learn TF-IDF + metadata for instant updates.")
            ]
        },
        {
            "step": "STEP 03",
            "tag": "GROUNDED DECISION GATE",
            "tag_color": ACCENT_AMBER,
            "title": "Evaluate & Guard",
            "points": [
                ("Threshold Check", "Is Top Score R ≥ 0.35? Yes → Path A, No → Path B."),
                ("Groq LLM #2", "Generates grounded steps using ONLY top-3 articles."),
                ("Strict Citation", "Every step must cite source KB-xxx §Section; invalid steps purged."),
                ("Contradiction Check", "Flags conflicting instructions between retrieved sources.")
            ]
        },
        {
            "step": "STEP 04",
            "tag": "DUAL RESOLUTION PATHS",
            "tag_color": ACCENT_GREEN,
            "title": "Auto vs Analyst",
            "points": [
                ("Path A: Auto-Resolve", "Status RESOLVED_AUTO. User sees clean steps + article title."),
                ("Path B: Review Queue", "Status UNDER_EVALUATION. Routed directly to analyst queue."),
                ("Evidence Heatmap", "Analyst inspects all 5 score bars and matched keywords."),
                ("Role Separation", "Users never see internal confidence scores, drafts, or KB IDs.")
            ]
        },
        {
            "step": "STEP 05",
            "tag": "FEEDBACK & CONTINUOUS LOOP",
            "tag_color": ACCENT_BLUE,
            "title": "Learn & Protect",
            "points": [
                ("Clarifying Question", "Analyst asks 1 question (AWAITING_USER); user reply re-runs RAG."),
                ("Approve & Resolve", "Analyst approves resolution → status RESOLVED_ANALYST."),
                ("Active Learning", "'Save as KB Article' inserts reply & rebuilds index instantly."),
                ("Spike Detection", "≥ 6 same-type tickets in 30 mins triggers immediate Admin alert.")
            ]
        }
    ]

    for i, s in enumerate(stages):
        x = left_margin + i * (col_width + gap)

        # Card shape
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, top_pos, col_width, card_height)
        card.fill.solid()
        card.fill.fore_color.rgb = CARD_BG
        card.line.color.rgb = CARD_BORDER
        card.line.width = Pt(1)

        # Text container
        tb = slide.shapes.add_textbox(x + Inches(0.12), top_pos + Inches(0.15), col_width - Inches(0.24), card_height - Inches(0.3))
        ctf = tb.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_top = ctf.margin_right = ctf.margin_bottom = 0

        # Step + Tag
        tp = ctf.paragraphs[0]
        tp.text = f"{s['step']} • {s['tag']}"
        tp.font.size = Pt(8)
        tp.font.bold = True
        tp.font.color.rgb = s['tag_color']
        tp.font.name = "Segoe UI"

        # Title
        tit_p = ctf.add_paragraph()
        tit_p.text = s['title']
        tit_p.font.size = Pt(13)
        tit_p.font.bold = True
        tit_p.font.color.rgb = TEXT_WHITE
        tit_p.font.name = "Segoe UI"
        tit_p.space_before = Pt(3)
        tit_p.space_after = Pt(8)

        # Bullet points
        for bold_prefix, desc in s["points"]:
            pp = ctf.add_paragraph()
            pp.space_before = Pt(5)
            pp.space_after = Pt(2)

            run1 = pp.add_run()
            run1.text = "• " + bold_prefix + ": "
            run1.font.bold = True
            run1.font.size = Pt(8.5)
            run1.font.color.rgb = TEXT_WHITE
            run1.font.name = "Segoe UI"

            run2 = pp.add_run()
            run2.text = desc
            run2.font.bold = False
            run2.font.size = Pt(8)
            run2.font.color.rgb = TEXT_BODY
            run2.font.name = "Segoe UI"

    # 4. Footer Bar
    footer_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.5), Inches(11.733), Inches(0.6))
    ftf = footer_box.text_frame
    ftf.word_wrap = True
    ftf.margin_left = ftf.margin_top = ftf.margin_right = ftf.margin_bottom = 0

    fp = ftf.paragraphs[0]
    fp.text = "Key Operational Invariants: 1) Deterministic Threshold (0.35)  2) Strict Source Citations Only  3) Clarifying Question Loop  4) Continuous KB Self-Enrichment  5) Automatic Outage Spike Alerting"
    fp.font.size = Pt(9.5)
    fp.font.bold = True
    fp.font.color.rgb = TEXT_MUTED
    fp.font.name = "Segoe UI"

    out_path = "docs/project_workflow_one_pager.pptx"
    prs.save(out_path)
    prs.save("project_workflow_one_pager.pptx")
    print(f"Saved to {out_path} and project_workflow_one_pager.pptx")

if __name__ == "__main__":
    create_workflow_slide()
