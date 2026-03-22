from pydantic import BaseModel


class UsageResponse(BaseModel):
    total_queries: int
    total_uploads: int
    total_documents: int
    total_collections: int
