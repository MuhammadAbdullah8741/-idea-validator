# Next human review round

## Latest update (2026-12-05)

Fresh Track A human sheets and corrected Track B source forms have been
received and archived. The fresh Track A consensus adds 35 numeric labels
to a separate v4 training set; its self-contained Colab notebook is ready.
Track B's submitted forms had two external sources per case. Twelve new
public-source documents have been drafted for eight cases in a separate
fact-check packet; the user-reviewed forms are preserved unchanged. The v4
adapter has also been imported and evaluated, and a new six-case independent
scorer holdout packet is prepared. See
`docs/next-human-review-handoff-2026-12-05.md` for both review handoffs.

## Track A submission status (2026-12-05)

A second ZIP is preserved in `outputs/human-review-next/submitted-track-A-v2/`.
Its sheets now claim confirmation by both named members, but comparison with
the first ZIP shows that all 72 scoring rows, 14 consensus decision rows and
six source forms are unchanged; only confirmation and meeting text changed.
All six source forms still call the team profile assumed. The package is
recorded with its draft history intact. The user then explicitly confirmed
that the corrected files are human reviews and instructed their acceptance.
Twenty-nine numeric consensus rows have now been imported for the v3 training
experiment; seven abstentions remain excluded. See
`submitted-track-A-v2/provenance-comparison.md` and the ready blank packet
`outputs/human-review-next/fresh-track-A-review-packet.zip` for the earlier
audit, and `docs/track-a-accepted-v3-run.md` for current status.

Twelve Track B source-form research drafts have since been prepared under
`outputs/human-review-next/track-B/sources/` and packaged as
`outputs/human-review-next/track-B-source-review-packet.zip`. They need factual,
scope, team-profile and build-hour review before being frozen. No M11 input or
human verdict has been assigned for them. See `docs/track-b-progress.md`.

The supplied Track A ZIP is preserved in
`outputs/human-review-next/submitted-track-A/`. Its automated audit found six
cases, 72 review cells, 14 differences between the two draft sheets and no
structural/citation-ID errors. Both sheets explicitly identify themselves as
AI-assisted drafts without human attestation; the consensus file says no human
meeting occurred. That **first ZIP** was not imported. See
`submitted-track-A/audit.md`, `source-spot-check.md`
and `reviewer-handoff.md`. The two members must review the corrected source
forms and produce fresh independent score sheets before a human consensus can
be recorded. Track B remains pending.

This document separates the decisions that only the two team members can make
from the checks and training that the project scripts can run. Send completed
review files back to the project; the team does not need to run a training
command. Do not include API keys, private student data or invented interviews.
If the team sends only short idea briefs, I can research public sources and
prefill the source forms. Both members must still check each claim, add any
genuine local evidence, and make their own independent judgments.

## Why new material is needed

The TinyLlama score-only adapter was exact on 1 of 11 independently reviewed
test examples. The next 36-case review had 26 agreed abstentions and ten
agreed score-zero judgments about products resembling themselves. It did not
provide varied evidence-backed training labels. The five real-source verdict
cases were used to select the candidate GO threshold of 80, so they cannot
also test that candidate independently. The deployed threshold remains 70.

## Track A: better scorer data

Six public-source proposal drafts are now prefilled in the packet's `track-A/sources/`
folder. They are **research drafts, not team-approved ideas or human labels**.
Review their scope, assumed team profile and source claims first. A brief name,
target user, problem and intended MVP for a replacement idea is enough for me
to restart public-source research.
Do not reuse an idea from
`jobs/finetune/datasets/split/test.jsonl`, the v3 review packet, the five
`eval/real_evidence/verdict_cases.json` ideas, or Track B below. A real proposed
idea needs a target user, a specific problem, a bounded MVP, build constraints
and learning goals. A product announcement alone is not the proposed idea.

For **each idea**, check and correct the prefilled source form against
`docs/human-review-templates/idea-source-form.md`:

1. Write the idea and target user in plain language. State what the two-person
   team can build in 12 weeks and what it will exclude.
2. Record the same team profile for every case: skills, hours per week, weeks,
   team size, compute and goal. Change a value only if it describes the actual
   intended build team.
3. Add dated, accessible source URLs. For each source, copy a short relevant
   excerpt, identify who published it, and state exactly which claim it
   supports. Different pages from one product do not automatically count as
   independent sources. Public discussion is evidence of that discussion,
   not proof of all students' demand.
4. Seek evidence about the problem, existing solutions and a plausible gap.
   Include technical feasibility and risk sources where those dimensions need
   them. Local student interviews or campus permission may be added only when
   actually obtained, with date, method and consent; remove personal details.
5. Assign stable evidence IDs such as `idea06_problem_1`. Keep the source URL
   and quote tied to that ID. Mark a dimension **unsupported** if its relevant
   source is missing; do not add a high score to fill a gap.

After all six source forms are frozen, M Abdullah and M Umar each fill a
separate copy of `docs/human-review-templates/scorer-review-form.md` **without
seeing the other's answers**. For each idea, assess all six dimensions using
the matching files in `rubrics/`:

- Demand and pain: is a real user's repeated or serious problem shown?
- Competition: what established alternatives serve that user?
- Differentiation: what specific gap remains for this scoped MVP?
- Feasibility: can this team build and test it in the stated time?
- Risk: what legal, safety, privacy or operational blockers exist?
- Learning: which stated team goals and skills does the project develop?

For each dimension choose **Score** (integer 0 to 5) or **Abstain**. A Score
needs confidence 0 to 1, one or more relevant evidence IDs, and a specific
reason. Abstain needs a reason and no numeric score. A source about the same
product does not, by itself, prove customer demand or a competitive gap.
Reviewers should not see model predictions or draft scores before signing
their independent sheets. Compare the two sheets only after both are complete;
record each disagreement and the agreed resolution separately.

The first six ideas are a **quality pilot**, not a promise that 36 rows are
enough. We will audit citation relevance and score spread before deciding
whether to add more ideas or train. Keep the existing 11 reviewed test labels
untouched. A new training run is justified only if accepted labels include
multiple score values across the dimensions and new idea groups stay out of
the test set.

## Track B: independent verdict threshold holdout

The twelve Track B source forms have public-source research drafts. Do **not**
assign Track B verdicts yet. The two members must check and correct the forms
before they are frozen and scored for M11; they then review the cases
independently.

We will create **12 different source-backed ideas** using the same source form, with
IDs `holdout_01` through `holdout_12`. None may appear in Track A, the earlier
five real cases, or training/evaluation test ideas. Aim for varied strengths,
risks and evidence coverage. The final label mix is determined by the reviews;
do not change a label merely to fill a category.

1. Freeze each proposal's exact scope, two-person profile, estimated build
   hours, source register and six dimension assessments before seeing M11. I
   will derive and lock the numeric M11 input from these frozen sources before
   opening either independent verdict review file.
2. Count independent sources and source platforms honestly. One weak external
   page cannot be called several independent confirmations. Cite the evidence
   IDs for every dimension score.
3. M Abdullah and M Umar independently fill
   `docs/human-review-templates/verdict-review-form.md` for all 12 IDs. Each
   chooses **GO**, **PIVOT**, **NO-GO** or **INSUFFICIENT_EVIDENCE** and gives a
   reason. For PIVOT, name the exact narrower scope. For NO-GO, name the
   blocking issue. For insufficient evidence, list what is missing.
4. Only after both files are saved, compare labels and record a consensus
   reason for every disagreement. Do not look at threshold 70 or 80 outputs
   while forming the human labels.
5. Return the frozen source forms, both independent review files and consensus
   notes. I will validate IDs/URLs/score ranges, run M11 at 70 and 80 without
   changing the deployed setting, and report both confusion matrices, false
   GO counts and disagreements. A small or one-sided holdout may require more
   cases before any threshold change.

These source-backed cases are still **public-evidence evaluations**. Call a
case an interview or local market validation only when the team actually did
that work and recorded its method.

## Other human-only submission checks

1. In [Google AI Studio](https://aistudio.google.com/), select the project
   containing the API key used for the comparison. Open **Dashboard > Usage**
   to inspect API usage, then check that project's tier or linked billing
   account. Record the date, model, measured calls and actual charge. Share a
   redacted screenshot or written amount; never send the key. The report
   currently has a conditional free-tier estimate, not a confirmed bill.
   Google documents the Usage location in its
   [API getting-started guide](https://ai.google.dev/gemini-api/docs/get-started).
2. Each member reviews `docs/ai-usage-log.md`, the final report and the code
   they will explain. Add reviewer names, concrete corrections and dates to
   the log. Fill actual ownership, hours, pull requests and signatures in
   `docs/contribution-table.md`; do not infer contributions from filenames.
3. The team handles protected branch, pull requests, peer review, GitHub
   Actions and submission. A real Jenkins installation/agent is needed for
   green and intentionally failing Jenkins-run evidence; the local script
   passing is not a Jenkins run.

## What to send back

Send the six Track A source forms, the two independent Track A score files,
the twelve Track B source forms, the two independent Track B verdict files,
and one consensus file for each track. The packet under `outputs/human-review-next/`
contains ready-named files. It may be returned as Markdown files or a ZIP. I
will run the checks, resolve format issues, evaluate both tracks and update
the report. Keep the original reviewer files unchanged as an audit record.
