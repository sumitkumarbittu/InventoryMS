# InventoryMS

InventoryMS is a FastAPI, React and PostgreSQL inventory prototype with operational workspaces, source-specific forecasting research, stockout analysis and a historical replenishment-policy comparison. FastAPI is the supported backend. The original Flask implementation remains under `legacy/` and at tag `ims-legacy-baseline`.

## Run a fresh clone

Install and **start Docker Desktop** on macOS or Windows, or start Docker Engine with the Compose plugin on Linux. Keep Docker running while you use InventoryMS. The first build needs internet access to download images and dependencies.

```bash
git clone https://github.com/sumitkumarbittu/InventoryMS.git
cd InventoryMS
./launch.sh
```

On macOS, you can also double-click **Launch InventoryMS.command** in Finder. On Windows, run the commands in WSL 2 with Docker Desktop integration enabled.

The launcher builds the app, starts PostgreSQL 17, applies the migrations, creates a local writer account, and opens [InventoryMS](http://127.0.0.1:8080). Sign in as `inventory-admin` and run `./launch.sh credentials` to display your generated password. Inventory starts empty. Add a supplier, warehouse and product to get started. Use `./launch.sh stop` to stop the services and keep your inventory for next time.

Local setup uses PostgreSQL from Docker and needs no Supabase account. The [installation guide](docs/INSTALLATION.md) covers first-time setup, troubleshooting, native development, and connecting to your own Supabase PostgreSQL instance.

## Documentation

- [User guide](docs/USER_GUIDE.md) and [API guide](docs/API.md)
- [Implemented architecture](docs/ARCHITECTURE-IMPLEMENTED.md) and [production runbook](engineering/evidence/phase-13/deployment-runbook.md)
- [Research findings](docs/RESEARCH_REPORT.md) and [academic report](docs/ACADEMIC_REPORT.md)
- [Dataset rights and attribution](docs/DATASET_RIGHTS.md), [software license](LICENSE) and [academic attribution](ATTRIBUTION.md)
- [Release notes](docs/RELEASE_NOTES.md) and [G13 acceptance state](engineering/evidence/phase-13/production-smoke.md)

The root [architecture proposal](ARCHITECTURE.md) records earlier design intent. The public clone includes the operational forecasting tools and aggregate research findings. The historical Predictive and Research workspaces need source-specific artifacts you prepare locally. See [dataset rights](docs/DATASET_RIGHTS.md) and [research setup](docs/INSTALLATION.md#optional-research-data).

## Release status

The earlier G00–G12 records apply to the release-candidate base `f1bbcb7c`. Phase 13 remains open, including the production credential review in [ADR-009](engineering/decisions/ADR-009.md). The research model's held-out M5 WAPE is 92.938%, and the policy comparison shows a small descriptive difference. The setup and distribution decisions are in [ADR-014](engineering/decisions/ADR-014.md).
