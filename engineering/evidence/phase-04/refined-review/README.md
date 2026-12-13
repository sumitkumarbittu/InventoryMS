# G04 refined frontend design review, 2026-12-04

## Live environment

- Frontend: http://127.0.0.1:4174/
- Backend: http://127.0.0.1:8104/
- Database: `ims_demo_g04_20261204` on disposable local PostgreSQL at `127.0.0.1:55432`. The existing Supabase environment was not seeded or changed.
- Sign in with the ignored local token files `.ims-dek/local-review/demo-reader-token` and `.ims-dek/local-review/demo-writer-token`. The demo banner and `[DEMO]` record names identify synthetic data. The fixture script rejects remote targets and populated schemas.

The [capture manifest](manifest.json) records exact pixel sizes, SHA-256 hashes, route, theme, and API outcomes. Playwright captured the live React app against the live FastAPI and PostgreSQL fixture with no mocked data responses. All eight overview captures match the requested viewport pixel dimensions. Form and detail captures use full-page height. The test deliberately delayed one real dashboard request and aborted another to inspect loading and network-error states; those two screenshots are labelled accordingly. No production records appear here.

## Fixture and behavior

The isolated database has 50 products, 10 trade partners, 3 warehouses, 150 stock levels, 100 purchase/sales orders with 100 items, 50 shipments with 50 items, and 300 historical sales rows. Foreign keys, stock totals, order/item amounts and shipment/item values passed fixture checks. Trade partners serve as counterparties for both purchase and sales orders because the current schema requires a `vendor_id` for both types; a dedicated customer entity belongs to future domain work.

The browser run captured 48 screenshots, 28 successful API responses, one expected HTTP 409 for a duplicate SKU, zero uncaught page errors, and zero document-level horizontal-overflow flags. It checked reader mutation controls, search/filter/sort, duplicate-SKU rejection, dialog Escape, mobile-menu focus trap/return, and loading/error states. The API retains server-side writer enforcement. Local development servers must remain running for the URL to work.

The focused local checks passed: 15 real PostgreSQL/FastAPI tests across G03 and G04, six Chromium G04 tests, generated API type check, lint, TypeScript and production build. G04 gate verification must run again on the final committed evidence; its unsigned human visual decision remains outstanding.

## Screenshots

| State | Viewport | Theme | Screenshot |
| --- | --- | --- | --- |
| overview desktop light | 1440 × 900 | light | [overview-desktop-light](overview-desktop-light.png) |
| overview laptop light | 1280 × 800 | light | [overview-laptop-light](overview-laptop-light.png) |
| overview tablet light | 768 × 1024 | light | [overview-tablet-light](overview-tablet-light.png) |
| overview mobile light | 390 × 844 | light | [overview-mobile-light](overview-mobile-light.png) |
| overview desktop dark | 1440 × 900 | dark | [overview-desktop-dark](overview-desktop-dark.png) |
| overview laptop dark | 1280 × 800 | dark | [overview-laptop-dark](overview-laptop-dark.png) |
| overview tablet dark | 768 × 1024 | dark | [overview-tablet-dark](overview-tablet-dark.png) |
| overview mobile dark | 390 × 844 | dark | [overview-mobile-dark](overview-mobile-dark.png) |
| products desktop light | 1440 × 900 | light | [products-desktop-light](products-desktop-light.png) |
| warehouses desktop light | 1440 × 900 | light | [warehouses-desktop-light](warehouses-desktop-light.png) |
| vendors desktop light | 1440 × 900 | light | [vendors-desktop-light](vendors-desktop-light.png) |
| orders desktop light | 1440 × 900 | light | [orders-desktop-light](orders-desktop-light.png) |
| shipments desktop light | 1440 × 900 | light | [shipments-desktop-light](shipments-desktop-light.png) |
| products mobile light | 390 × 844 | light | [products-mobile-light](products-mobile-light.png) |
| warehouses mobile light | 390 × 844 | light | [warehouses-mobile-light](warehouses-mobile-light.png) |
| vendors mobile light | 390 × 844 | light | [vendors-mobile-light](vendors-mobile-light.png) |
| orders mobile light | 390 × 844 | light | [orders-mobile-light](orders-mobile-light.png) |
| shipments mobile light | 390 × 844 | light | [shipments-mobile-light](shipments-mobile-light.png) |
| products desktop dark | 1440 × 900 | dark | [products-desktop-dark](products-desktop-dark.png) |
| warehouses desktop dark | 1440 × 900 | dark | [warehouses-desktop-dark](warehouses-desktop-dark.png) |
| vendors desktop dark | 1440 × 900 | dark | [vendors-desktop-dark](vendors-desktop-dark.png) |
| orders desktop dark | 1440 × 900 | dark | [orders-desktop-dark](orders-desktop-dark.png) |
| shipments desktop dark | 1440 × 900 | dark | [shipments-desktop-dark](shipments-desktop-dark.png) |
| products mobile dark | 390 × 844 | dark | [products-mobile-dark](products-mobile-dark.png) |
| warehouses mobile dark | 390 × 844 | dark | [warehouses-mobile-dark](warehouses-mobile-dark.png) |
| vendors mobile dark | 390 × 844 | dark | [vendors-mobile-dark](vendors-mobile-dark.png) |
| orders mobile dark | 390 × 844 | dark | [orders-mobile-dark](orders-mobile-dark.png) |
| shipments mobile dark | 390 × 844 | dark | [shipments-mobile-dark](shipments-mobile-dark.png) |
| products search desktop light | 1440 × 900 | light | [products-search-desktop-light](products-search-desktop-light.png) |
| products empty search desktop light | 1440 × 900 | light | [products-empty-search-desktop-light](products-empty-search-desktop-light.png) |
| products filter sort desktop light | 1440 × 900 | light | [products-filter-sort-desktop-light](products-filter-sort-desktop-light.png) |
| product detail desktop light | 1440 × 900 | light | [product-detail-desktop-light](product-detail-desktop-light.png) |
| product form desktop light | 1440 × 900 | light | [product-form-desktop-light](product-form-desktop-light.png) |
| product validation desktop light | 1440 × 900 | light | [product-validation-desktop-light](product-validation-desktop-light.png) |
| supplier detail desktop light | 1440 × 900 | light | [supplier-detail-desktop-light](supplier-detail-desktop-light.png) |
| supplier confirmation desktop light | 1440 × 900 | light | [supplier-confirmation-desktop-light](supplier-confirmation-desktop-light.png) |
| orders detail desktop light | 1440 × 900 | light | [orders-detail-desktop-light](orders-detail-desktop-light.png) |
| orders form desktop light | 1440 × 900 | light | [orders-form-desktop-light](orders-form-desktop-light.png) |
| shipments detail desktop light | 1440 × 900 | light | [shipments-detail-desktop-light](shipments-detail-desktop-light.png) |
| shipments form desktop light | 1440 × 900 | light | [shipments-form-desktop-light](shipments-form-desktop-light.png) |
| mobile navigation light | 390 × 844 | light | [mobile-navigation-light](mobile-navigation-light.png) |
| mobile navigation dark | 390 × 844 | dark | [mobile-navigation-dark](mobile-navigation-dark.png) |
| product form mobile dark | 390 × 844 | dark | [product-form-mobile-dark](product-form-mobile-dark.png) |
| signin mobile dark | 390 × 844 | dark | [signin-mobile-dark](signin-mobile-dark.png) |
| signin desktop light | 1440 × 900 | light | [signin-desktop-light](signin-desktop-light.png) |
| signin desktop dark | 1440 × 900 | dark | [signin-desktop-dark](signin-desktop-dark.png) |
| overview loading desktop light | 1440 × 900 | light | [overview-loading-desktop-light](overview-loading-desktop-light.png) |
| overview error desktop light | 1440 × 900 | light | [overview-error-desktop-light](overview-error-desktop-light.png) |

## Design audit

| Area | Result | Remaining limit |
| --- | --- | --- |
| Typography and hierarchy | Secondary text increased; headings, table labels and numeric metrics use a clearer scale. Measured contrast: light secondary/canvas 6.31:1; dark secondary/canvas 10.87:1; sidebar navigation 10.75:1; low-stock pill 5.21:1. | Check real users and screen readers before calling WCAG conformance complete. |
| Density and visual language | Flatter surfaces, smaller radii, tighter heading-to-data spacing, solid chart bars and shared SVG icons replace the earlier rounded-card template. | Four metric tiles remain a compact summary; a richer activity view belongs to later phases. |
| Empty states | Explain why data is missing and provide a relevant action or clear-search control. | The isolated fixture normally populates the UI; empty states were exercised through a no-match search and the earlier empty sandbox review. |
| Themes | Light and dark tokens apply to authentication and every implemented workspace. | Browser-native date and select controls vary by platform. |
| Responsive behavior | Desktop, laptop, tablet and mobile overview captures plus desktop/mobile operational captures show no document overflow. Mobile tables announce horizontal scrolling and expose a keyboard-focusable scroll region. | Wide stock summaries still need horizontal scrolling at 390 px. |
| Accessibility and permissions | Mobile drawer traps Tab, closes with Escape and restores focus; the delete confirmation uses a native modal dialog; skip links, labels and focus outlines remain. Reader sessions hide all mutation controls before interaction. | No full screen-reader or automated WCAG audit has been claimed. |
| Operational consistency | Products, warehouses, suppliers, orders and shipments share the same table controls, form system and detail layout. Charts use 300 actual fixture sales rows. | Sorting/filtering/pagination operate on the fetched list in the browser. Server-side pagination and broader workspaces belong to later phases. |

Implemented now: six routes, read/write capability discovery, live summary/chart/alerts, lists, details, search, filtering, sorting, CSV selection/export, forms, stock adjustment control for writers, order/shipment line items, native delete confirmation, and responsive themes. Forecast, research, monitoring, reports, settings and other policy workspaces remain future-phase work. This package does not grant visual acceptance or authorize G04.
