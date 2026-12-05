FROM python:3.12-slim
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app
COPY jobs/__init__.py ./jobs/__init__.py
COPY jobs/evaluation ./jobs/evaluation
RUN pip install --no-cache-dir httpx==0.28.1
COPY eval/run_retrieval_eval.py eval/retrieval_queries.json eval/retrieval_baseline.json ./eval/
USER appuser
CMD ["python", "-m", "jobs.evaluation.run_platform_eval"]
