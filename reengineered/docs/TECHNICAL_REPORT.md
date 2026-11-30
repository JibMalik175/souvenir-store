# Software Reengineering of the Souvenir Store POS

**Technical report**  
**Legacy baseline:** Java Swing POS from yangzai/unit1-ca  
**Target:** Python 3, SQLite, and a standard-library HTTP server  
**Team members:** Jibran Malik (i222517), Muhammad Talha (i228798), Agha Ahsan (i211117)  
**Test run:** 29 November 2026, 11 tests passed

### Project team

| Member | Student ID |
|---|---|
| Jibran Malik | i222517 |
| Muhammad Talha | i228798 |
| Agha Ahsan | i211117 |

This report records project-level engineering work. Individual task ownership, personal refactoring logs, and member signatures should reflect the work each student actually completed.

## Executive summary

This report records the reengineering of a Java Swing point-of-sale application into a small layered web application backed by SQLite. The original system mixes user interface components, business rules, collection management, and flat-file persistence inside manager classes. The reengineered version separates the HTTP presentation adapter, POS service, repository, database connection/schema, and legacy-data migration utility.

The implementation preserves the core catalog, inventory, member, discount, checkout, loyalty, and sales-summary concepts. Checkout now validates a sale and performs inventory, sale-line, and member-point changes in a single database transaction. The migration utility converts sample data files into relational records and reports inconsistent rows. Money is represented in integer cents in the target database.

The automated test run completed successfully: 11 tests passed and none failed. That result demonstrates the tested target behaviors; it does not establish full functional parity with every legacy screen. Authentication, vendor purchasing, printing, and several legacy report and administration screens remain incomplete and are documented as limitations.

### Measured project outcomes

| Measure | Result | Evidence |
|---|---:|---|
| Legacy Java source files inventoried | 40 | Source tree inventory |
| Main target Python modules | 5 | HTTP, service, repository, database, migration modules |
| Target relational tables | 8 | SQLite schema |
| Reengineered automated tests | 11 / 11 passed | Test run on 29 November 2026 |
| Sample rows imported | 58 | 5 categories, 10 products, 11 members, 5 discounts, 20 vendors, 3 sales, 4 sale lines |

The imported row total is a count of records across those entity groups, not a claim that the original flat-file data is complete or financially audited.

## 1. Scope and method

The work follows the six phases of a software reengineering process: inventory analysis, document restructuring, reverse engineering, code restructuring, data restructuring, and forward engineering. Risk analysis and testing are treated as continuous activities across the phases.

The supplied Java source and sample records were inspected to identify modules, data formats, workflows, and dependencies. The recovered behavior was compared with the new service and migration implementation. The target test suite was then executed with Python unittest from the reengineered project directory. No performance or security certification is claimed; this is a local classroom demonstration.

## 2. Inventory analysis

### 2.1 Asset inventory

The inspected checkout contains 40 Java source files, 11 legacy sample-data files, a legacy Java test tree, IDE metadata, shell and batch launch/build scripts, a bundled 7-Zip utility, and an old Word report. The reengineered application contains five main Python modules, a test module, a README, and this technical report. Generated database files and user-specific runtime data are not treated as source assets.

| Asset group | Examples | Status | Reengineering decision |
|---|---|---|---|
| Java application source | Swing panels, StoreApplication, managers, entities, printers | Active legacy baseline | Retain as behavior and architecture evidence |
| Legacy Java tests | Entity and manager tests under test/ | Existing regression reference | Analyze fixtures; target behavior is exercised by the Python suite |
| Sample records | Categories, products, members, discounts, transactions, vendors | Migration input | Import into normalized SQLite tables |
| IDE metadata | Eclipse and IntelliJ project files | Environment-specific | Keep for legacy inspection; not required by target runtime |
| Build and launch scripts | Batch and shell scripts | Legacy-only | Not used by the Python implementation |
| Bundled 7-Zip utility | Executable and library | Packaging support | Not a target runtime dependency |
| Existing Word report | submission/docs/report.doc | Unverified legacy artifact | Not used as the current technical specification |
| Target application | pos/web.py, services.py, repositories.py, database.py, migrate.py | Active | Use as the forward-engineered application |
| Target tests and documentation | tests/test_pos.py, README.md, docs/ | Active | Maintain as project verification and explanation |

### 2.2 Legacy dependency structure

![Figure 1. Legacy POS dependencies](figures/legacy_architecture.png)

The application starts in StoreApplication, which creates manager instances and Swing panels. UI callbacks call manager methods. Managers combine collection state, business operations, flat-file reads and writes, and Swing table-model access. This means business managers depend on both storage utilities and presentation abstractions.

### 2.3 Inventory findings and risks

The legacy checkout has no standard build descriptor in the supplied project. Its records are positional comma-delimited text without schema versions. The parser is not quote-aware, so commas in a field can corrupt row boundaries. Some loaders skip or default malformed values. The storekeeper sample file contains plaintext credentials. These findings informed the migration design, the explicit omissions from the target, and the risk register in Section 8.

## 3. Document restructuring

The source files and sample records were the available operational evidence. The restructured project documentation now explains how the application starts, which modules own each responsibility, how legacy data is migrated, what the target schema stores, how to run the application and tests, and which capabilities remain incomplete.

The recovered startup sequence is: validate a storekeeper, read flat files into manager objects, create Swing panels, connect callbacks to manager methods, and display manager-provided table models. During checkout, the cart is validated, payment and loyalty rules are applied, inventory is deducted, and transaction rows are written to flat files.

| Legacy module | Recovered responsibility |
|---|---|
| gui | Login, checkout, catalog, inventory, member, discount, and report screens |
| category | Category records and category-code product grouping |
| product | Product data, barcode lookup, stock thresholds, and file persistence |
| customer and customer.member | Public customer and member loyalty points |
| discount | Date and member eligibility with percentage reductions |
| transaction | Cart aggregation, payment, sale recording, loyalty, and stock deduction |
| vendor | Vendor lists grouped by category |
| storekeeper | Credential validation from sample records |
| printer | Receipt and adhesive-label printing abstractions |
| util | Delimited parsing and date/currency helpers |

## 4. Reverse engineering findings

### 4.1 Recovered domain model

![Figure 2. Recovered legacy domain relationships](figures/legacy_domain.png)

The transaction file repeats a transaction identifier for each item. Each row stores a transaction ID, product ID, customer/member ID, quantity, and date. It does not preserve the unit price used at sale time or the amount tendered. Historical financial totals therefore cannot be independently reconstructed after product prices change.

### 4.2 Code and data smells

| Finding | Legacy evidence | Effect | Target treatment |
|---|---|---|---|
| God managers and mixed concerns | ProductManager and TransactionManager combine rules, collections, file I/O, and table models | UI, persistence, and business changes are coupled | Separate service, repository, database, and HTTP responsibilities |
| Presentation leaks into domain managers | Managers expose Swing AbstractTableModel objects | Domain layer depends on Swing | HTTP adapter returns JSON and HTML views |
| Repeated fragile CSV handling | Managers duplicate file operations; splitCsv is not quote-aware | Inconsistent parsing and error handling | Centralize one-time import through Python csv.reader |
| Floating-point money | Java code uses double for prices/totals | Rounding differences can accumulate | Persist currency as integer cents |
| Weak referential integrity | File loaders validate IDs inconsistently | Orphans and skipped rows can go unnoticed | Foreign keys, uniqueness constraints, and migration warnings |
| Plaintext credentials | Storekeeper records contain passwords | Credentials are unsafe to expose or reuse | Do not migrate the legacy login data; authentication remains a deployment blocker |
| Customer mapping ambiguity | PUBLIC and member IDs are handled inconsistently in transaction loading | Historical sale ownership can be inverted | Map PUBLIC to null; map known member IDs to member rows |
| Partial checkout updates | Stock, points, and transactions can be mutated across manager calls | Failure may leave an incomplete sale | One SQLite transaction with rollback on failure |
| Date boundary ambiguity | Mutable SimpleDateFormat and end-of-day helper | Thread-safety and expiry-boundary risks | Store ISO dates and test eligibility in service logic |
| Missing sale snapshots | Old transaction rows omit sale price/payment detail | Historical totals are not auditable | Store unit-price snapshots and sale totals for new checkouts |

### 4.3 Behavior recovered and corrected

The Java implementation awards loyalty points from the pre-discount subtotal and defines a fixed currency value for each redeemed point. The legacy redemption clamp appears to compare point count with a currency amount before applying the point value; this is treated as a likely defect. The new service caps redemption against the remaining amount due, selects the highest eligible date-valid discount, and applies member-only discounts only to member sales. The first completed member purchase initializes points rather than carrying forward the legacy negative sentinel. These are behavior decisions, not claims of byte-for-byte parity; they should be confirmed against instructor expectations if exact legacy equivalence is required.

## 5. Code restructuring

### 5.1 Refactoring record

| Refactoring | Before | After | Reason and effect |
|---|---|---|---|
| Extract application service | Checkout rules mixed into UI callbacks and managers | POSService.checkout centralizes validation and sale rules | Service can be tested without starting the UI |
| Introduce repository and database boundary | Managers read files and expose UI table models | Repository handles read queries; Database owns connections/schema | Reduces coupling between presentation, rules, and persistence |
| Replace file persistence with relational persistence | Separate positional files with weak relationship checks | SQLite tables, foreign keys, uniqueness and check constraints | Makes relationships explicit and rejects invalid writes |
| Make checkout atomic | Stock, points, and transaction updates can fail independently | Sale, items, inventory, and loyalty changes commit or roll back together | Prevents partial sale state on tested failures |
| Use integer minor currency units | Currency stored/calculated with floating-point values | Price and totals stored as integer cents | Avoids floating-point storage and provides repeatable arithmetic |
| Isolate import and validation | Loading occurs implicitly in manager construction | One-time migrate command parses, validates, reports, and refuses populated targets | Makes data conversion observable and reruns safer |

### 5.2 Target module responsibilities

| Module | Responsibility |
|---|---|
| pos/web.py | HTTP routes, HTML page, JSON input/output, local server startup |
| pos/services.py | Checkout, discounts, inventory, member points, administration and reporting rules |
| pos/repositories.py | Read-side listing and query operations |
| pos/database.py | SQLite schema, connection lifecycle, and transaction configuration |
| pos/migrate.py | Legacy flat-file import, row validation, ID mapping, and import summary |
| tests/test_pos.py | Service and migration tests using temporary databases and fixtures |

This is a project-level refactoring record. It describes changes present in the codebase and does not assign individual authorship.

## 6. Data restructuring

### 6.1 Target relational model

![Figure 3. Normalized SQLite relationships](figures/target_erd.png)

The schema contains category, product, member, discount, vendor, sale, sale_item, and storekeeper tables. Products reference categories; vendors may reference categories; sales optionally reference a member; sale items reference both their sale and product. Sale items store the unit price snapshot. Foreign keys protect relationships, unique constraints protect barcodes and member phone IDs, and check constraints protect inventory and currency values.

### 6.2 Migration and data quality

From the reengineered directory, the import command is:

    python -m pos.migrate --source ../data-sample --database data/pos.sqlite3

The migration uses Python's CSV parser, converts product prices to cents, maps PUBLIC transactions to a null member, maps known member identifiers to member rows, groups repeated transaction rows under a sale, and emits row-level warnings. The importer refuses to write into a populated database to avoid silently merging or duplicating data.

The sample import result recorded by the project is 5 categories, 10 products, 11 members, 5 discounts, 20 vendors, 3 sales, and 4 sale lines, with no warnings. The old transaction data lacks payment, discount, and unit-price snapshots. Imported monetary values are therefore estimates based on current product prices and must not be used for financial reconciliation. Plaintext storekeeper passwords are not imported.

The public mirror uses synthetic member names and IDs in its sample member and transaction records. The credential file, generated SQLite database, and legacy Java test directory containing member-like values are excluded from the public mirror. The sample transaction references remain aligned with the synthetic member identifiers.

## 7. Forward engineering

### 7.1 Target architecture and request flow

![Figure 4. Reengineered layered architecture](figures/target_architecture.png)

![Figure 5. Atomic checkout flow](figures/checkout_flow.png)

The browser is a thin presentation layer. It sends requests to the standard-library HTTP adapter. The adapter parses requests and invokes the POS service. The service applies business rules and uses repository/database operations. The migration utility is a separate import path into the same SQLite schema. Checkout uses a write transaction so sale, sale lines, stock changes, and member points are committed as one unit.

### 7.2 Technology decisions

| Choice | Rationale | Trade-off |
|---|---|---|
| Python 3 | Concise, familiar implementation with a built-in test framework | Dynamic typing needs disciplined validation and tests |
| SQLite | Relational constraints and transactions without a separate server | Suitable for a local demonstration, not a multi-terminal production deployment without further design |
| Standard-library HTTP server | Avoids package installation and keeps the presentation adapter small | Less routing, security, and production support than a full web framework |
| unittest | Available in a clean Python installation | Small suite does not replace broader end-to-end and legacy characterization tests |
| Integer cents | Deterministic currency representation | Values must be converted at display/input boundaries |
| Service plus repository separation | Keeps core rules independently callable and limits persistence leakage | Current repository is a lightweight boundary, not a full ORM |

### 7.3 Legacy-to-target mapping

| Legacy component | Target component | Status |
|---|---|---|
| Swing panels and listeners | pos/web.py HTML and JSON routes | Core checkout/catalog paths implemented; not every screen reproduced |
| ProductManager and CategoryManager | POSService with repository reads | Core product/category operations represented |
| Manager file loading and saving | Database and SQLite schema | Replaced for target workflows |
| Util.splitCsv | csv.reader in migrate.py | Replaced by one-time migration parser |
| TransactionManager.addTransaction | POSService.checkout | Atomic target transaction |
| data-sample flat files | migrate.py into normalized SQLite | Migration implemented |
| Swing AbstractTableModel | JSON list responses and browser tables | Replaced for available screens |
| Printer interfaces and receipt dialog | No target equivalent | Not implemented |
| Storekeeper plaintext login | No target equivalent | Not migrated; authentication is required before non-local deployment |
| Vendor purchasing workflow | No complete target workflow | Not implemented |
| Full legacy report screens | Partial summary/report endpoint | Not fully implemented |

## 8. Risk analysis and testing

### 8.1 Risk register

| Risk | Likelihood | Impact | Mitigation or status |
|---|---|---|---|
| Malformed or orphaned legacy rows | Medium | High | Import validates references and reports skipped or repaired rows; review warnings before accepting data |
| Imported historical sale totals are estimates | High | Medium | Mark totals as estimates; never use for accounting reconciliation |
| Discount expiry semantics differ at date boundaries | Medium | Medium | Target uses inclusive date rules; add characterization tests if exact parity is required |
| Authentication is absent | High outside local demo | High | Bind to localhost; do not expose to a network until password hashing, sessions, and roles are implemented |
| Vendor ordering and printing are absent | High | Medium | Documented as incomplete; implement if required by the accepted scope |
| Concurrent checkout load | Low for local demo | High | SQLite write transaction and constraints; concurrency/load testing remains future work |
| Legacy Java suite cannot be executed from current setup | Medium | Medium | Establish the expected JDK/JUnit build before claiming legacy regression comparison |
| Historical totals lack source fields | High | Medium | Preserve provenance and label reconstructed amounts as estimates |

### 8.2 Test execution record

The requested test run was executed from the reengineered directory on 29 November 2026 using:

    python -m unittest discover -s tests -v

**Result: 11 tests run, 11 passed, 0 failures, 0 errors.** The run completed in 0.943 seconds. This is test evidence for the reengineered Python scope only. The original Java/JUnit test suite was not run as part of this command.

| Test area | Tests | Result |
|---|---:|---|
| Checkout, payment, discounts, and loyalty | 7 | 7 passed |
| Inventory and catalog behavior | 2 | 2 passed |
| Member and discount validation | 1 | 1 passed |
| Legacy data migration | 1 | 1 passed |
| **Total** | **11** | **11 passed** |

![Figure 6. Automated test results by behavior area](figures/test_results.png)

The tests cover successful member checkout with stock deduction and point accrual; rollback on insufficient payment; rejection of insufficient inventory without partial mutation; discount selection and first-purchase point initialization; duplicate cart-line consolidation; atomic point redemption and redemption caps; low-stock reporting and restocking; member/discount validation; non-colliding product ID generation after deletion; and sample migration with duplicate-import refusal.

### 8.3 Verification limits

The tests focus on service and migration behavior. They do not verify every browser route, every legacy Swing workflow, production security, concurrent multi-terminal traffic, receipt/label printers, or all possible malformed data combinations. No claim of exhaustive parity or production readiness is made.

## 9. Conclusion

The six reengineering phases produced an inventory and recovered module map, updated technical documentation, identified legacy code and data smells, introduced a service/repository/database separation, normalized flat-file data into a relational schema, and delivered a local web-based implementation. The strongest measured result in this report is the test run: 11 of 11 target tests passed. Architecture and data flow are now explicit, and checkout changes are atomic under the tested failure cases.

The implementation remains a demonstration rather than a complete operational replacement. Authentication, vendor purchasing, printer integrations, and full legacy report/administration screens have not been carried forward. Historical financial totals created by migration are estimates. These limitations should be stated when demonstrating the software and addressed before any real store deployment.

## References

1. Legacy source repository supplied for the project: https://github.com/yangzai/unit1-ca
2. Reengineered source modules and test suite in this project: pos/ and tests/test_pos.py
