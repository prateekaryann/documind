import uuid

from pydantic import BaseModel


class AskRequest(BaseModel):
    collection_id: uuid.UUID
    question: str


class Citation(BaseModel):
    document: str
    page: int
    text: str


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
