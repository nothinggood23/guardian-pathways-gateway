FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ledger.py enrollment.py finance.py accounts.py staff.py totp.py case_records.py document_views.py document_workspace.py checkins.py .
RUN useradd -m demo && mkdir /data && chown demo /data
USER demo
ENV DATABASE=/data/integrated-demo.db
EXPOSE 8000
CMD ["gunicorn","--workers","1","--bind","0.0.0.0:8000","app:app"]
