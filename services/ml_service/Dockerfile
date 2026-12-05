FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/ridhii-singhh/StockFlow-AI"

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .

RUN pip install --no-cache-dir --timeout 120 --retries 10 -r requirements.txt

COPY main.py .
COPY artifacts/ ./artifacts/

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
