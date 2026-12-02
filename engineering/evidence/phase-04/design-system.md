# Phase 04 design system, 2026-12-02

The React shell uses [Vite and strict TypeScript](../../../frontend/package.json), [React Router and TanStack Query](../../../frontend/src/App.tsx), and API types generated from the committed [Phase 03 OpenAPI contract](../phase-03/openapi.json). Run `npm --prefix frontend run generate:api` after changing that contract. `check:api` rejects generated type drift.

[Color and surface tokens](../../../frontend/src/index.css) define canvas, surface, ink, muted text, border, accent, focus, and shadow for light and dark themes. [Component rules](../../../frontend/src/App.css) define buttons, cards, panels, navigation, forms, tables, status states, and the CSS bar chart. The shell persists only the theme preference. The access token stays in React memory and clears on sign out or reload.

At 1440 px the shell has a fixed 244 px sidebar, four metric columns, and two dashboard panels. At 820 px metrics use two columns and dashboard panels stack. At 390 px the sidebar becomes an off-canvas menu and tables scroll within their container. Page content uses live API GET responses. The browser fixture in `frontend/e2e` is explicitly isolated and does not ship in `frontend/src`.

Phase 04 is a read-only foundation. It does not add inventory mutation workflows or individual user authentication. Those remain separate work after the earlier gates receive review.
