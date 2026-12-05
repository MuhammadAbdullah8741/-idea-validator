# Idea and source form

## Proposal

- Case ID: `scorer_06`
- Track: `A scorer data`
- Proposed name: Local Webhook Failure Notebook
- Target user: Student developer integrating GitHub webhooks into a local course-project API.
- Problem and current workaround: A webhook can fail because of endpoint reachability, TLS, event selection or response handling; developers inspect provider logs and retry by hand.
- MVP: Local tool that records only test webhook metadata, redacts payload secrets, displays delivery status and generates a reproducible diagnostic checklist. It may replay to a local test handler with an explicit click, but never to production.
- Excluded scope: Hosted event gateway, production delivery retries, public tunnel and cross-provider orchestration.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 170 provisional hours; verify secure payload handling and local replay on a sandbox webhook.
- Learning goals: HTTP signatures, event handling, redaction, local testing and idempotency.
- Local permission or legal constraints: Test payloads can contain personal or secret data; redact and minimize storage. Real GitHub webhook setup requires repository admin rights.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `hook_user_failure` | GitHub Community user, 2026-03-10 | https://github.com/orgs/community/discussions/189167 | A GitHub App operator reports repeated webhook connection failures and several manual redelivery attempts. | One direct report, not broad frequency or a need for this exact tool. |
| `hook_github_trouble` | GitHub Docs, undated; checked 2026-12-05 | https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/troubleshooting-webhooks | GitHub documents missing delivery, connection, timeout, TLS and response failures. | Concrete diagnostic categories; documentation itself is an alternative. |
| `hook_github_replay` | GitHub Docs, undated; checked 2026-12-05 | https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks | GitHub already allows recent deliveries to be manually redelivered. | Existing feature; does not justify another production retry service. |
| `hook_hookdeck` | Hookdeck Inspect Docs, undated; checked 2026-12-05 | https://hookdeck.com/docs/inspect | Hookdeck offers free webhook capture, inspection, localhost forwarding and replay. | Strong direct competitor; a local notebook may have little distinct value. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `hook_user_failure`, `hook_github_trouble` | A real failure and broad failure modes exist; local-student frequency is unknown. |
| Competition | `hook_github_replay`, `hook_hookdeck` | Provider-native and third-party testing/replay already exist. |
| Differentiation | `hook_hookdeck` | A fully local, redacted course-project notebook is proposed but the gap is unverified. |
| Feasibility | `hook_github_trouble`, `hook_github_replay` | Test delivery metadata and replay are documented; secure local storage needs proof. |
| Risk | `hook_github_replay`, `hook_hookdeck` | Replaying events can duplicate side effects; local-only test scope is required. |
| Learning | `hook_github_trouble` | Webhook reliability and security fit assumed goals; confirm with team. |

- Independent source count: Provisional 3 actors: user report, GitHub documentation, Hookdeck documentation.
- Distinct source platform count: 2 publishers (GitHub, Hookdeck).
- Sources checked on: 2026-12-05
- Review caution: Strong existing tools make a GO or high differentiation claim unlikely without new evidence.
