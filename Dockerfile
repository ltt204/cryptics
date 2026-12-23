FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py scraper.py ./
# Runs once and exits 0 (non-zero if any upload failed).
CMD ["python", "main.py"]
