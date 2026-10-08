import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_one_pager():
    prs = Presentation()
    # 16:9 widescreen
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6] # Blank
    slide = prs.slides.add_slide(blank_layout)

    # Palette
    BG_DARK = RGBColor(15, 23, 42)        # Slate 900
    CARD_BG = RGBColor(30, 41, 59)        # Slate 800
    CARD_BORDER = RGBColor(51, 65, 85)    # Slate 700
    ACCENT_CYAN = RGBColor(56, 189, 248)  # Sky 400
    ACCENT_BLUE = RGBColor(14, 165, 233)  # Sky 500
    ACCENT_GREEN = RGBColor(52, 211, 153) # Emerald 400
    ACCENT_PURPLE = RGBColor(192, 132, 252) # Purple 400
    TEXT_WHITE = RGBColor(248, 250, 252)  # Slate 50
    TEXT_MUTED = RGBColor(148, 163, 184)  # Slate 400
    TEXT_BODY = RGBColor(203, 213, 225)   # Slate 300

    # 1. Background Fill
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG_DARK
    bg.line.color.rgb = BG_DARK

    # 2. Header Area
    # Header container
    header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.733), Inches(1.1))
    tf = header_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

    # Project Title
    p1 = tf.paragraphs[0]
    p1.text = "IT AMS Ticket Classification & Grounded Resolution"
    p1.font.size = Pt(24)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_WHITE
    p1.font.name = "Segoe UI"

    # Subtitle / Hackathon badge
    p2 = tf.add_paragraph()
    p2.text = "TCS-SASTRA Academy Connect Hackathon | Hybrid Multi-Signal RAG + Human-in-the-Loop Active Learning"
    p2.font.size = Pt(11)
    p2.font.color.rgb = ACCENT_CYAN
    p2.font.name = "Segoe UI"
    p2.space_before = Pt(4)

    # 3. Four Strategic Pillars (Columns)
    cols = 4
    col_width = Inches(2.78)
    gap = Inches(0.2)
    left_margin = Inches(0.8)
    top_pos = Inches(1.6)
    card_height = Inches(4.7)

    pillars = [
        {
            "tag": "PROBLEM & CONTEXT",
            "tag_color": ACCENT_PURPLE,
            "title": "IT AMS Support Friction",
            "points": [
                ("High Ticket Volume", "Support desks overwhelmed by repetitive, manual classification across enterprise applications."),
                ("Slow MTTR", "Users face delayed resolution while tickets bounce between L1 support and app teams."),
                ("Hallucination Risk", "Generic generative AI models fabricate unverified steps that cause system downtime."),
                ("Stale Knowledge", "Solutions verified by analysts are rarely captured back into the central knowledge base.")
            ]
        },
        {
            "tag": "INNOVATION & ENGINE",
            "tag_color": ACCENT_CYAN,
            "title": "Hybrid Multi-Signal RAG",
            "points": [
                ("Weighted Hybrid Scoring", "Combines TF-IDF (35%) + Keyword Overlap (25%) + Error Code (15%) + Category (15%) + App (10%)."),
                ("Deterministic Threshold", "Auto-resolves only when confidence score R ≥ 0.35; otherwise routes safely to analysts."),
                ("Strict Citation Lineage", "Every step must cite source articles (e.g. KB-001 §Steps); unverified claims are dropped."),
                ("Contradiction Defense", "Detects conflicting instructions between retrieved articles and alerts analysts.")
            ]
        },
        {
            "tag": "WORKFLOW & FEATURES",
            "tag_color": ACCENT_BLUE,
            "title": "Human-in-the-Loop Loop",
            "points": [
                ("Clarifying Question Loop", "Analysts ask targeted follow-up questions; user replies automatically re-run the pipeline."),
                ("Explainable Heatmap", "Interactive score breakdown across all 5 dimensions for transparent analyst decisions."),
                ("Active Learning Loop", "Approved analyst responses convert to new KB articles with instant re-indexing."),
                ("Proactive Spike Alerts", "Triggers alerts when 6+ similar tickets arrive within 30 mins to identify outages.")
            ]
        },
        {
            "tag": "RESULTS & ARCHITECTURE",
            "tag_color": ACCENT_GREEN,
            "title": "Proven Accuracy & Stack",
            "points": [
                ("Top-3 Hit Rate: 100%", "Perfect retrieval on unseen test tickets with zero false auto-resolutions."),
                ("Category Accuracy: 90%", "High-precision routing to designated application support teams."),
                ("Modular Monolith", "FastAPI + PostgreSQL + React 19 + Groq LLM (gpt-oss-120b) + Scikit-Learn."),
                ("Enterprise RBAC", "Role-based views (User / Analyst / Admin) with sanitized, leak-proof schemas.")
            ]
        }
    ]

    for i, p in enumerate(pillars):
        x = left_margin + i * (col_width + gap)

        # Card shape
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, top_pos, col_width, card_height)
        card.fill.solid()
        card.fill.fore_color.rgb = CARD_BG
        card.line.color.rgb = CARD_BORDER
        card.line.width = Pt(1)

        # Card content
        tb = slide.shapes.add_textbox(x + Inches(0.15), top_pos + Inches(0.15), col_width - Inches(0.3), card_height - Inches(0.3))
        ctf = tb.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_top = ctf.margin_right = ctf.margin_bottom = 0

        # Tag
        tp = ctf.paragraphs[0]
        tp.text = p["tag"]
        tp.font.size = Pt(8.5)
        tp.font.bold = True
        tp.font.color.rgb = p["tag_color"]
        tp.font.name = "Segoe UI"

        # Card Title
        tit_p = ctf.add_paragraph()
        tit_p.text = p["title"]
        tit_p.font.size = Pt(13)
        tit_p.font.bold = True
        tit_p.font.color.rgb = TEXT_WHITE
        tit_p.font.name = "Segoe UI"
        tit_p.space_before = Pt(3)
        tit_p.space_after = Pt(8)

        # Points
        for bold_prefix, desc in p["points"]:
            pp = ctf.add_paragraph()
            pp.space_before = Pt(5)
            pp.space_after = Pt(3)

            run1 = pp.add_run()
            run1.text = "• " + bold_prefix + ": "
            run1.font.bold = True
            run1.font.size = Pt(9)
            run1.font.color.rgb = TEXT_WHITE
            run1.font.name = "Segoe UI"

            run2 = pp.add_run()
            run2.text = desc
            run2.font.bold = False
            run2.font.size = Pt(8.5)
            run2.font.color.rgb = TEXT_BODY
            run2.font.name = "Segoe UI"

    # 4. Footer Bar
    footer_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.5), Inches(11.733), Inches(0.6))
    ftf = footer_box.text_frame
    ftf.word_wrap = True
    ftf.margin_left = ftf.margin_top = ftf.margin_right = ftf.margin_bottom = 0

    fp = ftf.paragraphs[0]
    fp.text = "Stack: React 19 (Vite) | FastAPI (Python 3.11) | PostgreSQL + SQLAlchemy | Groq LLM (JSON Mode) | Scikit-Learn TF-IDF | PyJWT | 40/40 Unit Tests Passing"
    fp.font.size = Pt(9.5)
    fp.font.bold = True
    fp.font.color.rgb = TEXT_MUTED
    fp.font.name = "Segoe UI"

    out_path = "docs/project_one_slide_summary.pptx"
    prs.save(out_path)
    prs.save("project_one_slide_summary.pptx")
    print(f"Saved to {out_path} and project_one_slide_summary.pptx")

if __name__ == "__main__":
    create_one_pager()
