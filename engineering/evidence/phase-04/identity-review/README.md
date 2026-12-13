# Current G04 shell review after individual identity change

On 2026-12-05, `scripts/validation/capture_identity.py` started the current FastAPI and React source against the isolated local `ims_demo_g04_20261204` PostgreSQL database. The additive revision 0004 preserved its 50 products, 100 orders and 50 shipments. A temporary individual reader token identified `browser-review-reader`; the capture runner revoked that token after completion. The UI showed the labelled synthetic-data banner. No research or Supabase records were used in these screenshots.

The [manifest](manifest.json) records exact image dimensions and SHA-256 values. Each viewport has a populated overview in both themes. The capture waited for an actual `[DEMO]` sales row, checked the assigned identity, confirmed no reader write action appeared, checked horizontal overflow and rejected page errors. I inspected the desktop light and mobile dark images visually. The desktop sidebar shows the named reader and read-only access. On mobile the identity sits in the accessible navigation drawer, so it is outside the closed-drawer screenshot. The visual system, density and layout match the previously approved foundation.

| Theme | Desktop 1440 × 900 | Laptop 1280 × 800 | Tablet 768 × 1024 | Mobile 390 × 844 |
| --- | --- | --- | --- | --- |
| Light | [Overview](overview-desktop-light.png) | [Overview](overview-laptop-light.png) | [Overview](overview-tablet-light.png) | [Overview](overview-mobile-light.png) |
| Dark | [Overview](overview-desktop-dark.png) | [Overview](overview-laptop-dark.png) | [Overview](overview-tablet-dark.png) | [Overview](overview-mobile-dark.png) |

The earlier full [refined review](../refined-review/README.md) remains historical evidence for operational routes, forms, dialogs, search and responsive states. The new identity capture covers the changed application shell; it does not claim a new full accessibility audit. G04's prior signed visual decision has a changed frontend source scope and therefore requires a fresh owner signature under the scoped governance policy. G05 final visual acceptance remains separate.
