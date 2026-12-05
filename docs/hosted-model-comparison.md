# Hosted scorer comparison

`Project.docx` and `Project_Guide.docx` require a hosted M10 fallback and a
base, fine-tuned and hosted comparison. They do not require OpenAI specifically.
The hosted Gemini 3.5 Flash-Lite run is complete on the same 11 human-reviewed
held-out examples and compact v1 prompt used for the local base and adapter.
The combined report is `artifacts/evaluation.json`; hosted detail is in
`artifacts/hosted-gemini-heldout.json`. A non-secret summary for submission is
`eval/results/scorer-three-model-comparison.json`.

| Model | MAE | Within one | Valid JSON | Allowed evidence IDs | Mean latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base TinyLlama | n/a | n/a | 0/11 | 0/11 | 61.16 s |
| Fine-tuned v1 | 2.4625 | 2/8 parsed | 8/11 | 4/11 | 46.65 s |
| Hosted Gemini 3.5 Flash-Lite | 0.8182 | 9/11 | 11/11 | 4/11 | 9.74 s |

Google lists free input and output tokens for Gemini 3.5 Flash-Lite within
free-tier limits and lists Pakistan as an available region. The free tier may
use submitted content to improve Google's products. This held-out dataset has
public-source cards and empty profile objects. The API cannot confirm the
account billing tier in each response. The hosted run used 5,549 input and
1,181 output tokens. Its cost is zero **if** the account is on the free tier.
At published standard paid rates, the estimate is $0.004617 total or $0.000420
per score for the 11 measured cases. One successful preliminary probe is
excluded from that estimate. Check AI Studio usage and billing before claiming
actual zero cost.

The hosted model's score error was lower than the local adapter's, but only
four of eleven outputs cited supplied evidence IDs correctly. The scorer now
checks schema, dimension, rubric and supplied evidence IDs before accepting a
hosted result. Invalid hosted output falls back to deterministic rules. The
local adapter remains unapproved for production.

The runtime hosted fallback is off by default. When a suitable local model is
ready, set `FINE_TUNED_MODEL_URL`, `HOSTED_FALLBACK_ENABLED=true`,
`GEMINI_API_KEY`, and a random shared `HOSTED_FALLBACK_TOKEN` in ignored `.env`,
then recreate the scorer and Tool Layer containers. The scorer sends the hosted
request through M5 Tool Layer, which holds the Gemini key and is the only
Kubernetes workload with internet egress. The Tool Layer uses a fixed Gemini
host and requires the shared token; the key is never passed to the scorer. It
retries a failed local response once, sends one hosted request, logs the
fallback stage, and uses rules if the hosted response fails validation.
Without a configured local endpoint, the scorer uses rules and makes no hosted
request. The Kubernetes deployment has the same disabled default and optional
Gemini key and shared-token secret references.
Each validator score now writes a trace with its model name. AgenticOps counts
`fallback_used` per scored dimension in its `/metrics` endpoint and dashboard;
this count includes deterministic rule fallback as well as accepted hosted
fallback, and repeated trace submissions do not increase the count.

The key is stored only in ignored local `.env`. Do not commit or paste it into
the report. To reproduce the evaluation, run:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.evaluate_hosted_gemini jobs\finetune\datasets\split\test.jsonl artifacts\hosted-gemini-heldout.json --preflight
.\.venv\Scripts\python.exe -m jobs.finetune.evaluate_hosted_gemini jobs\finetune\datasets\split\test.jsonl artifacts\hosted-gemini-heldout.json
.\.venv\Scripts\python.exe -m jobs.finetune.merge_three_model_comparison jobs\finetune\datasets\split\test.jsonl artifacts\evaluation-base-vs-finetuned.json artifacts\hosted-gemini-heldout.json artifacts\evaluation.json
```

The merge rejects incomplete hosted results, a changed held-out set, or
different prompt and output-token settings. The optional OpenAI evaluator is
`jobs/finetune/evaluate_hosted_openai.py`; it is not needed for this comparison.

Official references: https://ai.google.dev/gemini-api/docs/get-started,
https://ai.google.dev/gemini-api/docs/pricing, and
https://ai.google.dev/gemini-api/docs/available-regions.
