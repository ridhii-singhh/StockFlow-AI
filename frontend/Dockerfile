FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/ridhii-singhh/StockFlow-AI"

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .

RUN pip install --no-cache-dir --timeout 120 --retries 10 -r requirements.txt

COPY app.py .
COPY pages/ ./pages/
COPY .streamlit/ .streamlit/

EXPOSE 8501

CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]



