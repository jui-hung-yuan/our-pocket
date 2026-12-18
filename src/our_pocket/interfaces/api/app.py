"""`create_app()`: run with `uvicorn our_pocket.interfaces.api.app:create_app --factory`."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from our_pocket.interfaces.api.routes import (
    accounts,
    backlog,
    batches,
    categories,
    counterparties,
    ledger,
    subcategories,
)
from our_pocket.services import AccountNotFound, MissingBuys
from our_pocket.services.batches import (
    BatchError,
    BatchNotFound,
    ExtractionError,
    ReviewRefused,
)
from our_pocket.services.categories import (
    CategoryNotFound,
    EditRefused,
    NameTaken,
    SubcategoryNotFound,
)
from our_pocket.services.categorisation import ConfirmationRefused


def create_app() -> FastAPI:
    app = FastAPI(title="our-pocket")
    # Every route under /api, so the built React app can later be served from the same port.
    for router in (
        accounts.router,
        backlog.router,
        batches.router,
        categories.router,
        counterparties.router,
        ledger.router,
        subcategories.router,
    ):
        app.include_router(router, prefix="/api")

    @app.exception_handler(AccountNotFound)
    def account_not_found(request: Request, error: AccountNotFound) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(MissingBuys)
    def missing_buys(request: Request, error: MissingBuys) -> JSONResponse:
        """Positions at cost can't be known: said, not a 500 (D-031)."""
        return JSONResponse({"detail": f"Positions at cost can't be computed: {error}"}, 409)

    @app.exception_handler(BatchNotFound)
    def batch_not_found(request: Request, error: BatchNotFound) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(BatchError)
    def batch_refused(request: Request, error: BatchError) -> JSONResponse:
        """The batch's state refuses it: already imported, not staged, or blocked by a flag."""
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(ExtractionError)
    def unreadable_file(request: Request, error: ExtractionError) -> JSONResponse:
        return JSONResponse({"detail": f"Can't read the file: {error}"}, status_code=422)

    @app.exception_handler(ReviewRefused)
    def review_refused(request: Request, error: ReviewRefused) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(ConfirmationRefused)
    def confirmation_refused(request: Request, error: ConfirmationRefused) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=422)

    @app.exception_handler(CategoryNotFound)
    @app.exception_handler(SubcategoryNotFound)
    def category_not_found(request: Request, error: LookupError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(NameTaken)
    def name_taken(request: Request, error: NameTaken) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(EditRefused)
    def edit_refused(request: Request, error: EditRefused) -> JSONResponse:
        """The edit would lose something: subcategories, or an entry type's subcategory."""
        return JSONResponse({"detail": str(error)}, status_code=422)

    return app
