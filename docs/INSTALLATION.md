# Installation and local operation

## First run with Docker

1. Install [Git](https://git-scm.com/install/) and [Docker Desktop](https://docs.docker.com/desktop/) on macOS or Windows. On Linux, install [Docker Engine](https://docs.docker.com/engine/install/) and the [Compose plugin](https://docs.docker.com/compose/install/linux/).
2. Open Docker Desktop and wait for the engine to start. Keep it open while using the app. On Windows, [enable WSL 2 integration](https://docs.docker.com/desktop/features/wsl/) for your Linux distribution, then run the clone and launch commands in its terminal. On Linux, start your local Docker Engine and confirm your user can run `docker info`.
3. Run the following commands. On macOS, you can double-click **Launch InventoryMS.command** in Finder after cloning. If macOS blocks the double-click, run `./launch.sh` from Terminal in the clone.

   ```bash
   git clone https://github.com/sumitkumarbittu/InventoryMS.git
   cd InventoryMS
   ./launch.sh
   ```

4. Sign in at [http://127.0.0.1:8080](http://127.0.0.1:8080) as `inventory-admin`. Run `./launch.sh credentials` to display the password generated for this checkout. The local database starts empty. Use the [user guide](USER_GUIDE.md) to enter inventory.

The launcher downloads the base images and locked dependencies on the first build. It starts PostgreSQL 17, applies the Alembic migrations, and creates the local account before opening the application. Docker supplies Python, Node.js and PostgreSQL. Local setup uses an isolated database and exposes only the web UI on `127.0.0.1`. It stores credentials in the ignored `.inventoryms.env` file. Keep that file with its checkout to retain access to the corresponding database.

| Task | Command |
| --- | --- |
| Start or update after `git pull` | `./launch.sh` |
| Stop and keep the database | `./launch.sh stop` |
| Check services and the migration result | `./launch.sh status` |
| Display the local sign-in | `./launch.sh credentials` |
| Use another port if 8080 is occupied | `IMS_LOCAL_PORT=8081 ./launch.sh` |
| Start without opening a browser | `IMS_NO_BROWSER=1 ./launch.sh` |

If Docker reports a connection error, start Docker Desktop or your local Docker service, then retry. If the first build reports a download error, check your internet connection and retry. If the services start but the launcher reports a readiness failure, check `docker compose --env-file .inventoryms.env logs setup api web`. A setup container with `Exited (0)` completed its migrations successfully. The [readiness endpoint](http://127.0.0.1:8080/api/v1/ready) checks PostgreSQL through the same proxy the browser uses.

## Native development with PostgreSQL

Use Python 3.12, Node.js 24 and PostgreSQL 17. From the repository root:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock
npm --prefix frontend ci
```

Create an empty database in a disposable PostgreSQL instance. Set `IMS_DATABASE_URL` to the PostgreSQL administrator connection in your operator shell. On a fresh instance, run the following from the repository root:

```sh
.venv/bin/alembic upgrade head
psql "$IMS_DATABASE_URL" -X --single-transaction --set ON_ERROR_STOP=1 --file backend/db/runtime_permissions.sql
.venv/bin/python scripts/security/provision_runtime.py --output backend/local.env
.venv/bin/python scripts/security/manage_users.py set-password --user-id inventory-admin --role writer
```

Use a plain `postgresql://` URI with `psql`. The role provisioning steps run once per PostgreSQL cluster. To update an existing installation, use its existing administrator and runtime credentials, apply the new migrations, and follow the [runbook](../engineering/evidence/phase-13/deployment-runbook.md).

Run `./start.sh` from a separate shell with no administrator variables. In development it loads the ignored `backend/local.env` file unless you pass the runtime connection in the environment. Run `npm --prefix frontend run dev` in another terminal. Vite serves the UI at [http://localhost:5173](http://localhost:5173) and proxies `/api` to FastAPI on port 8000.

Omit `--role` when resetting a password for an existing user. Password resets revoke current sessions. Use `--role reader` for viewing access. An administrator can disable an account with `disable --user-id USER_ID`.

## Use your own Supabase PostgreSQL database

1. Create a new Supabase project for this installation. In the project dashboard, select **Connect** and copy the direct PostgreSQL URI, or choose **Session pooler** (port `5432`) from an IPv4-only network. Copy the full username, including the project suffix for the pooler. InventoryMS uses its own app sign-in and connects to PostgreSQL from FastAPI. [Supabase PostgreSQL connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. In the operator shell, set `IMS_DATABASE_URL` to the administrator URI from Supabase and set `PGSSLMODE=require` for the command-line tools. Percent-encode special characters in the URI password. Run the four provisioning commands under [Native development with PostgreSQL](#native-development-with-postgresql). For the migration command, run `IMS_ALLOW_REMOTE_MIGRATION=yes .venv/bin/alembic upgrade head`.
3. Start FastAPI from a clean shell using the generated `IMS_RUNTIME_DATABASE_URL` in `backend/local.env`, then start Vite as above. Verify `/api/v1/ready` and sign in with the InventoryMS user ID and password you created. Keep the administrator DSN, runtime DSN and passwords in private server configuration. [Backend environment reference](../backend/env.example)

For a public hosted deployment, use the [deployment runbook](../engineering/evidence/phase-13/deployment-runbook.md) for HTTPS, production settings and backup verification. GitHub serves the source repository. Each installation uses its own database and accounts.

## Optional research data

The public clone includes published aggregate findings and the research code. To enable the historical Predictive and Research views, acquire the four datasets under their publisher terms and prepare manifests in the ignored `datasets/{m5,freshretail,dataco,uci}` paths. Run the pipeline from the repository root. See [dataset rights](DATASET_RIGHTS.md) and the [research report](RESEARCH_REPORT.md).

```sh
.venv/bin/python -m pip install -r scripts/data/requirements.lock -r scripts/ml/requirements.lock
.venv/bin/python -m scripts.data.phase06 verify
.venv/bin/python -m scripts.data.phase06 generate
.venv/bin/python -m scripts.ml.phase07
.venv/bin/python -m scripts.intelligence.experiment
.venv/bin/python -m scripts.research.phase10
```

Compose mounts the datasets and research output directories read-only into the API. On Linux, the container runs as UID `10001` and needs read access to the manifests and reports you want it to display, plus access to traverse their directories. You can also use the native development setup to read those files as your own user. The historical views check the outputs against their manifests. The predictive view requires the original reproducible forecast and decision checksums recorded in `engineering/evidence/phase-09/predictive-manifest.json`.

For verification, set `IMS_TEST_DATABASE_URL` to a disposable PostgreSQL database and run the affected pytest and browser suites. Do not point tests at production. The deployment sequence and rollback are in the [runbook](../engineering/evidence/phase-13/deployment-runbook.md).
