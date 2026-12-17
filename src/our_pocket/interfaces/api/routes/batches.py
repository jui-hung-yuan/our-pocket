from typing import Annotated

from fastapi import APIRouter, Depends, Form, UploadFile, status

from our_pocket.interfaces.api.dependencies import (
    get_batch_service,
    get_import_service,
    get_review_service,
)
from our_pocket.interfaces.api.responses import (
    BatchReviewResponse,
    BatchStatus,
    BatchSummaryResponse,
    CommitRequest,
    CommitResponse,
    ImportResponse,
    RejectRequest,
)
from our_pocket.services import BatchService, ImportService, ReviewService
from our_pocket.services.batches import RowPick

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("")
def read_batch_history(
    batch_service: Annotated[BatchService, Depends(get_batch_service)],
    status: BatchStatus | None = None,
) -> list[BatchSummaryResponse]:
    """Every batch, or those in `status`, newest first (U9)."""
    return [BatchSummaryResponse.model_validate(batch) for batch in batch_service.history(status)]


@router.post("", status_code=status.HTTP_201_CREATED)
def import_file(
    import_service: Annotated[ImportService, Depends(get_import_service)],
    account_id: Annotated[int, Form()],
    file: UploadFile,
) -> ImportResponse:
    """Stage an export into an account (U10). A refused file is still a batch, rejected at
    intake, with the reason; the same file twice is 409."""
    result = import_service.import_file(account_id, file.filename or "export.csv", file.file.read())
    return ImportResponse.model_validate(result)


@router.get("/{batch_id}/review")
def read_review(
    batch_id: int, review_service: Annotated[ReviewService, Depends(get_review_service)]
) -> BatchReviewResponse:
    """The batch's new rows with flags and suggestions, in file order (U11)."""
    return BatchReviewResponse.model_validate(review_service.review(batch_id))


@router.post("/{batch_id}/commit")
def commit_batch(
    batch_id: int,
    request: CommitRequest,
    review_service: Annotated[ReviewService, Depends(get_review_service)],
) -> CommitResponse:
    """Commit, confirming each pick on the entry its row became; 409 while an error or an
    unaccepted warning blocks it, 422 for a pick that can't be confirmed."""
    picks = [RowPick(pick.staged_row_id, pick.subcategory_id) for pick in request.picks]
    outcome = review_service.commit(batch_id, accept_warnings=request.accept_warnings, picks=picks)
    return CommitResponse.model_validate(outcome)


@router.post("/{batch_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_batch(
    batch_id: int,
    request: RejectRequest,
    review_service: Annotated[ReviewService, Depends(get_review_service)],
) -> None:
    """Reject a staged batch, with a reason."""
    review_service.reject(batch_id, request.reason)
