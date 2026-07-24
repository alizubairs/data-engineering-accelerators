# Deployment Guide — ETL Pipeline Documentation Generator

## Options

1. **Local / developer laptop:** `pip install .` — no dependencies, no network needed.
2. **CI runner (docs-as-code):** install per-job (fast, stdlib-only), regenerate docs into the repo, diff-check or auto-commit.
3. **Docker:**

```dockerfile
FROM python:3.12-slim
COPY utilities/etl-doc-generator /app
RUN pip install /app
ENTRYPOINT ["etl-doc"]
```

```bash
docker build -t etl-doc .
docker run --rm -v "$PWD/sql:/sql" -v "$PWD/docs:/docs" etl-doc /sql --output-dir /docs
```

## Versioning

Semantic versioning via `pyproject.toml`. Parser grammar additions (new statement types) = minor; changes to Markdown section structure that would break downstream consumers of the output = major.

## Security

No SQL is executed; static analysis only. No network calls unless `--ai` is passed and `ANTHROPIC_API_KEY` is set. No secrets or credentials are stored or required by the core utility.
