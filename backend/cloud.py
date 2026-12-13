"""Serve the production Angular build alongside the private Cloud Run API."""

from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
from .app.main import app

root = Path(__file__).resolve().parents[1] / "frontend/dist/adpulse/browser"
app.router.routes[:] = [r for r in app.router.routes if r.path != "/"]


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    file = (root / path).resolve()
    if root not in file.parents or not file.is_file():
        file = root / "index.html"
    return FileResponse(file)
