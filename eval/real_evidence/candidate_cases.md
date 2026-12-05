# Source-backed case drafts and subsequent reviews

These were the pre-review drafts. M Abdullah and M Umar subsequently supplied
independent decisions and consensus labels, preserved in `verdict-review-additions.md`
and `verdict_cases.json`. The original wording is kept here for audit. Do not count
a source from another country as proof of local demand or local law.

## Candidate 4: Campus Face Attendance Auto-Enforcement

**Proposed idea:** Install classroom cameras that identify students, keep a central
face-template database, and automatically mark absences or issue attendance alerts
without a manual correction path or meaningful opt-out.

**Intended user:** University administration. **Scope:** two-person, 12-week course
project. **Why this is a potential clear NO-GO:** the proposed form combines
biometric collection with decisions that affect students. A narrower manual or
non-biometric attendance tool would be a different idea.

| Evidence ID | Source | What it supports |
|---|---|---|
| `face_nist_demographics` | [NIST face recognition evaluation](https://pages.nist.gov/frvt/html/frvt_demographics.html) | False-positive and false-negative rates vary by demographic group and image quality. It does not evaluate this exact campus deployment. |
| `face_swedish_attendance` | [Swedish Data Protection Authority decision](https://www.imy.se/globalassets/dokument/beslut/facial-recognition-used-to-monitor-the-attendance-of-students.pdf) | A school attendance deployment was found disproportionate under Swedish law. This is an example of governance risk, not a legal ruling for Pakistan. |
| `face_faculty_study` | [Faculty study of biometric attendance](https://www.mdpi.com/2813-141X/5/2/50) | Documents recognition failures, privacy concerns and manual correction work in one higher-education setting. |

**Evidence limits:** No local university permission, consent process, deployment
data, or jurisdiction-specific legal analysis has been supplied. None of these
sources proves local customer demand. The design itself has a major safety and
privacy issue; reviewers should decide whether the current proposal is NO-GO or
whether a specific pivot is justified.

**Subsequent independent and consensus labels:** NO-GO / NO-GO / NO-GO.
Full reasons are in `verdict-review-additions.md`.

## Candidate 5: Campus QuietSeat Live

**Proposed idea:** Show students a live map of free, quiet study seats on the
team's own campus, using crowd updates and predicted occupancy.

**Intended user:** Students at the team's university. **Scope:** two-person,
12-week course project. **Why this is a potential INSUFFICIENT EVIDENCE case:**
there is only one documented external source, from a different university, and no
verified local demand, live occupancy feed, or evidence that crowd updates would
remain accurate.

| Evidence ID | Source | What it supports |
|---|---|---|
| `quiet_temple_survey_2020` | [Temple University Libraries assessment](https://sites.temple.edu/assessment/2020/01/10/furniture-feedback-in-charles-library/) | Its 2019 survey had 213 responses; some students reported difficulty finding seats, while headcounts rarely exceeded 50% occupancy on a floor. It supports a space-perception problem at Temple, not demand for this app at the team's campus. |

**Evidence limits:** One source, one institution, older data, and no proof of a
usable local occupancy signal. Keep actual independent-source count at **1** and
platform count at **1** unless new evidence is collected.

**Subsequent independent and consensus labels:** INSUFFICIENT_EVIDENCE /
INSUFFICIENT_EVIDENCE / INSUFFICIENT_EVIDENCE. Full reasons are in
`verdict-review-additions.md`.

## Completed processing

The independent decisions and consensus reasons are in
`verdict-review-additions.md`. The evaluated cases and cited scores are in
`verdict_cases.json`. The five-case before result and the isolated 80-threshold
comparison are in `eval/results/`. The deployed threshold remains 70 pending an
independent real holdout.
