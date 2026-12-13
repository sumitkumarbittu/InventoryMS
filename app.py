"""Retired Flask entry point; the verified source is in legacy/app.py and the baseline tag."""

if __name__ == "__main__":
    raise SystemExit("Flask development runtime is retired. Run ./start.sh for FastAPI.")
raise RuntimeError("The Flask WSGI entry point is retired. Use backend.app.main:app.")
