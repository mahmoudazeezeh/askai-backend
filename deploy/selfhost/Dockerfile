# ASKAI central backend - stdlib only, tiny image.
FROM python:3.12-slim
WORKDIR /app
COPY backend/ backend/
RUN useradd -r -u 10001 askai && mkdir -p /data && chown askai /data
USER askai
ENV ASKAI_HOST=0.0.0.0 ASKAI_PORT=8787 ASKAI_DB=/data/askai.sqlite3 ASKAI_TRUST_PROXY=1 PYTHONUNBUFFERED=1
EXPOSE 8787
VOLUME ["/data"]
CMD ["python", "-m", "backend.main"]
