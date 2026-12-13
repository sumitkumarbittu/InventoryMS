# G04 live frontend design review, 2026-12-04

## Runtime and evidence

Review URL: http://127.0.0.1:4173/. FastAPI runs at http://127.0.0.1:8000/ and its database readiness endpoint returned HTTP 200. Vite proxies `/api` to FastAPI. The backend uses the dedicated Supabase `ims_runtime` role and an ignored, server-side connection string. Review with the read-only token in `.ims-dek/local-review/reader-token` on the owner's Mac. The token stays out of Git and clears from React memory on page reload. These localhost servers last only while their processes remain running; they are development servers, not a deployment.

Playwright Chromium captured the actual React UI against the actual local FastAPI and the existing Supabase sandbox. No route mocks, fixture rows, or imported research records were used. The sandbox currently has zero inventory records. The capture manifest records 21 PNG files, CSS viewport dimensions, route, theme, overflow result, API response statuses, and uncaught page errors. All 11 observed API responses succeeded, no page errors occurred, and no captured viewport had document-level horizontal overflow. The eight overview PNGs have the requested exact pixel dimensions. Form PNGs use full-page capture and therefore exceed viewport height.

## Screenshots

| Viewport | Light | Dark |
| --- | --- | --- |
| Desktop, 1440 × 900 | [Overview](overview-desktop-light.png) | [Overview](overview-desktop-dark.png) |
| Laptop, 1280 × 800 | [Overview](overview-laptop-light.png) | [Overview](overview-laptop-dark.png) |
| Tablet, 768 × 1024 | [Overview](overview-tablet-light.png) | [Overview](overview-tablet-dark.png) |
| Mobile, 390 × 844 | [Overview](overview-mobile-light.png) | [Overview](overview-mobile-dark.png) |

Operational pages, all showing actual empty states: [Products](products-desktop-light.png), [Warehouses](warehouses-desktop-light.png), [Suppliers](vendors-desktop-light.png), [Orders](orders-desktop-light.png), and [Shipments](shipments-desktop-light.png). The [mobile Products page](products-mobile-light.png) shows its responsive layout.

Interactive states: [product form](products-form-desktop-light.png), [order form and line items](orders-form-desktop-light.png), [shipment form and line items](shipments-form-desktop-light.png), [mobile product form, light](product-form-mobile-light.png), [mobile product form, dark](product-form-mobile-dark.png), [mobile navigation, light](navigation-mobile-light.png), and [mobile navigation, dark](navigation-mobile-dark.png). The [capture manifest](capture-manifest.json) lists every file and measurement.

## What is implemented and what remains unshown

The shell, six routes, theme switch, mobile drawer, read-only API connection, empty dashboard metrics, search control, record lists, create forms, line-item controls, and loading/error states are implemented. Resource tables, row selection, CSV export, pagination, record details, stock adjustment, and a CSS bar chart exist in the React source, but the empty sandbox supplies no rows or sales data to render them. The supplier delete confirmation uses a native browser dialog and requires an existing supplier; no genuine dialog can be captured without a record. These are **implementation claims from source and tests**, not visual proof of populated behavior. Forecasting and other later workspace areas named in frontend policy have no route in this phase.

The review token can read data but cannot create records. The UI still displays create buttons until a write returns 403, then reveals the read-only notice. No writes were attempted during capture. This behavior limits visual review of success, details, tables, chart bars, and confirmation dialogs until a separately authorized real-data workflow exists.

## Design-quality audit

| Area | Observation | Review issue |
| --- | --- | --- |
| Typography and hierarchy | Consistent system sans stack, clear page headings, metric numbers and section labels. | Sidebar secondary text, eyebrow labels and metric notes use approximately 11–12 px text; inspect readability at 100% zoom. |
| Spacing and density | Cards and forms use a consistent spacing scale; desktop forms have useful two-column density. | Empty dashboard panels occupy large blank areas. Their current state gives little operational guidance. |
| Accessibility | Skip link, labelled controls, focus outline, reduced-motion CSS, semantic table headings, and status roles exist. | This is not a complete screen-reader or WCAG audit. The mobile menu lacks focus trapping and focus return. Read-only capability is only disclosed after a failed write. |
| Responsiveness | 1440, 1280, 768 and 390 px captures show no document overflow. Mobile drawer and stacked panels work. | The 390 px overview requires vertical scrolling to reach the low-stock panel. Populated tables still need live-data inspection for practical horizontal scrolling. |
| Consistency | Shared panel, button, form and empty-state styles carry across the six routes and both shell themes. | The sign-in page uses fixed light colors, so the saved dark theme does not apply before authentication. |
| Generic design patterns | Restrained navy/teal palette and compact operational controls avoid decorative graphics. | Repeated rounded cards, all-caps eyebrows, Unicode navigation glyphs, and generic empty panels still read as a template. Data-rich views are needed to judge the final operational visual language. |

The hard-coded USD formatting on the overview and the browser-locale date presentation need product review before production. The current screenshots establish layout and visual consistency, not business-semantic acceptance.

## Verification and decision

Before capture, G04 preflight passed with the local PostgreSQL regression database. The live capture returned 21 screenshots, zero page errors, zero failed API responses and zero document-overflow flags. G04 still requires the owner's separate visual acceptance. This package records no approval or signature.
