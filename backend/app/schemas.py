from pydantic import BaseModel, Field


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    collection_id: int | None = None
    mode: str = Field(default="hybrid")
    limit: int = Field(default=8, ge=1, le=25)


class SummaryRequest(BaseModel):
    collection_id: int
    query: str = Field(min_length=1, max_length=500)
    mode: str = Field(default="extractive")


class ClaimCheckRequest(BaseModel):
    collection_id: int
    text: str = Field(min_length=1, max_length=2000)


class SourceCreate(BaseModel):
    collection_id: int
    document_id: int | None = None
    citation_key: str = Field(min_length=1, max_length=80)
    authors: str = ""
    year: str = ""
    title: str = Field(min_length=1, max_length=300)
    publisher: str = ""
    notes: str = ""
