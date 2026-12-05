import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const outputDir = path.join(root, "outputs/scorer-review-v3");
const cases = JSON.parse(await fs.readFile(path.join(outputDir, "cases.json"), "utf8"));
const rubrics = JSON.parse(await fs.readFile(path.join(outputDir, "rubrics.json"), "utf8"));
const reviewers = [
  { name: "M Abdullah", file: "m-abdullah.xlsx" },
  { name: "M Umar", file: "m-umar.xlsx" },
];

for (const reviewer of reviewers) {
  const workbook = Workbook.create();
  const review = workbook.worksheets.add("Review");
  const evidence = workbook.worksheets.add("Evidence");
  const rubricSheet = workbook.worksheets.add("Rubrics");
  review.showGridLines = false;
  evidence.showGridLines = false;
  rubricSheet.showGridLines = false;
  review.tabColor = "#174A68";

  review.getRange("A2").values = [["Independent scorer review"]];
  review.getRange("A2:I2").format.font = { name: "Arial", size: 14, bold: true, color: "#17324D" };
  review.getRange("A3:B3").values = [["Reviewer", reviewer.name]];
  review.getRange("D3").values = [["Use Rubrics. Cite relevant Evidence IDs only; abstain if evidence is too thin. Write your own reason."]];
  review.getRange("D3:I3").format.font = { name: "Arial", size: 10, color: "#536579" };
  review.getRange("A4:I4").values = [[
    "Case ID", "Idea", "Dimension", "Decision", "Score 0–5", "Confidence 0–1",
    "Evidence IDs", "Reason", "Status",
  ]];
  const reviewRows = cases.map((item) => [
    item.case_id, item.idea_name, item.dimension, null, null, null, null, null, null,
  ]);
  review.getRange(`A5:I${4 + cases.length}`).values = reviewRows;
  review.getRange(`I5:I${4 + cases.length}`).formulas = cases.map((_, index) => {
    const row = index + 5;
    return [
      `=IF(D${row}="Abstain",IF(LEN(H${row})>0,"Complete","Pending"),IF(D${row}="Score",IF(AND(ISNUMBER(E${row}),E${row}>=0,E${row}<=5,ISNUMBER(F${row}),F${row}>=0,F${row}<=1,LEN(G${row})>0,LEN(H${row})>0),"Complete","Pending"),"Pending"))`,
    ];
  });
  review.getRange(`D5:D${4 + cases.length}`).dataValidation = {
    rule: { type: "list", values: ["Score", "Abstain"] },
  };
  review.getRange("A4:I4").format = {
    fill: "#174A68", font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
  };
  review.getRange(`A5:I${4 + cases.length}`).format.font = { name: "Arial", size: 10, color: "#233142" };
  review.getRange(`D5:H${4 + cases.length}`).format.fill = "#FFF5D9";
  review.getRange(`I5:I${4 + cases.length}`).format.fill = "#EAF1F7";
  review.getRange(`B5:B${4 + cases.length}`).format.wrapText = true;
  review.getRange(`H5:H${4 + cases.length}`).format.wrapText = true;
  review.getRange(`A5:I${4 + cases.length}`).format.rowHeight = 42;
  for (const [column, width] of Object.entries({
    A: 27, B: 60, C: 19, D: 13, E: 13, F: 17, G: 49, H: 65, I: 13,
  })) review.getRange(`${column}:${column}`).format.columnWidth = width;
  review.getRange(`E5:F${4 + cases.length}`).setNumberFormat("0.0");
  review.freezePanes.freezeRows(4);
  review.freezePanes.freezeColumns(1);

  evidence.getRange("A2").values = [["Evidence for the review cases"]];
  evidence.getRange("A2:E2").format.font = { name: "Arial", size: 14, bold: true, color: "#17324D" };
  evidence.getRange("A3").values = [["Each case uses these four cards. Review the linked source when the quote is unclear."]];
  evidence.getRange("A3:E3").format.font = { name: "Arial", size: 10, color: "#536579" };
  evidence.getRange("A4:E4").values = [["Case ID", "Evidence ID", "Source", "Quote (first 160 chars)", "URL"]];
  const evidenceRows = cases.flatMap((item) => item.evidence.map((card) => [
    item.case_id, card.evidence_id, card.source, card.quote, card.url,
  ]));
  evidence.getRange(`A5:E${4 + evidenceRows.length}`).values = evidenceRows;
  evidence.getRange("A4:E4").format = {
    fill: "#174A68", font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
  };
  evidence.getRange(`A5:E${4 + evidenceRows.length}`).format.font = { name: "Arial", size: 10, color: "#233142" };
  evidence.getRange(`D5:D${4 + evidenceRows.length}`).format.wrapText = true;
  evidence.getRange(`A5:E${4 + evidenceRows.length}`).format.rowHeight = 54;
  for (const [column, width] of Object.entries({ A: 27, B: 30, C: 17, D: 95, E: 70 })) {
    evidence.getRange(`${column}:${column}`).format.columnWidth = width;
  }
  evidence.freezePanes.freezeRows(4);
  evidence.freezePanes.freezeColumns(1);

  rubricSheet.getRange("A2").values = [["Score anchors"]];
  rubricSheet.getRange("A2:D2").format.font = { name: "Arial", size: 14, bold: true, color: "#17324D" };
  rubricSheet.getRange("A3").values = [["Use the evidence for this idea. An unrelated card does not count as support."]];
  rubricSheet.getRange("A4:D4").values = [["Dimension", "Score", "Anchor", "Rubric source"]];
  rubricSheet.getRange(`A5:D${4 + rubrics.length}`).values = rubrics.map((item) => [
    item.dimension, item.score, item.anchor, item.source,
  ]);
  rubricSheet.getRange("A4:D4").format = {
    fill: "#174A68", font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
  };
  rubricSheet.getRange(`A5:D${4 + rubrics.length}`).format.font = { name: "Arial", size: 10, color: "#233142" };
  rubricSheet.getRange(`C5:C${4 + rubrics.length}`).format.wrapText = true;
  rubricSheet.getRange(`A5:D${4 + rubrics.length}`).format.rowHeight = 38;
  for (const [column, width] of Object.entries({ A: 23, B: 11, C: 105, D: 35 })) {
    rubricSheet.getRange(`${column}:${column}`).format.columnWidth = width;
  }
  rubricSheet.freezePanes.freezeRows(4);

  workbook.recalculate();
  const check = await workbook.inspect({
    kind: "region", sheetId: "Review", range: "A3:I6", maxChars: 1400,
  });
  console.log(reviewer.name, check.ndjson.slice(0, 1400));
  const errors = await workbook.inspect({
    kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
    options: { useRegex: true, maxResults: 20 }, summary: "formula error scan", maxChars: 500,
  });
  console.log(reviewer.name, "errors", errors.ndjson.slice(0, 500));
  for (const sheetName of ["Review", "Evidence", "Rubrics"]) {
    const preview = await workbook.render({
      sheetName,
      range: sheetName === "Review" ? "A1:I8" : sheetName === "Evidence" ? "A1:E9" : "A1:D10",
      scale: 1, format: "png",
    });
    await fs.writeFile(path.join(outputDir, `${reviewer.file}-${sheetName}.png`),
      new Uint8Array(await preview.arrayBuffer()));
  }
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(path.join(outputDir, reviewer.file));
  console.log("Saved", path.join(outputDir, reviewer.file));
}
