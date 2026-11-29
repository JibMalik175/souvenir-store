# Souvenir Store POS

This repository contains the supplied Java Swing POS system and its reengineered Python 3 and SQLite implementation.

## Run the reengineered application

From `reengineered/`, run:

```powershell
python -m pos.migrate --source ../data-sample --database data/pos.sqlite3
python -m pos.web
```

Open `http://127.0.0.1:8000`. Run the automated tests with `python -m unittest discover -s tests -v`.

## Project files

- `src/` and `data-sample/` contain the legacy Java application and migration inputs. The target tests are in `reengineered/tests/`.
- `reengineered/pos/` contains the layered application, SQLite schema, and migration utility.
- `reengineered/docs/TECHNICAL_REPORT.md` documents the six reengineering phases, architecture, risks, and team contribution templates.
- `reengineered/output/` contains the presentation slides.

The sample member names and identifiers are synthetic. The legacy storekeeper credential file is omitted from this public repository.
