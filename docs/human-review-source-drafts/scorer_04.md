# Idea and source form

## Proposal

- Case ID: `scorer_04`
- Track: `A scorer data`
- Proposed name: Assignment Location Finder
- Target user: Student taking courses whose instructors organize the LMS differently.
- Problem and current workaround: Students search Calendar, Modules, Files and course pages for upcoming assignment dates and may maintain a separate manual list.
- MVP: For one Canvas account, read only the current student's visible assignments and calendar items, show a source-linked weekly list, and flag items with missing dates. No automatic submission or grade changes.
- Excluded scope: Multiple LMS connectors, scraping course pages, faculty automation and deadline prediction.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 150 provisional hours, conditional on a legal test Canvas account and API access.
- Learning goals: LMS API integration, accessible information design, authentication and privacy.
- Local permission or legal constraints: Access to a real campus LMS and student data requires campus permission. A sandbox or synthetic account can test the technical MVP without claiming campus adoption.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `lms_educause_2023` | Emerson College staff in EDUCAUSE, 2023-02 | https://er.educause.edu/articles/2023/2/a-student-centered-approach-to-faculty-training-using-the-lms-to-foster-students-time-management | Staff observed students searching several Canvas areas for assignment dates; inconsistent faculty use contributed. | Direct report at one institution, not evidence about this campus. |
| `lms_educause_2020` | EDUCAUSE student technology study, 2020-06 | https://www.educause.edu/ecar/research-publications/ecar-study-of-the-technology-needs-of-students-with-disabilities/2020/online-access-to-materials-and-resources | Respondents described course materials and assignments placed inconsistently in LMS sites. | Independent study context; not proof that another app solves it. |
| `lms_canvas_api` | Canvas LMS API Docs, undated; checked 2026-12-05 | https://canvas.instructure.com/doc/api/calendar_events.html | The API can list the current user's calendar events and assignments. | Technical route for Canvas only, subject to access permissions. |
| `lms_canvas_native` | Canvas LMS API Docs, undated; checked 2026-12-05 | https://canvas.instructure.com/doc/api/users.html | Canvas already exposes upcoming events for the current user. | Built-in alternative; proposed differentiation may be weak. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `lms_educause_2023`, `lms_educause_2020` | Two reports show navigation friction; local demand remains unknown. |
| Competition | `lms_canvas_native` | Canvas has native upcoming events and calendar functions. |
| Differentiation | `lms_canvas_native`, `lms_educause_2023` | Missing-date flags may help, but there is no verified product gap yet. |
| Feasibility | `lms_canvas_api` | Read API exists; actual test-account access is unconfirmed. |
| Risk | `lms_canvas_api` | Student data, OAuth scope and campus permission need review. |
| Learning | `lms_canvas_api` | API and privacy work fit assumed learning goals; confirm with team. |

- Independent source count: Provisional 3 research/technical records: a 2023 institution report, a 2020 study and Canvas docs (two endpoints from one publisher).
- Distinct source platform count: 2 publishers (EDUCAUSE, Canvas/Instructure).
- Sources checked on: 2026-12-05
- Review caution: Do not count the two Canvas documentation pages as two independent confirmations of student demand.
