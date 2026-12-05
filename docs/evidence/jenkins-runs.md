# Jenkins run evidence

Local Jenkins: `http://127.0.0.1:8081/` (Docker container `scd-jenkins`).

Both jobs checked out repository commit `e2a261045d4785287111cabeda47ea8ebbb92ea3` from `main` on 5 December 2026.

| Run | Result | Scope | Evidence |
|---|---|---|---|
| `scd-project-pipeline` build #1 | FAILURE | Repository `Jenkinsfile`: all Test stage checks passed; Build stage failed because Docker CLI was missing from the Jenkins container. | `jenkins-failed.png`, `jenkins-failed-console.txt` |
| `scd-project-validation` build #1 | SUCCESS | Separate Jenkins validation job: 24 evaluation, utility, and UI tests passed; human-review validation completed; Kubernetes manifests rendered; Docker client/server access verified. | `jenkins-validation-success.png`, `jenkins-validation-success-console.txt` |

The full repository `Jenkinsfile` has not completed its image Build, Publish, Deploy test, or nightly evaluation stages in Jenkins. The successful validation job does not establish a successful deployment pipeline run.
