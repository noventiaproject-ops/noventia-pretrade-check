# The hosted server: MCP over Streamable HTTP at /mcp and REST at /v1/check_pretrade. Standard library only.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=/tmp PRETRADE_TRUST_PROXY=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --system --no-create-home pretrade
USER pretrade
# PORT comes from the platform (8787 without it). COINGECKO_API_KEY and COINGECKO_API_PLAN come from its secrets.
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8787'), timeout=4)"
CMD ["pretrade-check", "serve"]
