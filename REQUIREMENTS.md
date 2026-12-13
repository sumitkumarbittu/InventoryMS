# Requirements

Canonical machine-readable registry: `engineering/requirements/registry.json`. IDs remain stable. Update references with implementation; split, retire or change requirements only with a reviewed ADR.

- **OPS-01**: Product catalog CRUD and detail
- **OPS-02**: Warehouse CRUD, capacity and utilization
- **OPS-03**: Supplier CRUD and performance
- **OPS-04**: Stock by warehouse, movement, adjustments and integrity
- **OPS-05**: Purchase/sales orders and order items
- **OPS-06**: Shipments, shipment items and operational analytics
- **ENG-01**: Baseline preservation and reproducible engineering foundation
- **ENG-02**: CI, testing, logging and quality checks
- **SEC-01**: Secret handling, database security and configuration
- **SEC-02**: Authentication, server authorization and audit
- **DB-01**: Native PostgreSQL and versioned migrations
- **DB-02**: Supabase free-tier budgets, backup and restoration
- **API-01**: Versioned FastAPI REST and generated client
- **UI-01**: React design system, accessibility, responsive themes
- **UI-02**: Complete dynamic UI with real workflows
- **DATA-01**: Validated idempotent CSV/Excel import and export
- **DATA-02**: Dataset provenance, preprocessing and EDA
- **DATA-03**: Leakage-safe features and chronological splits
- **ML-01**: Statistical and ML forecasting, daily/weekly/monthly supported horizons
- **ML-02**: Fair model comparison, backtesting and selection
- **ML-03**: Forecast persistence, monitoring, model metadata
- **ML-04**: Uncertainty estimates and honest fallback
- **INT-01**: Stockout risk and inventory projection
- **INT-02**: Dynamic reorder point, quantity and timing
- **INT-03**: Safety stock and inventory position
- **INT-04**: Supplier lead time and reliability
- **INT-05**: ABC and demand-pattern grouping
- **INT-06**: Reason factors and actionable recommendations
- **INT-07**: Predictive alerts and lifecycle
- **RES-01**: Fixed vs forecast-assisted historical simulation
- **RES-02**: Reproducible research and results
- **REP-01**: Operational, predictive and research reports
- **AI-01**: Provider-independent contextual AI action slots
- **AI-02**: AI validation, permissions and approvals
- **DEP-01**: Secure deployment and smoke tests
- **DOC-01**: Final documentation and academic alignment

Mandatory user-facing capabilities require real UI/API integration, appropriate persistence, tests and documentation. Internal services need documented rationale for UI N/A. No new requirement is complete until traced to actual evidence.
