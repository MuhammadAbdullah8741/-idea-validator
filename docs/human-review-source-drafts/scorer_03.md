# Idea and source form

## Proposal

- Case ID: `scorer_03`
- Track: `A scorer data`
- Proposed name: Course PDF Accessibility Triage
- Target user: University instructor or teaching assistant preparing course handouts.
- Problem and current workaround: Some course PDFs lack selectable text, tags or a usable reading order. A human still has to inspect and repair them.
- MVP: Local upload or CLI that checks a PDF for selectable text, tags, document language and basic structure; returns a prioritized checklist with page numbers. It does not claim WCAG certification or modify the document automatically.
- Excluded scope: OCR, automatic remediation, screen-reader simulation and legal compliance certification.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 170 provisional hours; verify on consented sample PDFs.
- Learning goals: PDF parsing, accessibility checks, honest limitations and usable reporting.
- Local permission or legal constraints: Do not upload private course materials to a third party; get permission for any real sample document.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `pdf_educause_barrier` | University of Pittsburgh presentation at EDUCAUSE, 2016 | https://events.educause.edu/eli/annual-meeting/2016/proceedings/active-and-accessible-learning | The university team identified inaccessible PDFs as a barrier for blind or vision-impaired students in online courses. | Direct institutional example, older and outside this campus. |
| `pdf_w3c_techniques` | W3C WCAG techniques, undated; checked 2026-12-05 | https://www.w3.org/TR/WCAG-TECHS/pdf.html | Image-only text and missing structure can prevent assistive technology from extracting or navigating content. | Accessibility mechanism and possible checks; not local prevalence. |
| `pdf_adobe_checker` | Adobe Acrobat Help, updated 2026; checked 2026-12-05 | https://helpx.adobe.com/acrobat/using/creating-accessible-pdfs.html | Acrobat offers automated tagging and an accessibility check. | Established competing tool; automated checks do not replace manual review. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `pdf_educause_barrier`, `pdf_w3c_techniques` | A real barrier is documented, but current local prevalence is unknown. |
| Competition | `pdf_adobe_checker` | Acrobat already checks and helps repair PDFs. |
| Differentiation | `pdf_adobe_checker` | A simple free course-handout triage may be useful, but its unique gap is unverified. |
| Feasibility | `pdf_w3c_techniques`, `pdf_adobe_checker` | Several checks are concrete; full accessibility judgment cannot be automated. |
| Risk | `pdf_w3c_techniques` | False assurance is a major product risk; output must say manual review is required. |
| Learning | `pdf_w3c_techniques` | Parsing and accessibility evaluation fit assumed goals; confirm with team. |

- Independent source count: Provisional 3 organizations (university/EDUCAUSE, W3C, Adobe).
- Distinct source platform count: 3 sites (educause.edu, w3.org, adobe.com).
- Sources checked on: 2026-12-05
- Review caution: Do not represent a simple checker as legal or WCAG certification.
