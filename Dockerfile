FROM python:3.15-slim

WORKDIR /srv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml .
ARG EXTRAS=""
RUN pip install --no-cache-dir ".${EXTRAS}"

COPY . .

USER 65534
CMD ["uvicorn", "main:app", "--host", "0.0.0.0"]
