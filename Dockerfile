FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user
ENV HOME=/tmp \
    PATH="/home/user/.local/bin:$PATH" \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    OMP_NUM_THREADS=2 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user configs ./configs
COPY --chown=user data/weather ./data/weather
COPY --chown=user src ./src
COPY --chown=user frontend ./frontend
COPY --chown=user artifacts/surrogate_bundle.joblib ./artifacts/surrogate_bundle.joblib
COPY --chown=user artifacts/eval_report.json ./artifacts/eval_report.json

USER user
EXPOSE 7860

CMD ["sh", "-c", "exec uvicorn src.server:app --workers 1 --no-access-log --host 0.0.0.0 --port ${PORT:-7860}"]
