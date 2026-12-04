FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN uv pip install --system -e .

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

RUN mkdir -p /app/data

CMD ["uvicorn", "structured_extractor.main:app", "--host", "0.0.0.0", "--port", "8000"]