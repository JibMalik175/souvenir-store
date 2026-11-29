# Reengineered Souvenir Store POS

Layered, dependency-free Python 3 POS backed by SQLite. The implementation keeps the original catalog, inventory, member, discount-record, vendor, checkout, and transaction-reporting concepts while replacing Swing/file persistence with an HTTP presentation adapter, service layer, repository, and normalized relational schema.

## Run

From this directory, import the supplied sample data once and start the app:

```powershell
python -m pos.migrate --source ../data-sample --database data/pos.sqlite3
python -m pos.web
```

Open `http://127.0.0.1:8000`. For tests: `python -m unittest discover -s tests -v`.

The migration prints row counts and any skipped or repaired source rows. It refuses to import into a populated database to avoid duplicate or mixed datasets. The default server binds to localhost. Configure database path and host/port in `pos.web.serve` for a different environment.

The JSON API exposes categories, products, members, discounts, vendors, low-stock products, restocking, sale lines, and a summary report. POST endpoints create categories, products, members, and discounts, restock selected product IDs, and complete checkout.

## Layout

* `pos/web.py` is the browser and JSON presentation adapter.
* `pos/services.py` contains application rules and atomic checkout.
* `pos/repositories.py` is the read-side repository boundary.
* `pos/database.py` owns SQLite schema and connections.
* `pos/migrate.py` translates legacy comma-delimited files to normalized tables.

Money is stored as integer cents. Checkout deducts stock, writes sale items, and updates member points in a single SQLite transaction. SQL parameters are bound. The legacy system used a member phone as its former identifier; the public sample fixture replaces names and identifiers with synthetic values and keeps transaction references aligned. See `docs/TECHNICAL_REPORT.md` for the full reverse-engineering and reengineering record.

## Known limitations

The original desktop login stores plaintext passwords and is not carried into the demo; the new server binds to localhost and has no production authentication. Receipt and label printing, the vendor purchasing-order workflow, full member/discount management screens, and complete legacy report views require further UI work. Discount eligibility runs in the service layer; checkout can also accept an explicit percentage for demonstrations. This is a course demonstration, not a production payment system.
