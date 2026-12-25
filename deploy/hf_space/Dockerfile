# ASKAI backend on Hugging Face Spaces (Docker SDK). Standard library only.
FROM python:3.12-slim
RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user/app
COPY --chown=user backend/ backend/
# Non-secret settings. The provider key is a Space SECRET (Settings -> Variables and secrets):
#   ASKAI_GEMINI_API_KEY   (optional: ASKAI_GROQ_API_KEY, ASKAI_OPENROUTER_API_KEY, ASKAI_ADMIN_TOKEN)
ENV PYTHONUNBUFFERED=1 \
    ASKAI_HOST=0.0.0.0 \
    ASKAI_PORT=7860 \
    ASKAI_DB=/tmp/askai.sqlite3 \
    ASKAI_TRUST_PROXY=1 \
    ASKAI_OPEN_ENROLLMENT=1 \
    ASKAI_MAX_ENROLL_PER_IP_HOUR=30 \
    ASKAI_LIMIT_PER_MINUTE=40 \
    ASKAI_LIMIT_PER_DAY=2000 \
    ASKAI_LIMIT_PER_MONTH=50000 \
    ASKAI_GLOBAL_PER_DAY=20000
EXPOSE 7860
CMD ["python", "-m", "backend.main"]
