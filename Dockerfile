FROM python:3.12-slim
WORKDIR /srv
COPY pyproject.toml ./
COPY apps/api apps/api
COPY apps/mcp apps/mcp
RUN pip install --no-cache-dir -e .
COPY data data
ENV PYTHONUNBUFFERED=1 PORT=8000
CMD ["sh", "-c", "uvicorn twiggy.main:app --host 0.0.0.0 --port ${PORT}"]
