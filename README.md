# acord-filler

Fills an ACORD 125 PDF template with randomly generated, realistic US data — agency, applicant, FEIN, and 1–4 premises locations.

## Requirements

- Python 3.10+
- [Poetry](https://python-poetry.org/docs/#installation)

## Quick start

```bash
# 1. Install dependencies
cd acord-filler
poetry install

# 2. Copy your template into this folder (or pass path explicitly)
cp /path/to/acord-template.pdf .

# 3. Run — generates acord-filled-YYYY-MM-DD.pdf in the current directory
poetry run acord-filler

# Custom template path and output name
poetry run acord-filler path/to/acord-template.pdf -o my-output.pdf

# Reproducible output (same data every time)
poetry run acord-filler --seed 42
```

## What gets populated

| Field | Source |
|---|---|
| Agency name | Random company + insurance suffix |
| Date | Today's date |
| Applicant name | Random company name |
| Applicant mailing address | Random US address |
| FEIN | Random XX-XXXXXXX |
| Locations (1–4) | Random US addresses; Loc # and Bld # set sequentially |

All other fields are left blank.