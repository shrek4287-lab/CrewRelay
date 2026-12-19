FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m appuser && mkdir /data && chown appuser /data
COPY invoices.py checklists.py app.py launch.py operations.py billing_state.py deployment.py security.py email_delivery.py ./
COPY web web
USER appuser
ENV DATA_DIR=/data PORT=8000
EXPOSE 8000
CMD ["sh","-c","uvicorn launch:app --host 0.0.0.0 --port ${PORT:-8000} --limit-concurrency 32 --timeout-keep-alive 10"]
