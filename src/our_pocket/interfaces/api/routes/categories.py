from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from our_pocket.interfaces.api.dependencies import get_category_service
from our_pocket.interfaces.api.responses import (
    CategoryResponse,
    CreatedResponse,
    NameRequest,
    NewCategoryRequest,
)
from our_pocket.services.categories import CategoryService, HouseholdNotFound

router = APIRouter(prefix="/categories", tags=["categories"])

Categories = Annotated[CategoryService, Depends(get_category_service)]


@router.get("")
def read_categories(category_service: Categories) -> list[CategoryResponse]:
    """Every category with its subcategories, in display order; none before the starter
    list is seeded."""
    try:
        tree = category_service.tree()
    except HouseholdNotFound:
        return []
    return [CategoryResponse.model_validate(node) for node in tree]


@router.post("/starter-list", status_code=204)
def add_starter_list(category_service: Categories) -> Response:
    """Add the starter list's categories and subcategories that don't exist yet (D-041)."""
    category_service.add_starter_list()
    return Response(status_code=204)


@router.post("", status_code=201)
def add_category(request: NewCategoryRequest, category_service: Categories) -> CreatedResponse:
    """An empty category after the others. 409 for a name in use; 422 for a blank one or
    before the starter list is seeded."""
    try:
        created = category_service.add_category(request.name, in_spending=request.in_spending)
    except HouseholdNotFound as error:
        raise HTTPException(422, str(error)) from error
    return CreatedResponse(id=created)


@router.patch("/{category_id}", status_code=204)
def rename_category(
    category_id: int, request: NameRequest, category_service: Categories
) -> Response:
    """409 for a name another category has."""
    category_service.rename_category(category_id, request.name)
    return Response(status_code=204)


@router.delete("/{category_id}", status_code=204)
def remove_category(
    category_id: int, category_service: Categories, move_to: int | None = None
) -> Response:
    """Its subcategories, with their entries, move to category `move_to`; 422 without one
    when it has any."""
    category_service.remove_category(category_id, move_to=move_to)
    return Response(status_code=204)


@router.post("/{category_id}/subcategories", status_code=201)
def add_subcategory(
    category_id: int, request: NameRequest, category_service: Categories
) -> CreatedResponse:
    """A subcategory at the end of the category. 409 for a name any subcategory has."""
    return CreatedResponse(id=category_service.add_subcategory(category_id, request.name))
