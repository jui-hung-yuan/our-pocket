from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from our_pocket.interfaces.api.dependencies import get_mixed_counterparty_service
from our_pocket.interfaces.api.responses import MixedRequest
from our_pocket.services.categories import HouseholdNotFound
from our_pocket.services.categorisation import MixedCounterpartyService

router = APIRouter(prefix="/counterparties", tags=["counterparties"])


@router.put("/mixed", status_code=204)
def mark_mixed(
    request: MixedRequest,
    mixed_service: Annotated[MixedCounterpartyService, Depends(get_mixed_counterparty_service)],
) -> Response:
    """Mark a counterparty mixed, or take the mark off (D-056). 422 for an empty name or before
    the categories are seeded."""
    try:
        mixed_service.mark(request.counterparty_name, mixed=request.mixed)
    except (ValueError, HouseholdNotFound) as error:
        raise HTTPException(422, str(error)) from error
    return Response(status_code=204)
