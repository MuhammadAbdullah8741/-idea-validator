FROM python:3.12-slim

WORKDIR /app
COPY services/model_server/requirements.txt services/model_server/requirements-inference.txt ./
RUN pip install --no-cache-dir -r requirements-inference.txt
COPY services/model_server/app ./app

EXPOSE 8008
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008"]
