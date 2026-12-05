"""Build the measured submission report without inventing missing results."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/Idea_Validator_Final_Report.docx"
EVIDENCE = ROOT / "docs/evidence"


def heading(doc, title, level=1):
    item = doc.add_heading(title, level)
    item.paragraph_format.keep_with_next = True
    return item


def para(doc, text):
    return doc.add_paragraph(text)


def table(doc, headers, rows):
    item = doc.add_table(rows=1, cols=len(headers))
    item.style = "Table Grid"
    item.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, value in enumerate(headers):
        cell = item.rows[0].cells[i]
        cell.text = value
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "17365D")
        cell._tc.get_or_add_tcPr().append(shade)
    for row in rows:
        for cell, value in zip(item.add_row().cells, row):
            cell.text = str(value)


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
sec.top_margin = Inches(0.68)
sec.bottom_margin = Inches(0.88)
sec.left_margin = sec.right_margin = Inches(0.72)
normal = doc.styles["Normal"]
normal.font.name, normal.font.size = "Aptos", Pt(9.5)
normal.paragraph_format.space_after = Pt(5)
for name, size in (("Title", 23), ("Heading 1", 14), ("Heading 2", 11)):
    style = doc.styles[name]
    style.font.name, style.font.size = "Aptos Display", Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.paragraph_format.space_before = Pt(8)
    style.paragraph_format.space_after = Pt(4)
    if name == "Title":
        style_border = style._element.get_or_add_pPr().find(qn("w:pBdr"))
        if style_border is not None:
            style_border.getparent().remove(style_border)
title = doc.add_paragraph(style="Title")
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.add_run("Idea Generator with Go No Go")
subtitle = doc.add_paragraph("Final project report")
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
para(doc, "CS4032 Software Construction and Development | 5 December 2026")

heading(doc, "Summary")
para(doc, "Idea Validator helps students discover and assess software project ideas using retrieved public evidence, six scored dimensions and a deterministic M11 verdict. The local platform and Kubernetes deployment run. The 1,555-card review corpus and human review gates pass. Retrieval quality and fine-tuned scoring remain material limitations. The score-only TinyLlama adapter is experimental and is not used for automatic scoring.")
table(doc, ["Area", "Measured result", "Decision"], [
    ["Corpus", "1,555 cards; three public platforms", "Requirement met"],
    ["Human review", "60 scorer labels; 12 fixture and five source-backed verdict cases", "Requirement met"],
    ["Retrieval", "BM25 v2 niche hit@5 0.85; human hit@5 0.35", "Improve relevance"],
    ["TinyLlama v2.1", "Held-out exact 1/11; MAE 1.8182", "Do not deploy"],
    ["Kubernetes", "11 deployments ready; storage, scaling and rollback tested", "Local proof captured"],
])

heading(doc, "System design")
para(doc, "The browser sends profile, discovery, validation and history requests through M1. Discover is a bounded M3 workflow. M6 retrieves cards from the Knowledge Base; M7 analyses trends; M12 critiques evidence. Four M9 validators request six dimension scores from M10 and send them to M11. M11 alone applies evidence, feasibility, risk and duplicate gates, weighted scores, confidence and stability checks. M13 records best-effort traces and metrics. The Tool Layer controls outbound access, caching, rate limits and sanitisation. PostgreSQL stores application data and Redis supports operational state.")
para(doc, "The deployed UI now starts Discover asynchronously and displays agent progress, retries and spend as the run advances. A low budget pauses deep search for explicit approval; decline stops the run. The UI also shows insufficient-evidence reasons, M12 challenge responses, saved history and versioned what-if rescoring. A duplicate gate requires the user to confirm a retrieved product and its evidence ID; the API rejects an unmatched citation. Optional hosted scoring travels through the Tool Layer, which holds the API key, while the scorer keeps a deterministic fallback. Hosted scoring remains disabled by default.")

heading(doc, "Corpus and retrieval")
para(doc, "The fixed human-review snapshot has 1,555 cards and 5,355 chunks: Hacker News 602, DEV 499 and Software Engineering Stack Exchange 454. The live Minikube job later saw 1,580 cards after a scheduled Hacker News collection; human labels apply only to the fixed snapshot. The prior ranking gave niche hit-rate@5 0.60 and MRR 0.435; strict human hit-rate@5 was 0.20, MRR 0.15 and precision@5 0.06. BM25 card ranking v2 improved niche hit-rate@5 to 0.85. Two-member review of its 100 top-five results measured human hit-rate@5 0.35, MRR 0.2083 and precision@5 0.09. Niche-tag success still overstates query relevance. The Minikube evaluation Job used the earlier ranking and is reported separately.")

heading(doc, "Human verdict evaluation").paragraph_format.page_break_before = True
para(doc, "The 12 initial cases are explicitly synthetic behavioral fixtures. Against their reconciled labels, M11 agreed on 7/12 and made zero false GO calls. A separate source-backed set contains five cases and 17 public URLs, with two independently recorded member labels and all four verdict classes. At deployed GO threshold 70, M11 agreed on 3/5; two narrowed PIVOT cases were called GO. The biometric attendance case was NO-GO and the thin-evidence QuietSeat case abstained. These public sources do not prove population-level demand.")
table(doc, ["Human label", "At GO 70: GO / PIVOT / NO-GO / IE", "Candidate GO 80: GO / PIVOT / NO-GO / IE"], [
    ["GO", "1 / 0 / 0 / 0", "1 / 0 / 0 / 0"],
    ["PIVOT", "2 / 0 / 0 / 0", "0 / 2 / 0 / 0"],
    ["NO-GO", "0 / 0 / 1 / 0", "0 / 0 / 1 / 0"],
    ["Insufficient evidence", "0 / 0 / 0 / 1", "0 / 0 / 0 / 1"],
])
para(doc, "An isolated GO threshold 80 gives 5/5 agreement on those same five cases. This is an in-sample adjustment; threshold 70 remains deployed until a separate real holdout is reviewed. Full case records and both matrices are in eval/real_evidence/ and eval/results/verdict-threshold-candidate-80.json.")

heading(doc, "Scorer training and failure analysis")
para(doc, "The dataset contains 300 examples from 50 ideas. Both members signed 60 reviewed examples, spanning six dimensions and score levels zero to five. The leakage-safe split is 240 train and 60 test examples, with 11 human-reviewed test labels. TinyLlama 1.1B v2.1 was trained on a Colab Tesla T4 for six epochs and 72 optimiser steps using 38 unique reviewed training examples balanced to 48 rows; 11 other reviewed examples were validation. Training took 147.1 seconds; final train loss was 1.6389 and validation loss 0.8697. The base model returned 0/11 parseable scores on the score-only prompt. The adapter returned 11/11 parseable scores but exact accuracy 1/11, MAE 1.8182, five within one point and only two distinct values. Its mean local CPU latency was 8.57 seconds per case, versus 9.73 seconds for base generation.")
para(doc, "Training used 4-bit NF4 with double quantisation, rank 16, alpha 32, dropout 0.05, learning rate 0.0001, batch size one, gradient accumulation four, maximum 1,024 tokens and seed 42. Validation ran each epoch with best-checkpoint selection and early stopping patience two.")
para(doc, "The required three-model comparison used the same 11 reviewed examples, four evidence cards and 192 output-token cap. The local base and v1 adapter were measured earlier on CPU; Gemini 3.5 Flash-Lite was measured through Google's hosted API. JSON and citation shares are fractions of all 11 cases. Local hardware cost was not measured.")
table(doc, ["Model", "MAE / within 1", "JSON / valid IDs", "Mean latency", "Cost per score"], [
    ["Base TinyLlama", "n/a / n/a", "0 / 0", "61.16 s", "Unmeasured"],
    ["Fine-tuned v1", "2.4625 / 0.25", "0.7273 / 0.3636", "46.65 s", "Unmeasured"],
    ["Hosted Gemini 3.5", "0.8182 / 0.8182", "1.0 / 0.3636", "9.74 s", "Free tier: $0*"],
])
para(doc, "* Free-tier price is zero within quota, but the API response cannot verify this account's billing tier. At published standard paid rates, the 11 measured calls would be approximately $0.004617 total, or $0.000420 per score, from 5,549 input and 1,181 output tokens. A successful preliminary probe is excluded from this estimate. Check AI Studio billing for actual cost. Hosted scores were better, but only four of 11 outputs cited supplied evidence IDs correctly; runtime use still requires the citation guard.")
para(doc, "A constant score-1 baseline has lower MAE, 1.5455, than the score-only v2.1 adapter on the same labels. For a demand-pain example with human score 4, base output was invalid, v1 fine-tuning predicted 0.9, hosted Gemini predicted 3, and v2.1 predicted 1. This is a concrete case where fine-tuning did not help. No local adapter is approved for automatic scoring.")

heading(doc, "Local platform evidence")
para(doc, "Docker Compose serves the user interface and service APIs. Minikube ran 11 available deployments, PostgreSQL and Redis StatefulSets with Bound PVCs, an evaluation Job, ingress, five scout CronJobs, default-deny egress and an API HPA. The latest Job reported 1,580 cards and passed the 20-query niche-tag baseline at hit@5 0.60 and MRR 0.435. A saved profile remained after PostgreSQL restart. During live HTTP load, API CPU reached 124% against a 70% HPA target and replicas rose from two to four. API rollout and undo both returned to 2/2 ready. An ordinary pod was blocked from public HTTPS while the Tool Layer received HTTP 200. Supporting command logs are in docs/evidence/.")
para(doc, "On 5 December, all updated deployments again became ready. A Kubernetes Discover request progressed from running to completed with eight traced steps, two ideas and USD 0.009 recorded spend. The same deployed UI produced nine captioned product screenshots in docs/evidence/. The AgenticOps dashboard capture includes run metrics, scorer fallback counts and three published model evaluation summaries. A later Minikube drift report measured 1,814 cards from four sources; the fixed review snapshot still contains 1,555. An encrypted Discover replay in Minikube matched both functional and operational hashes. The project verification script passed all service, utility and static checks after the UI and API changes.")

heading(doc, "Remaining submission conditions")
para(doc, "AI Studio billing tier and actual charge need account verification. The hosted model's citation failures and local adapters' score errors need improvement before relying on model scores. A separate source-backed verdict holdout is needed before changing the GO threshold. The production Kubernetes base does not deploy the experimental TinyLlama server. GitHub branch protection, pull request review, CI evidence, signed contribution percentages, member review of AI-assisted work and submission portal upload are team actions.")

for index, (filename, caption, crop_right, crop_bottom) in enumerate([
    ("persistence.png", "Saved profile survived PostgreSQL restart; both persistent volume claims remained Bound.", 0.27, 0.69),
    ("hpa.png", "Live HTTP load raised API CPU to 124% of its request and HPA scaled from two to four replicas.", 0.55, 0.70),
    ("rollout.png", "API rollout completed with both replicas available.", 0.55, 0.72),
    ("rollback.png", "After rollout undo, the API again had two healthy replicas.", 0.55, 0.72),
]):
    evidence_heading = heading(doc, filename.removesuffix(".png").capitalize() + " evidence")
    if index == 1:
        evidence_heading.paragraph_format.page_break_before = True
    cropped_width = 1920 * (1 - crop_right)
    cropped_height = 1080 * (1 - crop_bottom)
    picture = doc.add_picture(
        str(EVIDENCE / filename),
        width=Inches(7.0),
        height=Inches(7.0 * cropped_height / cropped_width),
    )
    blip_fill = picture._inline.graphic.graphicData.pic.blipFill
    crop = OxmlElement("a:srcRect")
    crop.set("r", str(round(crop_right * 100000)))
    crop.set("b", str(round(crop_bottom * 100000)))
    blip_fill.insert(1, crop)
    caption_p = doc.add_paragraph("Figure: " + caption)
    caption_p.style = "Caption"
    picture._inline.getparent().getparent().getparent().get_or_add_pPr().append(OxmlElement("w:keepNext"))
    caption_p.paragraph_format.keep_with_next = True
    para(doc, "Source: docs/evidence/" + filename)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(OUT)
