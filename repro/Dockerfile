FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /bench
COPY wave2/agents.txt /bench/requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY . .
USER 65532:65532
ENTRYPOINT ["sh","repro/check.sh"]
