"""`create_app()`: run with `uvicorn our_pocket.interfaces.api.app:create_app --factory`."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from our_pocket.interfaces.api.routes import accounts, batches, ledger
from our_pocket.services import AccountNotFound, MissingBuys


def create_app() -> FastAPI:
    app = FastAPI(title="our-pocket")
    # Every route under /api, so the built React app can later be served from the same port.
    for router in (accounts.router, batches.router, ledger.router):
        app.include_router(router, prefix="/api")

    @app.exception_handler(AccountNotFound)
    def account_not_found(request: Request, error: AccountNotFound) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(MissingBuys)
    def missing_buys(request: Request, error: MissingBuys) -> JSONResponse:
        """Positions at cost can't be known: said, not a 500 (D-031)."""
        return JSONResponse({"detail": f"Positions at cost can't be computed: {error}"}, 409)

    return app
