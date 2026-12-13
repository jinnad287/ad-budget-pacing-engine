FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app backend/app
COPY db db
COPY mock-ads-api/generator.py mock-ads-api/generator.py
CMD ["sh","-c","python db/seed.py && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
