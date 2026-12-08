FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY . .
RUN addgroup --system clarifypath \
    && adduser --system --ingroup clarifypath --home /app clarifypath \
    && mkdir -p /app/data \
    && chown -R clarifypath:clarifypath /app

USER clarifypath
EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT}"]
