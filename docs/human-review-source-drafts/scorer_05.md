# Idea and source form

## Proposal

- Case ID: `scorer_05`
- Track: `A scorer data`
- Proposed name: First Contribution Readiness Checklist
- Target user: A first-time contributor choosing an open issue in one GitHub repository.
- Problem and current workaround: A `good first issue` label may be stale or insufficient; a newcomer manually checks assignment, recent discussion, linked PRs and contribution rules before starting.
- MVP: Read-only issue URL checker showing activity age, assignee, linked PR indication and links to contribution rules; output a transparent checklist rather than an opaque recommendation score.
- Excluded scope: Cross-platform issue search, automatic code generation, issue claiming and maintainer-side triage.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 130 provisional hours; verify linked-PR detection feasibility before commitment.
- Learning goals: GitHub API, contributor workflow research and explainable UI.
- Local permission or legal constraints: Public repository data only; respect rate limits and avoid misrepresenting issue availability.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `first_community` | GitHub Community contributor discussion, 2026-06 | https://github.com/orgs/community/discussions/198822 | A contributor asks how to find beginner-friendly issues and is advised to check activity, assignees, PRs and contribution instructions. | One user need and workflow; not market size. |
| `first_radar` | Open-source Radar project, checked 2026-12-05 | https://github.com/TanbirRamim/open-source-radar/blob/main/README.md | An existing tool filters stale, claimed or linked-PR newcomer issues. | Strong direct competitor; a new issue checker needs a narrower useful gap. |
| `first_issues_api` | GitHub REST API Docs, undated; checked 2026-12-05 | https://docs.github.com/en/rest/issues/issues | Issue records expose state, labels, assignees and activity fields. | Some technical feasibility; linked-PR checks need separate verification. |
| `first_github_feature` | GitHub Blog, 2020 | https://blog.github.com/open-source/maintainers/how-we-built-good-first-issues/ | GitHub already recommends `good first issue` candidates. | Platform-level alternative, not proof that a new checker would be adopted. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `first_community` | A real newcomer describes selection uncertainty; broader need is unmeasured. |
| Competition | `first_radar`, `first_github_feature` | Both an independent tool and GitHub itself address discovery. |
| Differentiation | `first_radar` | A single-issue readiness checklist might differ, but useful separation is unproven. |
| Feasibility | `first_issues_api` | Core issue metadata is available; linked-PR signal needs a prototype. |
| Risk | `first_issues_api` | Stale or missing API data could give false assurance; output should show timestamps. |
| Learning | `first_issues_api` | API and explainable presentation fit assumed goals; confirm with team. |

- Independent source count: Provisional 3 publishers/actors: community contributor, independent tool author, GitHub documentation/product team.
- Distinct source platform count: 1 web platform (all pages are hosted on GitHub), despite distinct authors.
- Sources checked on: 2026-12-05
- Review caution: The competitor may already cover most proposed checks.
