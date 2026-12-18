from typing import Annotated

from fastapi import APIRouter, Depends, Response

from our_pocket.interfaces.api.dependencies import get_category_service
from our_pocket.interfaces.api.responses import MoveSubcategoryRequest, NameRequest
from our_pocket.services.categories import CategoryService

router = APIRouter(prefix="/subcategories", tags=["categories"])

Categories = Annotated[CategoryService, Depends(get_category_service)]


@router.patch("/{subcategory_id}", status_code=204)
def rename_subcategory(
    subcategory_id: int, request: NameRequest, category_service: Categories
) -> Response:
    """Its entries, rules and entry types keep it. 409 for a name another subcategory has."""
    category_service.rename_subcategory(subcategory_id, request.name)
    return Response(status_code=204)


@router.post("/{subcategory_id}/move", status_code=204)
def move_subcategory(
    subcategory_id: int, request: MoveSubcategoryRequest, category_service: Categories
) -> Response:
    """Into a category, before subcategory `before` or last; its entries follow."""
    category_service.move_subcategory(subcategory_id, request.category_id, before=request.before)
    return Response(status_code=204)


@router.delete("/{subcategory_id}", status_code=204)
def remove_subcategory(
    subcategory_id: int, category_service: Categories, move_to: int | None = None
) -> Response:
    """With `move_to`, a merge: its confirmations, rules and entry types go there. Without,
    its entries are left uncategorised; 422 when an entry type is set to it."""
    category_service.remove_subcategory(subcategory_id, move_to=move_to)
    return Response(status_code=204)
