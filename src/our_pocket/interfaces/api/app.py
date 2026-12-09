"""`create_app()`: run with `uvicorn our_pocket.interfaces.api.app:create_app --factory`."""

from fastapi import FastAPI

from our_pocket.interfaces.api.routes import accounts, batches


def create_app() -> FastAPI:
    app = FastAPI(title="our-pocket")
    # Every route under /api, so the built React app can later be served from the same port.
    for router in (accounts.router, batches.router):
        app.include_router(router, prefix="/api")
    return app
