from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.dependencies import AuthDep
from src.schemas.item import ItemCreate, ItemOut, ItemUpdate
from src.services.item_service import create_item, delete_item, get_item, list_items, update_item

router = APIRouter()


@router.get("/", response_model=list[ItemOut])
def read_items(
    current: AuthDep,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_items(db, current.user_id, skip=skip, limit=limit)


@router.post("/", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
def add_item(data: ItemCreate, current: AuthDep, db: Session = Depends(get_db)):
    return create_item(db, current.user_id, data)


@router.get("/{item_id}", response_model=ItemOut)
def read_item(item_id: int, current: AuthDep, db: Session = Depends(get_db)):
    item = get_item(db, current.user_id, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item


@router.patch("/{item_id}", response_model=ItemOut)
def edit_item(item_id: int, data: ItemUpdate, current: AuthDep, db: Session = Depends(get_db)):
    item = update_item(db, current.user_id, item_id, data)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_item(item_id: int, current: AuthDep, db: Session = Depends(get_db)):
    if not delete_item(db, current.user_id, item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return None
