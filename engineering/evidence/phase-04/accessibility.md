# Phase 04 accessibility observations, 2026-12-02

[Sign-in](../../../frontend/src/auth.tsx) and the [workspace shell](../../../frontend/src/Shell.tsx) expose a keyboard skip link to the main region. Form controls have labels, the mobile menu button reports `aria-expanded`, and the sidebar navigation has an accessible name. The off-canvas sidebar is hidden from keyboard and accessibility navigation while closed at mobile widths. [Tables](../../../frontend/src/pages/ResourcePage.tsx) have captions and column headers. Loading and error messages use status and alert roles, and the chart keeps its values in text beside visual bars.

[The Playwright suite](../../../frontend/e2e/shell.spec.ts) verifies first-tab focus on the skip link, mobile navigation, invalid-token feedback, route navigation, and theme switching. [Focus styling and reduced-motion rules](../../../frontend/src/App.css) keep keyboard focus visible and shorten transitions for reduced-motion users.

This is a targeted keyboard and semantic check, not a complete screen reader or WCAG audit. Human accessibility review remains part of G04 approval.
