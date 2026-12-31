# How to Add a New Endpoint

Follow this checklist to add a new domain resource (example: `notes`) while staying compliant with all architecture and coverage gates.

## 1. Create the SQLAlchemy Model

Create `apps/api/src/models/note.py`:

```python
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Note(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now()
    )
```

Register it in `apps/api/src/models/__init__.py` so Alembic and tests discover it automatically.

## 2. Generate an Alembic Migration

```bash
docker compose exec api alembic revision --autogenerate -m "add notes table"
docker compose exec api alembic upgrade head
```

Inspect the generated file in `apps/api/alembic/versions/` before committing.

## 3. Define Pydantic Schemas

Create `apps/api/src/schemas/note.py`:

```python
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=10000)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    title: str
    body: str | None
    created_at: datetime
```

## 4. Implement the Service Layer

Create `apps/api/src/services/note_service.py`:
- Keep functions pure (no FastAPI imports like `HTTPException` or `Request`).
- Always scope queries by `owner_id`.
- Keep every function ≤ 80 lines.

```python
from sqlalchemy.orm import Session
from src.models.note import Note
from src.schemas.note import NoteCreate


def list_notes(db: Session, owner_id: int) -> list[Note]:
    return db.query(Note).filter(Note.owner_id == owner_id).order_by(Note.id.desc()).all()


def create_note(db: Session, owner_id: int, data: NoteCreate) -> Note:
    note = Note(owner_id=owner_id, title=data.title.strip(), body=data.body)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note
```

## 5. Create & Register the Router

Create `apps/api/src/routers/notes.py`:

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.dependencies import AuthDep
from src.schemas.note import NoteCreate, NoteOut
from src.services.note_service import create_note, list_notes

router = APIRouter()


@router.get("/", response_model=list[NoteOut])
def read_notes(current: AuthDep, db: Session = Depends(get_db)):
    return list_notes(db, current.user_id)


@router.post("/", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def add_note(data: NoteCreate, current: AuthDep, db: Session = Depends(get_db)):
    return create_note(db, current.user_id, data)
```

Mount it in `apps/api/src/main.py`:

```python
from src.routers import auth, items, notes
app.include_router(notes.router, prefix="/api/notes", tags=["notes"])
```

## 6. Write Tests (Including Cross-User Isolation)

Add `apps/api/tests/integration/test_notes.py` covering:
- Happy-path CRUD
- Validation errors (`422`)
- Unauthenticated access (`401`)
- Cross-user isolation (User B receives `404` for User A's note)

Then verify all quality gates:

```bash
docker compose exec api pytest --cov=src --cov-branch --cov-fail-under=80
docker compose exec api python scripts/verify_coverage.py
docker compose exec api ruff check src tests
```

## 7. Wire Up the Frontend

1. Add TypeScript interfaces and `api.*` methods in `apps/web/src/api/client.ts`.
2. Consume them with `useQuery` / `useMutation` in your page component.
3. Add a Vitest test in `apps/web/src/pages/`.
