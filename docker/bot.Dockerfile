FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY bot/pyproject.toml /app/pyproject.toml
COPY bot/src /app/src

RUN pip install --upgrade pip wheel && pip install /app

CMD ["python", "-m", "bot.main"]
