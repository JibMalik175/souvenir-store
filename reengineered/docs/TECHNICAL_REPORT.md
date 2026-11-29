# Software Reengineering of the Souvenir Store POS

**Course project technical report**  
**Source system:** `yangzai/unit1-ca` Java Swing application  
**Reengineered implementation:** Python 3, SQLite, standard-library HTTP server  
**Submission deadline:** 1 December 2026  
**Group members:** `[Member 1 name and ID]`, `[Member 2 name and ID]`, `[Member 3 name and ID]`  
**Repository:** `[Private group repository URL to be added by the team]`

> Team completion required: replace every bracketed identity, repository, and signature field with verified group information. No member contributions or signatures can be inferred from the supplied files.

## Executive summary

This project reengineers the supplied desktop point-of-sale application into a small layered web application backed by SQLite. The legacy source is a Java Swing program whose managers combine domain rules, in-memory indexes, table models, file parsing, and persistence. The new implementation separates the HTTP presentation adapter, POS services, repository boundary, and database schema. A repeatable one-time migration imports the original sample files and reports inconsistent rows. Checkout is implemented as an atomic database transaction that updates inventory and member points together.

The retained workflows include product and category listing and creation, member and discount data migration, sale recording, stock deduction, member point accrual and redemption, and a recent-sales report. The new implementation uses only Python's standard library, so it has no third-party runtime dependencies. Eleven automated tests cover checkout, discounts, rollback, stock constraints, duplicate line consolidation, loyalty points, sample migration, and rerun safety.

The result is a course demonstration. The legacy source has capabilities that have not been fully reproduced in the new UI: authentication, vendor purchasing workflows, printer integrations, full membership/discount administration forms, and all report views. The APIs and services cover more than the browser forms currently expose. These gaps are recorded explicitly in the risk register and limitations; teams should not describe them as completed features.

## 1. Inventory analysis

### 1.1 Repository assets

The supplied checkout contains Java source under `src/`, JUnit-style tests under `test/`, plain text sample data under `data-sample/`, Eclipse/IntelliJ project metadata, shell and batch submission scripts, a bundled 7-Zip utility, and an existing Word report file in `submission/docs/report.doc`. There is no `.git` directory in the supplied workspace, so the local history and contributor commits cannot be inspected. The source README identifies the original public repository and instructs users to copy `data-sample` to a runtime `data` directory.

| Asset group | Examples | Status | Reengineering decision |
|---|---|---|---|
| Java application source | Swing panels; `StoreApplication`; managers; entities; printer classes | Active legacy baseline | Retain as evidence and regression reference; do not overwrite |
| Legacy tests | Entity and manager test classes in `test/` | Analyzed locally; fixtures contain member-like names and identifiers | Omitted from the public mirror to avoid publishing those values; target behavior is covered by `reengineered/tests/` |
| Sample records | Category, Products, Members, Discounts, Transactions, Storekeepers, vendor files | Active migration input | Preserve; migrate to normalized SQLite tables |
| IDE metadata | `.project`, `.classpath`, `.iml`, `.userlibraries`, `.idea/` | Environment-specific | Not required by new runtime; preserve for legacy inspection |
| Launch/build scripts | `submission.bat`, `submission.sh`, `submission/compile.bat` | Legacy-only | Not used by the Python implementation |
| Bundled archive utility | `tools/7z.exe`, `tools/7z.dll` | Packaging support | Not a runtime dependency |
| Existing report | `submission/docs/report.doc` | Unverified legacy artifact | Not treated as current project documentation |
| New application | `reengineered/pos/` | Active | Layered Python + SQLite implementation |
| New tests/docs | `reengineered/tests/`, `reengineered/docs/` | Active | Source-controlled deliverables |

### 1.2 Dependency map

```mermaid
flowchart LR
  Swing[Java Swing UI] --> Managers[Manager classes]
  Managers --> Entities[Domain entities]
  Managers --> Util[CSV/date utility]
  Managers --> FlatFiles[(data/*.dat files)]
  Managers --> SwingModels[AbstractTableModel]
  Checkout[CheckoutPanel] --> TransactionManager
  TransactionManager --> ProductManager
  TransactionManager --> MemberManager
```

Manager objects are instantiated in `StoreApplication` and passed into UI callbacks. Managers own both collection state and file I/O, with the Swing table model exposed to the presentation. The dependency direction therefore points from domain management toward UI table abstractions in addition to storage utilities.

### 1.3 Asset quality and risks

The source has no standard build descriptor in the workspace. The sample data uses positional comma-delimited rows without schema/version metadata. The legacy parser splits on commas, so fields containing commas cannot be represented safely. Product and transaction loaders silently skip or default some invalid data. The login data stores plaintext passwords. Java tests exist, but the repository cannot be executed here without first establishing the original build/runtime setup.

## 2. Document restructuring and recovered operation

The original program starts in `StoreApplication`. It validates a storekeeper using `StoreKeeperManager`, constructs a collection of manager instances from `data/*.dat`, creates Swing panels, and connects panel listeners to manager methods. `CheckoutPanel` obtains products, members, and discounts through callbacks; `TransactionManager` validates payment, redeems and awards points, deducts product quantities, and serializes transaction rows. The GUI displays table models directly exposed by manager classes.

The source files and sample records served as the authoritative operational documentation. This report and `README.md` now describe setup, layers, records, migration, and limitations. The reconstructed architecture is shown above and the target design below.

### Recovered modules

| Legacy module | Responsibility recovered |
|---|---|
| `gui/` | Login, checkout, catalog/inventory/member/discount forms, reports, dialogs |
| `category/` | Category entity and manager; category-code product grouping |
| `product/` | Product data, barcode/product indexes, low-stock selection, file storage |
| `customer/`, `customer/member/` | Public customer and members with loyalty points |
| `discount/` | Date/member criteria and percentage discounts |
| `transaction/` | Cart line aggregation, payment validation, sales, loyalty, inventory deduction |
| `vendor/` | Vendor list loaded from category-specific files |
| `storekeeper/` | Credential validation against sample storekeeper records |
| `printer/` | Receipt and adhesive label printing abstractions |
| `util/` | Delimited-field parsing, default parsing, date and currency formatting |

## 3. Reverse engineering findings

### 3.1 Domain model

```mermaid
classDiagram
  class Category { +id +name }
  class Product { +id +name +description +quantity +price +barcode +threshold +orderQuantity }
  class Member { +id +phone +points }
  class Discount { +code +description +start +period +percent +memberOnly }
  class Transaction { +id +date +subtotal +payment +redeemPoint +creditPoint }
  class TransactionItem { +quantity }
  class Vendor { +name +description }
  Category "1" --> "many" Product
  Transaction "1" --> "many" TransactionItem
  TransactionItem "many" --> "1" Product
  Transaction "0..1" --> Member
  Category "1" --> "many" Vendor
```

The old transaction flat file repeats a transaction identifier for each product line. A line stores transaction ID, product ID, customer/member ID, quantity, and date. Sale items do not snapshot the unit price, so historical totals cannot be recomputed reliably if product prices later change.

### 3.2 Detected code and data smells

| Finding | Evidence in legacy design | Consequence | Target treatment |
|---|---|---|---|
| God manager / mixed concerns | `ProductManager`, `TransactionManager` manage collections, file parsing/writes, rules, and Swing table models | Change to persistence can impact UI and rules together | Separate service, repository, and presentation boundaries |
| UI abstraction leaks into managers | `getTableModel()` returns `AbstractTableModel` from domain managers/entities | Domain code depends on Swing | HTTP adapter serializes repository/service output instead |
| Repeated CSV persistence logic | Each manager independently reads/writes files; shared `Util.splitCsv` is not quote-aware | Fragile parsing and inconsistent error handling | Standard-library CSV migration, SQL constraints, bound parameters |
| Money represented as `double` | Product and transaction values use floating-point arithmetic | Rounding can produce inconsistent totals | Integer cents in target schema and checkout service |
| Weak referential integrity | IDs and relationships are checked during loading; malformed rows may be skipped | Data loss and orphaned transaction data can be hidden | Foreign keys; explicit migration warnings |
| Credential exposure | Storekeeper records are plaintext name/password pairs | Credentials are not safe to expose or reuse | Legacy login not migrated; authentication is a known deployment blocker |
| Suspicious customer mapping | Transaction loader branches on `PUBLIC` but assigns `getMember("PUBLIC")`; other IDs map to public customer | Historical customer association is inverted | Migration maps `PUBLIC` to null and valid IDs to members; warns on unknown IDs |
| Inventory/payment partial failure | Transaction logic mutates points and stock in separate manager calls; catches stock errors and attempts partial deduction | Inconsistent sale state is possible | Atomic SQLite transaction; insufficient stock rejects and rolls back |
| Date handling ambiguity | Mutable static `SimpleDateFormat`, date-only persistence, end-of-day helper | Thread safety and boundary errors | ISO date strings for imported sales; further discount-date rules need characterization |
| Derived transaction values | Subtotal and discount/payment data are partly calculated in memory and not persisted | Historical receipts/reporting lose financial detail | Target schema persists subtotal, discount, total, cash, and point values for new sales |
| Identity/data limitations | Member `id` is phone; old samples have no database keys or unique constraints | Phone changes affect references; duplicates are possible | Phone retained as current member ID for legacy mapping; future stable IDs recommended |

### 3.3 Important behavior distinctions

Observed Java behavior awards one point per ten dollars of pre-discount subtotal and values one point at five dollars in the code constants. The point redemption clamp compares point count to a currency amount before later multiplying by the point value; that mismatch is a likely defect. Target checkout caps points by remaining amount due, applies the highest date-valid discount, restricts member-only discounts to members, and preserves the `MEMBER_FIRST`/`MEMBER_SUBSEQ` point-marker rules. The first completed member purchase initializes points instead of retaining the legacy `-1` sentinel. The service accepts an explicit discount percentage for controlled demonstrations; otherwise it calculates the eligible discount.

## 4. Code restructuring

### 4.1 Refactorings implemented

1. **Extracted presentation from rules.** New request handling and HTML live in `pos/web.py`; checkout/business rules live in `pos/services.py`. The service can be called and tested without starting a browser.
2. **Introduced a relational repository boundary.** `pos/repositories.py` performs read-side listing and isolates query access from the HTTP handler. `pos/database.py` owns connection lifetime and schema initialization.
3. **Replaced floating point persistence with integer minor units.** The product and sale schema uses integer cents. Checkout computes and persists the full sale in one SQL transaction.
4. **Replaced load-time silent coercion with an explicit migration.** `pos/migrate.py` handles legacy data in one operation and reports skipped/adjusted rows; reruns against populated databases are refused.
5. **Centralized checkout validation.** Quantity, product, member, stock, points, and payment checks are performed before the sale commit. Any exception rolls back sale, points, and inventory together.

These are project-wide refactorings. The team must assign each member at least three distinct refactoring entries they personally performed and can explain. Do not claim individual work from this automatically generated project record.

### 4.2 Refactoring log template

| Member (name/ID) | Refactoring 1: before → after, files, reason | Refactoring 2: before → after, files, reason | Refactoring 3: before → after, files, reason | Owned deliverable | Signature/date |
|---|---|---|---|---|---|
| `[Member 1]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Phase/output]` | `[Sign]` |
| `[Member 2]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Phase/output]` | `[Sign]` |
| `[Member 3, if applicable]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Complete with actual work]` | `[Phase/output]` | `[Sign]` |

## 5. Data restructuring

### 5.1 Target schema

```mermaid
erDiagram
  CATEGORY ||--o{ PRODUCT : groups
  CATEGORY ||--o{ VENDOR : supplies
  MEMBER ||--o{ SALE : makes
  SALE ||--|{ SALE_ITEM : contains
  PRODUCT ||--o{ SALE_ITEM : sold_as
  CATEGORY { TEXT id PK TEXT name }
  PRODUCT { TEXT id PK TEXT category_id FK TEXT name INTEGER quantity INTEGER price_cents TEXT barcode }
  MEMBER { TEXT id PK TEXT name TEXT phone INTEGER points }
  DISCOUNT { TEXT id PK TEXT description TEXT start_date INTEGER duration_days INTEGER percent TEXT applies_to }
  VENDOR { TEXT id PK TEXT name TEXT description TEXT category_id FK }
  SALE { INTEGER id PK TEXT member_id FK TEXT sold_at INTEGER subtotal_cents INTEGER discount_cents INTEGER total_cents INTEGER cash_cents INTEGER points_redeemed INTEGER points_earned }
  SALE_ITEM { INTEGER sale_id PK FK TEXT product_id PK FK INTEGER quantity INTEGER unit_price_cents }
```

The schema normalizes category, product, member, discount, vendor, sale, and sale-line records. Sale lines snapshot their unit price. Products reference categories; sales optionally reference a member; sale lines reference both sale and product. Checks enforce nonnegative inventory and money and positive sale-line quantity. Barcode and member phone fields are unique.

### 5.2 Migration procedure

Run `python -m pos.migrate --source ../data-sample --database data/pos.sqlite3` from `reengineered/`. The importer uses Python's CSV reader, maps `PUBLIC` transactions to a null member, maps valid member phone IDs to member records, groups repeated transaction rows under one sale, preserves historical transaction IDs/dates, converts product prices to cents, and prints counts and row warnings. Historical sale monetary totals cannot be recovered from the old transaction file because it contains no payment, discount, or price snapshots; migration therefore derives subtotal from current product prices and marks cash equal to subtotal. These values are estimates, not audited historical amounts.

The importer rejects non-empty databases, so take a backup before any manual changes and choose a new destination for another import. It is not a general database upgrade tool.

Sample migration result: 5 categories, 10 products, 11 members, 5 discounts, 20 vendors, 3 sales, and 4 sale lines imported with no warnings. Storekeeper credentials were intentionally not imported because the legacy file contains plaintext passwords.

The public repository substitutes synthetic member names and identifiers in the sample member and transaction files. Transaction references remain consistent with those synthetic IDs. The legacy storekeeper credential file and generated SQLite database are not included in the public repository; recreate the database through the migration command.

The original Java test directory is also omitted from the public mirror because its test fixtures include member-like names and identifiers. The reengineered Python tests are included and pass independently.

## 6. Forward engineering

### 6.1 Target architecture

```mermaid
flowchart TB
  Browser[Browser UI / JSON client] --> HTTP[HTTP presentation adapter]
  HTTP --> Service[POS application service]
  Service --> Repo[Repository boundary]
  Repo --> DB[(SQLite relational database)]
  Migrator[Legacy migration utility] --> DB
  Service --> Rules[Checkout, stock, payment and loyalty rules]
```

### 6.2 Technology rationale

| Choice | Rationale |
|---|---|
| Python 3 | Concise implementation suited to a short reengineering project; standard library enables a reproducible local demo without package downloads |
| SQLite | Relational database with foreign keys, transactions, and no separate server process; fits a single-machine classroom demonstration |
| `http.server` and JSON | Provides a thin browser/UI and API adapter without introducing a framework dependency; intentionally limited to a local demo |
| `unittest` | Built-in automated test runner; tests can execute in a clean Python installation |
| Integer cents | Avoids floating-point persistence and makes arithmetic deterministic at the currency minor-unit level |
| Repository + service separation | Keeps persistence queries and application rules out of the HTTP handler, making the core logic directly testable |

### 6.3 Legacy-to-target mapping

| Legacy component | Target component |
|---|---|
| Swing panels and listener interfaces | `pos/web.py` HTML and JSON routes |
| `ProductManager`, `CategoryManager`, etc. | `POSService` plus `Repository` read operations |
| Domain manager file load/store methods | `Database` and SQLite schema |
| `Util.splitCsv` | `csv.reader` in one-time `migrate.py` |
| `TransactionManager.addTransaction` | `POSService.checkout` atomic transaction |
| `data-sample/*.dat` | `migrate.py` → normalized `data/pos.sqlite3` |
| Swing `AbstractTableModel` | JSON list responses rendered by browser tables |
| Printer interfaces and receipt dialog | Not yet carried forward; recorded as a limitation |
| Storekeeper plaintext login | Not migrated; secure authentication is required before non-local deployment |

## 7. Risk analysis and testing

### 7.1 Risk register

| Risk | Likelihood | Impact | Mitigation / status |
|---|---|---|---|
| Legacy sample data contains malformed or orphaned rows | Medium | High | Importer validates references, skips invalid rows with warnings; review warnings before accepting migration |
| Historical totals are reconstructed using current product price | High | Medium | Explicitly label as estimates; do not use imported sales for financial reconciliation |
| Discount date boundary behavior differs from the legacy calendar helper | Medium | Medium | Service uses inclusive ISO-date duration checks; add characterization cases around expiry dates if exact legacy parity is required |
| Login is absent in target demo | High for network deployment | High | Bind to localhost by default; do not deploy beyond demo; add salted password hashes, roles, and session controls first |
| Vendor purchasing and printer paths are not ported | High | Medium | Document as incomplete; assess scope with instructor and implement if functionality preservation requires it |
| Concurrency during checkout | Low for local demo | High | `BEGIN IMMEDIATE`, SQLite constraints, inventory checks, one atomic commit; load test before multi-terminal use |
| Duplicate/unknown member phone IDs | Medium | Medium | Unique constraints and warnings; manual reconciliation required if data violates uniqueness |
| Missing group identity, signatures, and private repository URL | High until completed | High | Team fills cover fields and distribution table, commits individual work, and verifies private remote |
| Original Java tests cannot run in this workspace | Medium | Medium | Preserve them; establish JDK/JUnit build before claiming legacy regression execution |

### 7.2 Automated test evidence

Executed from `reengineered/` with `python -m unittest discover -s tests -v` on 29 November 2026: **11 tests passed**. The tests verify successful member checkout updates stock and awards points, insufficient stock has no partial effect, insufficient payment rolls back, duplicate cart lines combine, point redemption is capped at the amount due, highest eligible discount selection and first-purchase point initialization, low-stock reporting/restocking, member and discount creation, non-colliding product IDs after deletion, and migration imports sample products/sales while refusing a duplicate import. This is functional test evidence for implemented scope; it does not establish complete parity with every Swing workflow.

## 8. Team work distribution and sign-off

Every member must replace the placeholders below with their own verified tasks. Each student needs at least three major refactorings documented in the previous log and ownership of at least one phase deliverable. Each member must review, understand, and be able to modify the code they claim.

| Member name and student ID | Phase deliverables owned | Individual refactorings (minimum 3) | Evidence / commits | Signature |
|---|---|---|---|---|
| `[Member 1]` | `[Inventory/documentation/etc.]` | `[List three actual changes]` | `[Commit hashes]` | `[Sign]` |
| `[Member 2]` | `[Data/code/testing/etc.]` | `[List three actual changes]` | `[Commit hashes]` | `[Sign]` |
| `[Member 3, if applicable]` | `[Forward engineering/slides/etc.]` | `[List three actual changes]` | `[Commit hashes]` | `[Sign]` |

## 9. Conclusion and remaining work

The reengineered application establishes a clearer separation between web presentation, application rules, data access, and persistence. A relational schema enforces core references, and checkout now commits stock, sale lines, and loyalty updates atomically. The importer provides a traceable path from the original sample files and highlights data that needs human review.

Before submission, the group must complete its real names, IDs, signatures, private repository URL, and per-member refactoring and commit evidence. The team should also decide whether remaining printer, authentication, vendor purchasing, and report-screen behavior falls within the instructor's functional preservation expectation, then either implement and verify it or disclose it during presentation.
