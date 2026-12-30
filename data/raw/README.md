# Raw legal documents directory

Place legal documents (`.txt`, `.md`, `.pdf`) here for ingestion. The
ingestion pipeline (`python3 -m backend.app.ingest`) scans this directory,
parses each document into sections, chunks them and computes local
embeddings.

## Official documents (to be added)

The project targets Indian IT and Data Protection Law:

- **Information Technology Act, 2000** — official Act text.
- **Digital Personal Data Protection Act, 2023** — official Act text.
- **Two related official rule sets** — exact documents to be confirmed and
  added here.

> **Important:** The official files were **not** provided for this project.
> The repository ships with **clearly-labelled synthetic sample files**
> (`SYNTHETIC_sample_act_2000.txt`, `SYNTHETIC_sample_rules_2021.txt`) that
> demonstrate the pipeline. These are fictional and must **never** be
> presented as actual Indian law. Add the real official documents here once
> available; the pipeline is already ready for them.

## Ingestion

From the repository root:

```bash
python3 -m backend.app.ingest
```

This prints a JSON summary (documents/sections/chunks ingested and the
embedding engine status). Re-running replaces existing documents by slug.
