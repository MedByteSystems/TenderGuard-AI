FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-ocr.txt "psycopg[binary]==3.3.10"
COPY . .
RUN useradd -m -u 10001 tender && mkdir -p data && chown -R tender:tender /app
USER tender
ENV PYTHONUTF8=1
EXPOSE 8501
CMD ["python","start.py","--container"]
