param([int]$Port = 8010)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv")) {
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
if (-not (Test-Path "data\kos_hidup.db")) {
  if (Test-Path "data\kos_hidup.db.gz") {
    .\.venv\Scripts\python.exe scripts\prepare_db.py
  } else {
    .\.venv\Scripts\python.exe -m etl.build
  }
}
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port $Port
