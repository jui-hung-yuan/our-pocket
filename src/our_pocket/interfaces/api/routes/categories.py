from typing import Annotated

from fastapi import APIRouter, Depends

from our_pocket.interfaces.api.dependencies import get_category_service
from our_pocket.interfaces.api.responses import CategoryResponse
from our_pocket.services.categories import CategoryService, HouseholdNotFound

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
def read_categories(
    category_service: Annotated[CategoryService, Depends(get_category_service)],
) -> list[CategoryResponse]:
    """Every category with its subcategories, in display order; none before the starter
    list is seeded."""
    try:
        tree = category_service.tree()
    except HouseholdNotFound:
        return []
    return [CategoryResponse.model_validate(node) for node in tree]
