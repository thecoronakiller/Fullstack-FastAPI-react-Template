from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from src.config import settings
from src.db.session import get_db
from src.dependencies import AuthDep, limiter
from src.schemas.item import ItemCreate, ItemOut, ItemUpdate
from src.services.item_service import create_item, delete_item, get_item, list_items, update_item

router = APIRouter()
_API_RATE_LIMIT = (
    f"{settings.api_rate_limit_per_minute}/minute"
    if settings.is_production
    else f"{max(settings.api_rate_limit_per_minute, 600)}/minute"
)


@router.get("/", response_model=list[ItemOut])
@limiter.limit(_API_RATE_LIMIT)
def read_items(
    request: Request,
    current: AuthDep,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_items(db, current.user_id, skip=skip, limit=limit)


@router.post("/", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(_API_RATE_LIMIT)
def add_item(request: Request, data: ItemCreate, current: AuthDep, db: Session = Depends(get_db)):
    return create_item(db, current.user_id, data)


@router.get("/{item_id}", response_model=ItemOut)
@limiter.limit(_API_RATE_LIMIT)
def read_item(request: Request, item_id: int, current: AuthDep, db: Session = Depends(get_db)):
    item = get_item(db, current.user_id, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item


@router.patch("/{item_id}", response_model=ItemOut)
@limiter.limit(_API_RATE_LIMIT)
def edit_item(request: Request, item_id: int, data: ItemUpdate, current: AuthDep, db: Session = Depends(get_db)):
    item = update_item(db, current.user_id, item_id, data)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(_API_RATE_LIMIT)
def remove_item(request: Request, item_id: int, current: AuthDep, db: Session = Depends(get_db)):
    if not delete_item(db, current.user_id, item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return None
