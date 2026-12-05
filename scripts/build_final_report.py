from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path("docs/Idea_Validator_Final_Report_Draft.docx")
NAVY = "17365D"
PALE = "EAF1F8"
LIGHT = "D9D9D9"


def set_cell_shading(cell, fill: str) -> None:
    props = cell._tc.get_or_add_tcPr()
    shading = props.find(qn("w:shd")) or OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    props.append(shading)


def set_cell_margins(cell, top=110, start=110, bottom=110, end=110) -> None:
    props = cell._tc.get_or_add_tcPr()
    margins = props.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        props.append(margins)
    for name, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        element = margins.find(qn(f"w:{name}")) or OxmlElement(f"w:{name}")
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")
        margins.append(element)


def set_table_borders(table) -> None:
    props = table._tbl.tblPr
    borders = props.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        props.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = OxmlElement(f"w:{edge}")
        tag.set(qn("w:val"), "single")
        tag.set(qn("w:sz"), "4")
        tag.set(qn("w:color"), LIGHT)
        borders.append(tag)


def add_table(doc, headers: list[str], rows: list[list[str]], widths: list[float] | None = None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    header = table.rows[0]
    header._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for index, value in enumerate(headers):
        cell = header.cells[index]
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        run = cell.paragraphs[0].add_run(value)
        run.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        if widths:
            cell.width = Inches(widths[index])
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            cell = cells[index]
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if row_index % 2:
                set_cell_shading(cell, PALE)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.add_run(str(value))
            if widths:
                cell.width = Inches(widths[index])
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_heading(doc, text: str, level: int = 1):
    heading = doc.add_heading(text, level=level)
    heading.paragraph_format.keep_with_next = True
    return heading


def add_body(doc, text: str, *, bold_lead: str | None = None) -> None:
    paragraph = doc.add_paragraph()
    if bold_lead:
        paragraph.add_run(bold_lead).bold = True
    paragraph.add_run(text)


def add_bullets(doc, values: list[str]) -> None:
    for value in values:
        paragraph = doc.add_paragraph(value, style="List Bullet")
        paragraph.paragraph_format.space_after = Pt(4)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, end))


doc = Document()
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11)
section.top_margin = Inches(0.75)
section.bottom_margin = Inches(0.7)
section.left_margin = Inches(0.78)
section.right_margin = Inches(0.78)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Aptos"
normal.font.size = Pt(10.5)
normal.font.color.rgb = RGBColor(25, 25, 25)
normal.paragraph_format.space_after = Pt(7)
normal.paragraph_format.line_spacing = 1.08
for style_name, size in (("Title", 27), ("Heading 1", 17), ("Heading 2", 13)):
    style = styles[style_name]
    style.font.name = "Aptos Display"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.font.bold = style_name != "Title"
    style.paragraph_format.space_before = Pt(14 if style_name != "Title" else 0)
    style.paragraph_format.space_after = Pt(7)
title_properties = styles["Title"].element.get_or_add_pPr()
title_border = title_properties.find(qn("w:pBdr"))
if title_border is not None:
    title_properties.remove(title_border)
for sec in doc.sections:
    add_page_number(sec.footer.paragraphs[0])

title = doc.add_paragraph(style="Title")
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_before = Pt(95)
title.add_run("Idea Generator with Go No Go")
subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.paragraph_format.space_before = Pt(12)
run = subtitle.add_run("Final Project Report Draft")
run.bold = True
run.font.size = Pt(16)
course = doc.add_paragraph()
course.alignment = WD_ALIGN_PARAGRAPH.CENTER
course.paragraph_format.space_before = Pt(36)
course.add_run("CS4032 Software Construction and Development\n")
course.add_run("National University of Computer and Emerging Sciences\n")
course.add_run("December 2026")
status = doc.add_paragraph()
status.alignment = WD_ALIGN_PARAGRAPH.CENTER
status.paragraph_format.space_before = Pt(60)
status.add_run(
    "Implementation complete for the local platform foundation. Human evaluation, model training, multi-source corpus completion and final cluster evidence remain submission gates."
)
doc.add_page_break()

add_heading(doc, "Executive Summary")
add_body(doc, "Idea Validator is an evidence-backed multi-agent system that helps a student discover project ideas and validate an existing idea against personal constraints. Models and deterministic fallbacks produce six evidence-linked scores, while the M11 Verdict Engine alone produces GO, PIVOT, NO-GO or INSUFFICIENT EVIDENCE. The implementation includes the user interface, controlled public-data access, RAG, bounded agent workflows, deterministic decisions, AgenticOps and Kubernetes deployment resources.")
add_body(doc, "The platform foundation is implemented and covered by automated tests. The project is not yet submission-complete because the required three-source corpus, human labels, trained QLoRA adapter and final Kubernetes demonstration depend on team work or external infrastructure. These items are reported as limits rather than replaced with synthetic evidence.")
add_table(
    doc,
    ["Area", "Current evidence", "Status"],
    [
        ["Automated tests", "Project-wide service, workflow and data-pipeline tests", "Implemented"],
        ["Knowledge Base", "217 Hacker News cards and stable evidence chunks", "Partial"],
        ["Scorer data", "300 unsigned examples and balanced 60-item review queue", "Review pending"],
        ["Fine-tuned model", "QLoRA training, serving and evaluation code", "Training pending"],
        ["Platform", "Compose and rendered Kubernetes resources", "Cluster proof pending"],
    ],
    [1.45, 3.95, 1.45],
)

add_heading(doc, "Architecture and Modules")
add_body(doc, "The browser enters through M1. Discover requests pass to M3, which queries M7 and M6, generates candidates, runs a bounded Skeptic and M12 Critic debate, and sends survivors to the four M9 validation agents. M9 retrieves evidence from M6, calls M10 for six scores and sends valid results to M11. M13 receives best-effort traces without becoming a workflow dependency.")
add_table(
    doc,
    ["Flow", "Responsibility"],
    [
        ["Browser to M1", "Authentication, profiles, validation, discovery, history and comparison"],
        ["M1 to M3", "Budgeted Discover state machine and approval pauses"],
        ["M3 to M6 and M7", "Evidence retrieval, niche trends and gaps"],
        ["M3 to M12", "Evidence and injection checks for objections"],
        ["M3 to M9 to M10", "Parallel evidence-backed dimension scoring"],
        ["M9 to M11", "Deterministic gates, weighted score, stability and what-if"],
        ["Services to M13", "Traces, metrics, alerts, evaluations and encrypted replay artifacts"],
    ],
    [2.0, 4.85],
)
add_body(doc, "Closely related agent roles are grouped where they share runtime concerns, while the gateway, Tool Layer, Knowledge Base, analyst, orchestrator, validators, scorer, verdict engine, Critic and AgenticOps remain independent deployable services.")

add_heading(doc, "Verdict Design")
add_body(doc, "M11 is plain deterministic code. It checks evidence, feasibility, risk and duplicate gates before profile-specific weighting. It calculates confidence, applies the configured GO and NO-GO thresholds, checks dimension floors and runs sensitivity variations. Identical inputs return identical outputs.")
add_table(
    doc,
    ["Gate or rule", "Current behaviour"],
    [
        ["Evidence", "Fewer than three sources or two platforms gives INSUFFICIENT EVIDENCE"],
        ["Feasibility", "Estimated effort above profile capacity gives NO-GO"],
        ["Risk", "Named legal or safety blocker gives NO-GO"],
        ["Duplicate", "Same-user clone gives NO-GO unless differentiation is sufficient"],
        ["Thresholds", "Starting values are GO 70, NO-GO 50 and floor 1.5"],
        ["Confidence", "Low overall confidence causes abstention"],
        ["Sensitivity", "Weight and weakest-score variations mark unstable outcomes BORDERLINE"],
    ],
    [1.65, 5.2],
)
add_body(doc, "", bold_lead="Required final evidence. ")
doc.paragraphs[-1].add_run("The team must add the independent human-labelled verdict-set size, before and after confusion matrices, final tuned values and one worked case. The evaluation harness is implemented but refuses to run without checked labels.")

add_heading(doc, "Knowledge Base and Retrieval")
add_body(doc, "The Tool Layer is the only service designed to access public sources. It enforces HTTPS domain allow-lists, robots checks, per-domain rates, response-size limits, caching and instruction-injection sanitisation. Scouts convert official API responses into IdeaCards. M6 deduplicates cards, infers a controlled niche when source metadata is absent, creates stable overlapping chunks and combines keyword and vector similarity.")
add_table(
    doc,
    ["Measure", "Current result", "Final requirement"],
    [
        ["Cards", "217", "At least 1,500"],
        ["Sources", "1 Hacker News source", "At least 3 official sources"],
        ["Retrieval queries", "20", "At least 20 hand-written queries"],
        ["Niche hit-rate at 5", "0.25", "Replace result after complete corpus"],
        ["Mean reciprocal rank", "0.1292", "Report final measured value"],
    ],
    [2.05, 2.15, 2.65],
)
add_body(doc, "Across the same 20 queries, the current retrieval result passes the earlier 67-card baseline of 0.05 hit-rate at five and 0.025 mean reciprocal rank. It is still an interim single-source result, not a final quality claim, and must be replaced after the required corpus is collected.")

add_heading(doc, "Fine Tuning")
add_body(doc, "The dataset pipeline generated 300 unsigned examples from 50 ideas across all six scoring dimensions. A balanced review queue contains 60 examples, ten per dimension. Generated labels remain marked unreviewed. The readiness gate also requires score levels zero through five and prevents idea leakage between train and test.")
add_table(
    doc,
    ["Requirement", "Current state"],
    [
        ["At least 300 examples", "300 generated drafts"],
        ["At least 60 checked by hand", "0 checked; 60-item queue prepared"],
        ["All six dimensions", "Covered, ten queued reviews per dimension"],
        ["All score levels", "Drafts currently cover rounded 2, 4 and 5 only"],
        ["Idea-level split", "Implemented and tested"],
        ["QLoRA training and service", "Implemented; no trained adapter claimed"],
    ],
    [2.65, 4.2],
)
add_body(doc, "The final report must add GPU settings, validation loss, comparison metrics for base, fine-tuned and hosted models, cost and latency, and one reviewed case where fine-tuning did not help.")

add_heading(doc, "AgenticOps")
add_body(doc, "M13 stores idempotent trace batches and summarises cost, latency, retries, cache hits, approvals and errors. It exposes Prometheus metrics, threshold alerts and a browser dashboard. Prompt versions and evaluation identifiers are immutable. Sensitive replay inputs are stored separately as authenticated encrypted artifacts.")
add_bullets(
    doc,
    [
        "Trace publishing uses short timeouts and cannot fail the product workflow.",
        "Resumed workflow attempts receive collision-free global step numbers.",
        "Controlled replay requires an exact workflow-version match.",
        "Replay reports functional drift separately from operational changes such as cache use and cost.",
        "The drift job reports corpus coverage, source count, freshness and verdict-distribution changes.",
    ],
)

platform_heading = add_heading(doc, "Platform")
platform_heading.paragraph_format.page_break_before = True
add_body(doc, "Docker Compose defines local development. Kubernetes resources include eleven stateless deployments, PostgreSQL and Redis StatefulSets with persistent volumes, three scout CronJobs, an evaluation Job, an ingress, API autoscaling, probes, requests, limits and default-deny egress. Only M5 receives internet egress in the namespace policy.")
add_table(
    doc,
    ["Control", "Implemented evidence", "Final demonstration"],
    [
        ["Storage", "PostgreSQL 5 GiB and Redis 1 GiB PVC templates", "Show persistence after restart"],
        ["Availability", "Probes and rolling API deployment", "Capture rollout and rollback"],
        ["Scaling", "API HPA from 2 to 5 replicas", "Show metrics-server response"],
        ["Network", "Default-deny and M5 internet exception", "Run inside-pod connectivity test"],
        ["Evaluation", "Cluster Job image and readiness checks", "Capture successful Job logs"],
    ],
    [1.4, 3.05, 2.4],
)

add_heading(doc, "Known Limits and Completion Plan")
add_bullets(
    doc,
    [
        "Collect at least 1,283 additional cards and reach three official source platforms. Credentials are required for sources that do not support anonymous official API access.",
        "Have the two members review at least 60 scorer examples, including missing score levels zero, one and three.",
        "Build an independent human-labelled verdict set and produce before and after confusion matrices, reporting false GO errors separately.",
        "Train, merge, serve and evaluate the QLoRA adapter on a GPU. Do not substitute deterministic fallback results for model results.",
        "Deploy to the final Kubernetes cluster, measure actual CPU and memory, test NetworkPolicy enforcement, and capture rollout and rollback evidence.",
        "Complete the contribution table and AI-usage log so both match the repository history and peer reviews.",
    ],
)
add_body(doc, "The remaining items require human judgement, credentials, GPU execution or a real cluster. They are intentionally visible as submission gates rather than represented as completed work.")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUTPUT)
print(OUTPUT.resolve())
