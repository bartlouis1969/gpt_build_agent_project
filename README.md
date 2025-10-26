[![CI: lint & typecheck](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/lint-typecheck.yml/badge.svg)](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/lint-typecheck.yml)
[![Secrets/Vars Check](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/secrets_check.yml/badge.svg)](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/secrets_check.yml)
[![Release](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/release.yml/badge.svg)](https://github.com/bartlouis1969/gpt_build_agent_project/actions/workflows/release.yml)
[![Docker Image](https://img.shields.io/badge/ghcr-image-blue?logo=docker)](https://ghcr.io/bartlouis1969/gpt_build_agent_project)
![Python](https://img.shields.io/badge/python-3.12-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

# EA Landing API

FastAPI-project met AI-generatie, feedback-, performance- en analytics-endpoints. Ontworpen om **lokaal** te draaien (zonder externe tokens), met volledige test- en lint-tooling.

## How to use

1. Installeer Python 3.12.x
2. (Optioneel) Maak een virtualenv aan
3. Installeer dependencies: `pip install -r requirements.txt`
4. Start de server: `uvicorn app.main:app --reload`

Zie verderop voor CLI-taken, endpoints en testinstructies.

## Inhoud

- [Features](#features)
- [Snel starten](#snel-starten)
- [CLI-taken](#cli-taken)
- [Development](#development)
- [Endpoints](#endpoints)
- [Tests en kwaliteit](#tests-en-kwaliteit)
- [Deploy en release](#deploy-en-release)
- [Licentie](#licentie)
- [Secrets & Variables](#secrets--variables)
- [Environments & Releases](#environments--releases)

## Features

- FastAPI met gescheiden publieke en protected routers.
- JWT-auth voor protected endpoints.
- Volledige testsuite met `pytest`.
- Typechecks (`mypy`), linting/formatting (`ruff`).
- GitHub Actions-workflows (lint/typecheck, optionele sync-jobs).
- Optionele release workflow op tags `v*`.

## Snel starten

```bash
# 1) Python 3.12.x
python --version

# 2) (Optioneel) virtualenv
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate

# 3) Dependencies
pip install -r requirements.txt

# 4) Run server (dev)
uvicorn app.main:app --reload
```


## Release & Run

Maak een release aan door te taggen:
```powershell
git tag v1.0.0
git push origin v1.0.0
```

Na de workflow staat je image op:

```
ghcr.io/bartlouis1969/gpt_build_agent_project:latest
ghcr.io/bartlouis1969/gpt_build_agent_project:v1.0.0
```

Lokaal draaien:

```bash
docker run -p 8000:8000 ghcr.io/bartlouis1969/gpt_build_agent_project:latest uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Healthcheck:

```text
GET http://127.0.0.1:8000/healthz
```

## CLI-taken

Met **Makefile**:

```bash
make test      # pytest
make lint      # ruff
make type      # mypy
make run       # uvicorn
make format    # black/isort via ruff-format (geconfigureerd)
make freeze    # requirements.txt updaten
make clean     # caches weg
```

Met **PowerShell** (laad tools):

```powershell
. .\tools.ps1
t   # tests
l   # lint
ty  # mypy
r   # run server
```

## Development

* VS Code gebruikt `.vscode/settings.json` om de `.venv` interpreter en ruff-format te forceren.
* Line endings: via `.gitattributes` worden LF-ends afgedwongen voor YAML/MD/Python.

## Endpoints

Publiek:

* `POST /ai/generate`
* `POST /analytics/signal-check`
* `GET  /download/...`
* `GET  /healthz`

Protected (Bearer):

* `POST /ai/feedback`
* `POST /analytics/performance`
* `GET/POST /ai/memory`

Dummy login om een token te krijgen:

```text
POST /token
username=admin
password=admin
```

## Tests en kwaliteit

```bash
ruff check . --fix --config ruff.toml
mypy . --config-file mypy.ini
pytest -q
pre-commit run -a
```

## Deploy en release

Maak een tag aan zoals `v1.0.0` en push:

```bash
git tag v1.0.0
git push origin v1.0.0
```

De release workflow draait tests, lint en typechecks en maakt automatisch een GitHub Release.

## Licentie

MIT

## Secrets & Variables

We beheren Actions **secrets** en **variables** automatisch via `scripts/set-secrets.ps1`.

### Vereiste secrets
- `OPENAI_API_KEY` (altijd vereist)

### Optionele finance (schakelbaar)
- `GOOGLE_SHEETS_TOKEN`
- `GOOGLE_SHEETS_ID`
- `NOTION_API_KEY`
- `NOTION_DATABASE_ID`

Zet repo **variable** `REQUIRE_FINANCE=true` om bovenstaande ook CI-verplicht te maken.

### Variables via `.env`
Gebruik `VAR_`-prefix in `.env`, bijv.:
```env
VAR_ENV=prod
VAR_REGION=eu-west
```

Het script maakt dan Actions variables `ENV=prod`, `REGION=eu-west`.

### Secrets/vars pushen

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/set-secrets.ps1 -Strict
# Finance óók verplicht:
# pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/set-secrets.ps1 -Strict -IncludeFinance
# Target environment:
# pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/set-secrets.ps1 -Strict -EnvName prod
```

> Vereist: GitHub CLI (`gh`) en ingelogd zijn: `gh auth login`.

## Environments & Releases

We gebruiken GitHub **Environments** met approvals en env-specifieke secrets.

### Triggers
- `vX.Y.Z-rcN`  → **staging**
- `vX.Y.Z`      → **production**
- Handmatig: Actions → `deploy` → kies `staging` of `production`.

### Vereiste (env-)secrets
Zet per environment in **Settings → Environments → (staging/production)**:
- `OPENAI_API_KEY`
- (optioneel finance) `GOOGLE_SHEETS_TOKEN`, `GOOGLE_SHEETS_ID`, `NOTION_API_KEY`, `NOTION_DATABASE_ID`

> Tip: gebruik `scripts/set-secrets.ps1 -EnvName staging|production` om secrets te pushen.

### Voorbeeld
```bash
git tag v1.0.0-rc1 && git push origin v1.0.0-rc1   # deploy naar staging (met approval)
git tag v1.0.0 && git push origin v1.0.0           # deploy naar production (met approval)
```
