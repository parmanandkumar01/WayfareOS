"""Dark glass theme with white report sheet and zero decorative symbols."""

APP_CSS: str = """
<style>
/* ======================== Page Background & Typography ======================== */
.stApp {
    background:
        radial-gradient(circle at 12% 10%, rgba(37, 99, 235, 0.24), transparent 34%),
        radial-gradient(circle at 88% 18%, rgba(147, 51, 234, 0.22), transparent 30%),
        radial-gradient(circle at 38% 88%, rgba(20, 184, 166, 0.16), transparent 32%),
        linear-gradient(135deg, #07111f 0%, #0f172a 48%, #111827 100%);
    color: #f8fafc;
    font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    max-width: 1120px;
    padding-top: 2.2rem;
    padding-bottom: 2.6rem;
}

/* ======================== Dark Sidebar ======================== */
[data-testid="stSidebar"] {
    background: #0b1426;
    border-right: 1px solid rgba(148, 163, 184, 0.2);
}

[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] strong {
    color: #e2e8f0;
}

[data-testid="stSidebar"] code {
    color: #93c5fd;
    background: rgba(30, 41, 59, 0.85);
}

[data-testid="stSidebar"] button {
    background: rgba(30, 41, 59, 0.85) !important;
    border: 1px solid rgba(148, 163, 184, 0.3) !important;
    color: #f1f5f9 !important;
    border-radius: 10px !important;
}

[data-testid="stSidebar"] button:hover {
    background: rgba(59, 130, 246, 0.25) !important;
    border-color: rgba(96, 165, 250, 0.6) !important;
}

/* ======================== Masthead / Hero ======================== */
.wf-masthead {
    text-align: center;
    margin: 0 auto 2rem auto;
}

.wf-wordmark {
    display: inline-flex;
    align-items: center;
    padding: 8px 18px;
    border-radius: 999px;
    border: 1px solid rgba(148, 163, 184, 0.35);
    background: rgba(15, 23, 42, 0.72);
    backdrop-filter: blur(16px);
    color: #c4b5fd;
    font-size: 0.86rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 18px;
}

.wf-masthead h1 {
    font-size: clamp(2.2rem, 5.2vw, 4.2rem);
    line-height: 1.05;
    letter-spacing: -0.04em;
    font-weight: 800;
    margin: 0 0 14px 0;
    background: linear-gradient(135deg, #ffffff 0%, #93c5fd 52%, #c084fc 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.wf-masthead p {
    max-width: 720px;
    margin: 0 auto;
    color: #cbd5e1;
    font-size: 1.04rem;
    line-height: 1.65;
}

/* ======================== Glass Cards ======================== */
.st-key-planner_card,
.st-key-result_section {
    background: rgba(15, 23, 42, 0.76);
    border: 1px solid rgba(148, 163, 184, 0.26);
    box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
    backdrop-filter: blur(20px);
    border-radius: 26px;
    padding: 26px 28px;
    margin-bottom: 24px;
}

.wf-card-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 16px;
}

.wf-card-header h2 {
    margin: 0 0 6px 0;
    font-size: 1.4rem;
    font-weight: 700;
    color: #f8fafc;
}

.wf-card-header p {
    margin: 0;
    color: #94a3b8;
    font-size: 0.95rem;
    line-height: 1.5;
}

.wf-mode-label {
    display: inline-flex;
    align-items: center;
    padding: 7px 14px;
    border-radius: 999px;
    background: rgba(34, 197, 94, 0.12);
    border: 1px solid rgba(34, 197, 94, 0.28);
    color: #86efac;
    font-weight: 700;
    font-size: 0.84rem;
    white-space: nowrap;
}

/* ======================== Inputs & Buttons ======================== */
.st-key-planner_card textarea {
    background: rgba(2, 6, 23, 0.68) !important;
    border: 1px solid rgba(148, 163, 184, 0.26) !important;
    border-radius: 20px !important;
    color: #f8fafc !important;
    padding: 16px 18px !important;
    font-size: 0.98rem !important;
    line-height: 1.6 !important;
}

.st-key-planner_card textarea:focus {
    border-color: rgba(96, 165, 250, 0.85) !important;
    box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.18) !important;
}

.st-key-planner_card textarea::placeholder {
    color: #64748b !important;
}

.st-key-send_btn button {
    min-height: 118px;
    border: none !important;
    border-radius: 20px !important;
    background: linear-gradient(135deg, #2563eb, #7c3aed) !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    font-size: 0.98rem !important;
    box-shadow: 0 18px 36px rgba(37, 99, 235, 0.35) !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.st-key-send_btn button:hover {
    transform: translateY(-2px);
    box-shadow: 0 22px 46px rgba(124, 58, 237, 0.42) !important;
}

.st-key-quick_prompts_row button {
    background: rgba(30, 41, 59, 0.72) !important;
    border: 1px solid rgba(148, 163, 184, 0.25) !important;
    border-radius: 999px !important;
    color: #dbeafe !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
    padding: 0.45rem 0.9rem !important;
}

.st-key-quick_prompts_row button:hover {
    background: rgba(59, 130, 246, 0.24) !important;
    border-color: rgba(96, 165, 250, 0.55) !important;
}

.st-key-download_md_btn button {
    background: linear-gradient(135deg, #16a34a, #22c55e) !important;
    border: none !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    box-shadow: 0 12px 28px rgba(34, 197, 94, 0.25) !important;
}

/* ======================== V3 Execution Plan & HITL Cards ======================== */
.st-key-execution_plan_card,
.st-key-approval_card {
    background: rgba(15, 23, 42, 0.76);
    border: 1px solid rgba(148, 163, 184, 0.26);
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
    backdrop-filter: blur(18px);
    border-radius: 24px;
    padding: 22px 26px;
    margin-bottom: 22px;
}

.st-key-approval_card {
    border-color: rgba(96, 165, 250, 0.42);
}

.wf-guardrail-pass {
    display: inline-flex;
    align-items: center;
    padding: 6px 13px;
    border-radius: 999px;
    background: rgba(34, 197, 94, 0.14);
    border: 1px solid rgba(34, 197, 94, 0.32);
    color: #86efac;
    font-size: 0.83rem;
    font-weight: 700;
    white-space: nowrap;
}

.wf-guardrail-block {
    display: inline-flex;
    align-items: center;
    padding: 6px 13px;
    border-radius: 999px;
    background: rgba(239, 68, 68, 0.15);
    border: 1px solid rgba(239, 68, 68, 0.38);
    color: #fca5a5;
    font-size: 0.83rem;
    font-weight: 700;
    white-space: nowrap;
}

.wf-agent-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 10px;
}

.wf-chip {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.18);
    border: 1px solid rgba(96, 165, 250, 0.38);
    color: #dbeafe;
    font-size: 0.84rem;
    font-weight: 600;
}

.wf-meta-line {
    color: #94a3b8;
    font-size: 0.9rem;
    margin-top: 10px;
    line-height: 1.5;
}

.st-key-approval_card textarea {
    background: rgba(2, 6, 23, 0.68) !important;
    border: 1px solid rgba(148, 163, 184, 0.28) !important;
    border-radius: 16px !important;
    color: #f8fafc !important;
    padding: 14px 16px !important;
}

.st-key-approve_btn button {
    background: linear-gradient(135deg, #16a34a, #22c55e) !important;
    border: none !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-weight: 700 !important;
}

.st-key-revise_btn button {
    background: rgba(30, 41, 59, 0.85) !important;
    border: 1px solid rgba(148, 163, 184, 0.35) !important;
    border-radius: 12px !important;
    color: #e2e8f0 !important;
    font-weight: 600 !important;
}

.st-key-revise_btn button:hover {
    background: rgba(59, 130, 246, 0.22) !important;
    border-color: rgba(96, 165, 250, 0.55) !important;
}

/* ======================== Tabs & White Brochure Sheet ======================== */
.st-key-result_section button[data-baseweb="tab"] {
    color: #cbd5e1;
    font-weight: 500;
}

.st-key-result_section button[data-baseweb="tab"][aria-selected="true"] {
    color: #93c5fd;
    font-weight: 600;
}

.st-key-result_section [data-testid="stMarkdownContainer"],
.st-key-result_section [data-testid="stMarkdownContainer"] p,
.st-key-result_section [data-testid="stMarkdownContainer"] li {
    color: #e2e8f0;
}

.st-key-pdf_sheet {
    background: #ffffff;
    color: #1f2937;
    border-radius: 22px;
    padding: 30px 34px;
    margin-top: 10px;
    box-shadow: 0 12px 32px rgba(2, 6, 23, 0.24);
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"],
.st-key-pdf_sheet [data-testid="stMarkdownContainer"] p,
.st-key-pdf_sheet [data-testid="stMarkdownContainer"] li {
    color: #374151 !important;
    line-height: 1.72;
    font-size: 0.98rem;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] h1 {
    color: #0f172a !important;
    font-size: 1.85rem !important;
    font-weight: 800 !important;
    border-bottom: 3px solid #2563eb;
    padding-bottom: 10px;
    margin: 0 0 18px 0 !important;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] h2 {
    color: #0f172a !important;
    font-size: 1.3rem !important;
    font-weight: 700 !important;
    background: #eff6ff;
    border-left: 5px solid #2563eb;
    border-radius: 10px;
    padding: 10px 14px;
    margin: 26px 0 12px 0 !important;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] h3 {
    color: #1d4ed8 !important;
    font-size: 1.06rem !important;
    font-weight: 700 !important;
    margin: 20px 0 8px 0 !important;
    padding-bottom: 4px;
    border-bottom: 1px solid #e5e7eb;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] ul,
.st-key-pdf_sheet [data-testid="stMarkdownContainer"] ol {
    margin: 6px 0 14px 20px !important;
    padding-left: 4px !important;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] li {
    margin-bottom: 6px !important;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] strong {
    color: #0f172a !important;
    font-weight: 700 !important;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] a {
    color: #2563eb !important;
    text-decoration: underline;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] hr {
    border: none;
    border-top: 1px solid #e5e7eb;
    margin: 22px 0;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] table {
    width: 100%;
    border-collapse: collapse;
    margin: 14px 0 18px 0;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] th,
.st-key-pdf_sheet [data-testid="stMarkdownContainer"] td {
    border: 1px solid #e5e7eb;
    padding: 10px 12px;
    text-align: left;
    color: #374151 !important;
    font-size: 0.94rem;
}

.st-key-pdf_sheet [data-testid="stMarkdownContainer"] th {
    background: #eff6ff;
    color: #0f172a !important;
    font-weight: 700;
}

/* ======================== Footer & Mobile ======================== */
.wf-footer {
    text-align: center;
    color: #64748b;
    font-size: 0.9rem;
    padding: 16px 8px 8px;
}

@media (max-width: 760px) {
    .st-key-send_btn button {
        min-height: 54px;
    }

    .st-key-planner_card,
    .st-key-result_section,
    .st-key-pdf_sheet {
        padding: 18px;
        border-radius: 20px;
    }

    .wf-card-header {
        flex-direction: column;
    }
}
</style>
"""
