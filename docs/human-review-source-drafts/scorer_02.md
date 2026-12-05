# Idea and source form

## Proposal

- Case ID: `scorer_02`
- Track: `A scorer data`
- Proposed name: Notebook Environment Diagnosis Card
- Target user: Student or research assistant whose shared Jupyter notebook fails on another laptop.
- Problem and current workaround: Kernel paths, installed packages and environment variables differ between machines; users manually compare settings and error logs.
- MVP: Local command that reads a notebook's kernel metadata, active Python path and package manifest, then produces a shareable redacted mismatch report and repair checklist. No cloud execution.
- Excluded scope: Package installation, container build, remote environment management and automated repair.
- Team profile: Assumed two students, Python/JavaScript, 10 hours per week each for 12 weeks, laptops, course-project goal. Reviewers must confirm the real profile.
- Estimated build hours: 140 provisional hours; confirm with two reproducible notebook failures.
- Learning goals: Python environment inspection, Jupyter metadata, reproducibility and safe diagnostics.
- Local permission or legal constraints: The report must redact environment variables, paths and tokens before sharing.

## Source register

| Evidence ID | Publisher and date | URL | Short relevant excerpt or observed fact | Claim supported and limits |
| --- | --- | --- | --- | --- |
| `nb_jupyter_survey` | Project Jupyter 2026 UX survey, 2026-08 | https://jupyter.org/surveys/2026-08-foundation-survey/ | Environment and dependency management was the largest friction theme, mentioned by 32 people across 51 responses. | Direct survey finding for Jupyter respondents, not all students. |
| `nb_forum_failure` | Jupyter Community Forum user, 2023-10-19 | https://discourse.jupyter.org/t/please-help-nothing-is-working/21966 | A user reports a notebook that stopped working after package updates; a maintainer asks for package lists and logs. | One concrete failure and troubleshooting pattern. |
| `nb_repo2docker` | JupyterHub repo2docker project, undated; checked 2026-12-05 | https://github.com/jupyterhub/repo2docker | repo2docker builds an environment from repository configuration. | Existing reproducibility alternative; this proposed tool must stay diagnostic and local. |
| `nb_kernel_docs` | Jupyter Client Docs, undated; checked 2026-12-05 | https://jupyter-client.readthedocs.io/en/latest/kernels.html | Jupyter exposes kernel specifications and a `kernelspec list` command. | Technical inspection route, not a complete mismatch detector. |

## Dimension support

| Dimension | Relevant evidence IDs or unsupported | Short assessment before numeric review |
| --- | --- | --- |
| Demand and pain | `nb_jupyter_survey`, `nb_forum_failure` | Survey and user report show environment failures; course-specific incidence remains unknown. |
| Competition | `nb_repo2docker` | Reproducible environment tooling exists. |
| Differentiation | `nb_repo2docker`, `nb_jupyter_survey` | A redacted diagnosis card may differ from container creation, but the gap needs review. |
| Feasibility | `nb_kernel_docs`, `nb_forum_failure` | Kernel and package metadata can be inspected locally; safe redaction needs testing. |
| Risk | `nb_forum_failure` | Logs and environment variables may expose private data; source does not quantify this risk. |
| Learning | `nb_kernel_docs` | Python/Jupyter inspection fits the assumed learning goals; confirm with team. |

- Independent source count: Provisional 4 items from survey respondents, an individual forum user and two project documentation sources; survey and forum are the main problem evidence.
- Distinct source platform count: 3 sites (jupyter.org, discourse.jupyter.org, GitHub/readthedocs documentation).
- Sources checked on: 2026-12-05
- Review caution: A diagnostic report is not the same as making arbitrary notebooks reproducible.
