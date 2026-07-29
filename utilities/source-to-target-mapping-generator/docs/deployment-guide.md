# Deployment Guide — Source-to-Target Mapping Generator

## Options

1. **Local / developer laptop:** `pip install .` — no dependencies, no network needed.
2. **CI runner (migration gate):** install per-job (fast, stdlib-only), run `stm-generate ... --fail-on-gaps` against checked-in DDL pairs to catch schema drift before ETL development starts.
3. **Docker:**

```dockerfile
FROM python:3.12-slim
COPY utilities/source-to-target-mapping-generator /app
RUN pip install /app
ENTRYPOINT ["stm-generate"]
```

```bash
docker build -t stm-generate .
docker run --rm -v "$PWD/ddl:/ddl" stm-generate --source /ddl/source.sql --target /ddl/target.sql --format csv
```

## Versioning

Semantic versioning via `pyproject.toml`. Parser grammar additions (new DDL dialects/clauses) or new `MappingRow` fields = minor; changes to CSV/JSON output schema that would break downstream consumers = major.

## Security

No SQL is executed and no row-level data is ever read — only `CREATE TABLE` DDL (schema metadata). Network calls happen only when `--ai` is passed and `ANTHROPIC_API_KEY` is set, and only column/type metadata (never table data) leaves the machine in that case. No credentials are stored or required by the core utility.
