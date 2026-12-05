"""Serve the built React app from Django. Owner: lane B.

On Databricks the App is a single process, so Django serves frontend/dist too: same origin
as the API, no CORS. Locally you normally use the Vite dev server instead (npm run dev).
"""

from __future__ import annotations

from django.conf import settings
from django.http import FileResponse, Http404, HttpRequest, HttpResponse


def spa(request: HttpRequest) -> HttpResponse:
    dist = settings.FRONTEND_DIST.resolve()
    rel = request.path.lstrip("/")
    if rel:
        candidate = (dist / rel).resolve()
        # Real file under dist (JS, CSS, images): serve it. Never leave dist.
        if candidate.is_file() and dist in candidate.parents:
            return FileResponse(open(candidate, "rb"))
    index = dist / "index.html"
    if not index.is_file():
        raise Http404("Frontend not built. Run `npm run build` in frontend/ (or use the Vite dev server).")
    # Any other path is a client-side route: hand back index.html.
    return FileResponse(open(index, "rb"), content_type="text/html")
