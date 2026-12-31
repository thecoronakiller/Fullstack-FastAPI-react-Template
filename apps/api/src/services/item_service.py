from sqlalchemy.orm import Session

from src.models.item import Item
from src.schemas.item import ItemCreate, ItemUpdate


def list_items(db: Session, owner_id: int, *, skip: int = 0, limit: int = 100) -> list[Item]:
    return (
        db.query(Item)
        .filter(Item.owner_id == owner_id)
        .order_by(Item.created_at.desc(), Item.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_item(db: Session, owner_id: int, item_id: int) -> Item | None:
    return db.query(Item).filter(Item.id == item_id, Item.owner_id == owner_id).first()


def create_item(db: Session, owner_id: int, data: ItemCreate) -> Item:
    item = Item(
        owner_id=owner_id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(db: Session, owner_id: int, item_id: int, data: ItemUpdate) -> Item | None:
    item = get_item(db, owner_id, item_id)
    if item is None:
        return None
    if data.title is not None:
        item.title = data.title.strip()
    if data.description is not None:
        item.description = data.description.strip() or None
    if data.is_completed is not None:
        item.is_completed = data.is_completed
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, owner_id: int, item_id: int) -> bool:
    item = get_item(db, owner_id, item_id)
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True
