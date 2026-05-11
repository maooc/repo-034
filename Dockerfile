FROM python:3.11

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DATABASE_URL=sqlite:///./crm.db
ENV TEST_DATABASE_URL=sqlite:///./test.db
ENV SECRET_KEY=your-secret-key-change-in-production
ENV ALGORITHM=HS256
ENV ACCESS_TOKEN_EXPIRE_MINUTES=30

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN python3.11 -m venv /app/venv

COPY requirements.txt .
RUN /app/venv/bin/pip install --no-cache-dir -r requirements.txt

COPY . .

RUN git init \
    && git config user.email "docker@example.com" \
    && git config user.name "Docker Baseline" \
    && git add . \
    && git commit -m "Initial project state"

EXPOSE 8000

CMD ["sh", "-c", "/app/venv/bin/python -c \"from app.database import Base, engine; from app.models import models; Base.metadata.create_all(bind=engine)\" && /app/venv/bin/python init_data.py && exec /app/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000"]