# Deployment Guide — SQL Optimisation Assistant

## Options

1. **Local / developer laptop:** `pip install .` — no dependencies, no network needed.
2. **CI runner:** install per-job (fast, stdlib-only) and gate with `--fail-on`.
3. **Docker:**

```dockerfile
FROM python:3.12-slim
COPY utilities/sql-optimisation-assistant /app
RUN pip install /app
ENTRYPOINT ["sql-optimise"]
```

```bash
docker build -t sql-optimise .
docker run --rm -v "$PWD/sql:/sql" sql-optimise /sql --fail-on CRITICAL
```

## Versioning

Semantic versioning via `pyproject.toml`. Rule additions = minor; severity default changes = major (they can break CI gates).

## Security

No network calls unless `--ai` is used; no SQL execution; no secrets in config.
