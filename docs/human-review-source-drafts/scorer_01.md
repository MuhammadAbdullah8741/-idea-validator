# Idea and source form

## Proposal

- Case ID: `scorer_01`
- Track: `A scorer data`
- Proposed name: Dependency Update Decision Brief
- Target user: Volunteer maintainer of one small public GitHub repository.
- Problem and current workaround: Automated dependency PRs can arrive faster than a maintainer can review them. Maintainers inspect each PR, security context and release note separately.
- MVP: Read-only view of one repository's open Dependabot PRs and alerts; group by ecosystem; show security priority, age and a source-linked one-page review brief. No auto-merge or automated code edits.
- Excluded scope: Multi-repository organization dashboard, dependency bot, vulnerability detection and paid alert intelligence.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 160 provisional hours; confirm after a small API prototype.
- Learning goals: GitHub API integration, read-only authentication, data ranking, explainable UI and testing.
- Local permission or legal constraints: Repository access and token scope need review; public-repository prototype avoids private code and logs.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `dep_github_noise` | GitHub Blog, 2026-07-29 | https://blog.github.com/security/supply-chain-security/tame-dependabot-group-your-updates-slow-the-cadence-keep-security-fast/ | A Microsoft open-source project changed grouping and cadence to reduce Dependabot PR noise. | One documented maintainer problem, not demand for this exact app. |
| `dep_renovate_dashboard` | Mend Renovate Docs, undated; checked 2026-12-05 | https://docs.renovatebot.com/key-concepts/dashboard/ | Renovate already offers an update overview and approval workflow. | Strong alternative; any differentiation claim must be narrow. |
| `dep_github_api` | GitHub Docs, undated; checked 2026-12-05 | https://docs.github.com/en/rest/dependabot/alerts | GitHub documents a read API for Dependabot alerts and required permissions. | Technical feasibility for alerts, not proof that PR grouping is easy or that users want another dashboard. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `dep_github_noise` | One real project describes notification/review noise; broader frequency is unknown. |
| Competition | `dep_renovate_dashboard` | A mature dashboard and approval flow already exist. |
| Differentiation | `dep_renovate_dashboard`, `dep_github_noise` | A one-page read-only review brief is proposed, but the distinct gap is unproven. |
| Feasibility | `dep_github_api` | Alert data is accessible with suitable permissions; PR and release-note handling needs a prototype. |
| Risk | `dep_github_api` | Token scope and private repository access are risks; public-only MVP lowers them. |
| Learning | `dep_github_api` | GitHub API work aligns with the assumed team goal; confirm the team's actual goals. |

- Independent source count: Provisional 3 documents from GitHub and Renovate; only the GitHub blog is direct problem evidence.
- Distinct source platform count: 2 publisher platforms (GitHub, Renovate).
- Sources checked on: 2026-12-05
- Review caution: Do not infer broad demand or a defensible moat from this source set.
