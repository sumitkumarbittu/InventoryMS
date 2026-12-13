# API guide

FastAPI serves `/api/v1`. The live OpenAPI schema is `/openapi.json` and the interactive reference is `/docs` on the API origin. React uses relative `/api/v1` paths on the same HTTPS origin. There is no cross-origin CORS middleware; a separate frontend origin requires a reviewed change.

Send `POST /login` with JSON fields `user_id` and `password` and the header `X-IMS-Request: workspace`. Keep the returned HttpOnly cookie in the HTTP client's cookie jar and send it on subsequent requests. Authenticated POST, PUT and DELETE requests also require the workspace header. `GET /session` returns the user ID, role, write capability and expiry. `POST /logout` invalidates the current session. Missing or expired sessions return 401. Reader write attempts return 403. `GET /health` checks process liveness, and `GET /ready` checks database connectivity.

| Resource | Main routes | Role |
| --- | --- | --- |
| Operations | `/products`, `/vendors`, `/warehouses`, `/orders`, `/shipments` and record routes | Reader for GET; writer for supported mutations |
| Stock | `POST /products/{product_id}/stock` | Writer |
| Analytics | `/analytics/dashboard`, `/analytics/low-stock`, `/analytics/vendor-performance`, `/analytics/warehouse-utilization`, `/analytics/demand-supply`, `/analytics/sales-trends`, `/analytics/top-products`, `/analytics/inventory-turnover` | Reader |
| Forecast | `POST /forecast/generate`, `POST /forecast/evaluate` | See live OpenAPI and backend authorization |
| Datasets | `GET /datasets`, `GET /datasets/{source}/export.csv` | Reader |
| Predictive | `GET /predictive`, `GET /predictive/series/{series_id}`, `GET /predictive/decisions.csv` | Reader |
| Research | `GET /research`, `/research/scenario/{origin}/{series_id}`, `/research/report.{csv,json,svg}` | Reader |
| Alerts, insights, AI extension | See live OpenAPI | Reader for inspection; writer for supported state changes; no paid AI or autonomous ordering |

Most JSON application responses use `{"success": true, "data": ...}`; errors use `{"success": false, "error": ...}`. List parameters are documented in OpenAPI. Source in `backend/app/` is authoritative if a route differs from this summary. For production, allow only HTTPS at the reverse proxy; bind Uvicorn to loopback and keep PostgreSQL credentials server-side.

`GET /analytics/dashboard?overview_only=true` returns the summary cards and the first five sales and low-stock rows. The default response includes the full analytics breakdown.
