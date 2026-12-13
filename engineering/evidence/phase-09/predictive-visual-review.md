# G09 predictive visual review

The implemented React workspace at `/predictive` reads authenticated, checksum-verified G07 and G08 research artifacts through FastAPI. It does not present these M5 series as live InventoryMS stock. The page contains forecasts, replenishment suggestions, supplier assumptions, validation/model monitoring, a series detail chart, search, sort, filters and a derived decision CSV export. Reader and writer tokens both allow inspection; no write or automatic ordering control appears.

## Real browser evidence

The local Playwright run used individually issued test-reader and test-writer tokens, a disposable migrated PostgreSQL database, the live FastAPI process and the Vite React application. Three browser tests passed. They checked navigation, real API data, source labels, 24 series, the two suggested orders, detail chart, search, filters, export, supplier missing state, model comparison, loading/retry error state, keyboard navigation, mobile overflow, and access denial without a token. Three API tests passed, including rejection of tampered forecast and decision artifacts. Frontend lint/build, backend strict mypy and Ruff passed. Retained gate results are recorded separately by G09 verification.

The first G09 gate run exposed a Phase 03 OpenAPI snapshot failure from adding three Phase 09 routes. The retained test now compares every original path and all non-path OpenAPI fields exactly, and permits only the three newly tested predictive paths. No original endpoint contract changed. The corrected retained test must pass before G09 can receive technical verification.

The second gate run exposed a G04 deferred-requirement assertion that still expected `UI-06` to be `NOT_STARTED`. This phase begins the tracked visual-integration requirement, so the retained assertion now requires `UI-06` to be `IN_PROGRESS` with Phase 09 tests and evidence while `UI-05` remains unstarted for final acceptance. This changes the expected progression state, not the approved G04 visual foundation.

Full-page screenshots from the actual application at these viewport widths and heights:

| Viewport | Light | Dark |
| --- | --- | --- |
| 1440 × 900 desktop | [desktop light](screenshots/predictive-desktop-light.png) | [desktop dark](screenshots/predictive-desktop-dark.png) |
| 1280 × 800 laptop | [laptop light](screenshots/predictive-laptop-light.png) | [laptop dark](screenshots/predictive-laptop-dark.png) |
| 768 × 1024 tablet | [tablet light](screenshots/predictive-tablet-light.png) | [tablet dark](screenshots/predictive-tablet-dark.png) |
| 390 × 844 mobile | [mobile light](screenshots/predictive-mobile-light.png) | [mobile dark](screenshots/predictive-mobile-dark.png) |

Additional desktop views: [replenishment](screenshots/predictive-replenishment-desktop-light.png), [suppliers](screenshots/predictive-suppliers-desktop-light.png), [model and monitoring](screenshots/predictive-model-desktop-light.png). Full-page captures extend below the specified viewport height where content scrolls.

## Design audit and scope

The page uses the approved G04 type scale, colors, rectangular panels, navigation icons, theme tokens and focus styles. Desktop rows show the relevant quantities together; mobile uses labeled records so values do not disappear behind a horizontal table. All four workspace tabs remain visible on mobile, support arrow-key movement, and show focus. The page has explicit loading, missing-data and recoverable-error states. The chart labels observed and predicted units separately, and the interval text avoids a false confidence claim.

The 24 M5 item series and their forecast/test metrics are historical. Stock levels, supplier assignments and lead times are synthetic. The current fixture yields two suggested orders and no positive projected risk scores. No observed delivery events support supplier reliability; the UI displays it as unavailable. M5 lacks comparable observed unit values, so ABC class remains unavailable; demand pattern uses held-out actuals only for descriptive grouping. The projected stock balance assumes no new order. A negative balance represents unfilled forecast demand, not negative physical stock. The 90th-percentile residual band had 87.7% empirical held-out coverage and is uncalibrated. The model WAPE is high at 92.9%.

The processing panel reports completed local artifacts and their current hashes. It does not simulate a running job. Operational predictive alert persistence and an actual warehouse-to-research-model mapping require a reviewed database permission design before they can become live application functions. The G08 SQLite alert lifecycle remains isolated research infrastructure. Phase 12 still requires comprehensive final visual acceptance. G09 human visual acceptance is pending; these screenshots do not grant it.
