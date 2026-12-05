FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app

EXPOSE 8009
USER appuser
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8009"]
