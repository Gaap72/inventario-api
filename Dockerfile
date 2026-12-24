FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    INVENTARIO_BD=/datos/inventario.db \
    INVENTARIO_HOST=0.0.0.0 \
    INVENTARIO_PUERTO=8000

WORKDIR /app

COPY pyproject.toml README.md ./
COPY inventario ./inventario

RUN pip install --no-cache-dir . && \
    groupadd --system appgroup && \
    useradd --system --gid appgroup --home-dir /app appuser && \
    mkdir -p /datos && \
    chown -R appuser:appgroup /app /datos

USER appuser

VOLUME ["/datos"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=3)" || exit 1

CMD ["python", "-m", "inventario", "--host", "0.0.0.0", "--puerto", "8000"]
