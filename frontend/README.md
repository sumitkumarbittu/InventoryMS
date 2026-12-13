# InventoryMS frontend foundation

Use Node.js 24.22.1 or a compatible version supported by the locked Vite release.

```bash
npm ci
npm run lint
npm run typecheck
npm run build
npm run dev
```

The development server proxies `/api` to the local FastAPI server at `127.0.0.1:8000`. The smoke screen reports API availability and explicitly does not claim database readiness. The legacy template remains as historical source; the active development frontend is React.
