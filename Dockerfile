FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY cht_intel ./cht_intel
COPY pyproject.toml README.md ./

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "python -m cht_intel.cli ingest && uvicorn cht_intel.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
