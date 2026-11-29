# NovaTech Institutional Analytics

**Power BI portfolio · v1.0 · Synthetic data**

NovaTech Solutions is a fictional B2B provider of trading infrastructure. Its leadership needs one place to see how institutional accounts contribute to profitability. The project replaces a workflow based on separate SQL queries with two Power BI reports. Users can start with **Net Company PnL** and drill down to institutions, accounts and products.

| Question | Where to start |
| --- | --- |
| Which institutions drive company PnL, and how has contribution changed? | Client Performance → expand a client to its accounts |
| Which products explain a client’s contribution? | Product Detail → expand client, account, product type and product |
| Is the portfolio meeting its targets? | OKR Tracking → choose a 6-, 12- or 18-month period |
| What changed after minimum fees, volume rebates and partner credits? | Monthly Billing → choose one year and any relevant months |
| Which accounts are live or archived? | Client Lifecycle → filter account status and brand |

The **Backend Report** has dedicated Client Performance, Product Detail and OKR Tracking pages. Its operational views include owner and service-model filtering and a risk-book breakdown. Both reports use the same TMDL semantic-model source.

## Run the project

Python 3.11 or newer is sufficient for the data, generator and default tests. Windows and a current Power BI Desktop build are required to open the reports.

1. Clone this repository or extract the GitHub source archive. Keep the two report folders and the model folder together under `powerbi/`.
2. Open [NovaTech.pbip](powerbi/NovaTech.pbip) for the main report, or [NovaTech Backend.pbip](powerbi/NovaTech%20Backend.pbip) for operations.
3. If your Desktop build exposes PBIP and enhanced PBIR as preview features, enable them under **Options → Preview features** and restart. Use **Home → Refresh** to load the embedded fixtures on first open. The default model needs no local path, credentials or service connection.
4. Follow the [Desktop acceptance checks](docs/desktop-verification.md). They include DAX queries and benchmark results calculated independently from the CSVs.

Microsoft documents the [Power BI project structure](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), [enhanced report format](https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format), and [relative report-to-model references](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report).

### Regenerate and test

From the repository root:

```sh
python src/generate_data.py
python src/build_powerbi.py
python -m unittest discover -s tests -v
```

To use a different seed, generate a separate fixture folder with `--seed 42 --out path/to/data`. Pass the same path to `build_powerbi.py --data path/to/data --out path/to/powerbi`. The default regression suite compares the committed fixture and project to seed `68421`. For external CSV development, set the Power Query `DataFolder` parameter to the absolute path to the new CSV directory and refresh both reports. The parameter is empty in the source project.

### Repository layout

| Path | Contents |
| --- | --- |
| [data/](data/) | 13 checked-in synthetic CSVs |
| [src/](src/) | Deterministic data generator, Power BI build and optional JSON schema validator |
| [powerbi/](powerbi/) | Two PBIP entry points, two enhanced PBIR reports, one TMDL semantic model |
| [tests/](tests/) | SQLite reconciliation and static Power BI project tests |
| [docs/](docs/) | Project brief, architecture, dictionaries, business rules and Windows acceptance checks |

## How the model handles accounting boundaries

- Daily operating PnL is commission plus spread contribution less servicing cost. Prime and Core are the company scope. The All Brands bookmark opens comparison views while the company KPI keeps its defined scope.
- The account and product facts reconcile on additive metrics. Balance snapshots live only on the account fact and use the latest selected calendar date.
- Billing is determined at account-month grain. A single owner account per client-month receives any prorated minimum fee. Volume rebates and partner credits roll up from the computed account-month ledger.
- Active Clients is a distinct client count. At least one eligible account must have positive equity on the selected day and a qualifying activity event during the preceding 28 calendar days, including that day.

Read the [project brief](docs/project-brief.md), [architecture and technical challenges](docs/architecture.md), [data dictionary](docs/data-dictionary.md), [metric dictionary](docs/metric-dictionary.md), and [fictional business rules](docs/business-rules.md).

## Verification status

The committed sample passed 22 Python tests, including exact account/product reconciliation, invoice math, balance snapshots, fixture reproduction and semantic-model reference checks. Separately, 102 schema-bearing Power BI JSON project files passed validation using Microsoft’s published schemas. The Windows Desktop import, TMDL deserialization by the Power BI engine, DAX evaluation, refresh and rendering still require the [Desktop acceptance checks](docs/desktop-verification.md).

## Data provenance and confidentiality

NovaTech Solutions, its institutions, account identifiers, positions, numbers, contract terms and targets are fictional. The CSVs were created by the generator in this repository. This project contains zero shared employer datasets, customer records, internal queries, production connection details or credentials. The metrics are demonstration definitions for this fictional company. See the [release review](docs/release-review.md).
