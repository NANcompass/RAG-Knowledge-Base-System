"""
Data models for RAG Knowledge Base with three-database architecture
MySQL (truth source) + Elasticsearch (text index) + Milvus (vector index)
"""
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime


# ==================== Document Models ====================

class DocumentCreate(BaseModel):
    """Model for creating a document"""

    doc_id: str = Field(..., description="Document unique ID")
    doc_name: str = Field(..., description="File name")
    file_path: Optional[str] = Field(None, description="Physical storage path")
    file_size: Optional[int] = Field(None, description="File size in bytes")
    status: str = Field(default="PENDING", description="Parsing status")
    user_id: Optional[str] = Field(None, description="Uploader ID")

    class Config:
        json_schema_extra = {
            "example": {
                "doc_id": "doc_001",
                "doc_name": "情报的原则.txt",
                "file_path": "/data/documents/情报的原则.txt",
                "file_size": 2048,
                "status": "PENDING",
                "user_id": "user_001"
            }
        }


class DocumentResponse(BaseModel):
    """Model for document response"""

    doc_id: str
    doc_name: str
    file_path: Optional[str]
    file_size: Optional[int]
    status: str
    user_id: Optional[str]
    create_time: Optional[str]

    class Config:
        from_attributes = True


# ==================== Chunk Models ====================

class ChunkCreate(BaseModel):
    """Model for creating a chunk with vector (for MySQL)"""

    chunk_id: str = Field(..., description="Chunk unique ID")
    doc_id: str = Field(..., description="Associated document ID")
    content: str = Field(..., description="Chunk text content")
    vector: List[float] = Field(..., description="Embedding vector (generated externally)")
    chunk_index: Optional[int] = Field(None, description="Sequence number in document")
    token_count: Optional[int] = Field(None, description="Token count")
    metadata: Optional[Dict[str, Any]] = Field(default={}, description="Extended metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "chunk_id": "doc_001_0",
                "doc_id": "doc_001",
                "content": "情报必须及时提供给需要它的人。",
                "vector": [0.1, 0.2, 0.3],
                "chunk_index": 0,
                "token_count": 15,
                "metadata": {"page": 1}
            }
        }


class ChunkCreateES(BaseModel):
    """Model for creating a chunk in ES (text only, no vector)"""

    chunk_id: str = Field(..., description="Chunk unique ID")
    doc_id: str = Field(..., description="Associated document ID")
    content: str = Field(..., description="Chunk text content")

    class Config:
        json_schema_extra = {
            "example": {
                "chunk_id": "doc_001_0",
                "doc_id": "doc_001",
                "content": "情报必须及时提供给需要它的人。"
            }
        }


class ChunkCreateMilvus(BaseModel):
    """Model for creating a chunk in Milvus (vector only, no text content)"""

    chunk_id: str = Field(..., description="Chunk unique ID")
    doc_id: str = Field(..., description="Associated document ID")
    vector: List[float] = Field(..., description="Embedding vector")

    class Config:
        json_schema_extra = {
            "example": {
                "chunk_id": "doc_001_0",
                "doc_id": "doc_001",
                "vector": [0.1, 0.2, 0.3]
            }
        }


class ChunkResponse(BaseModel):
    """Model for chunk response"""

    chunk_id: str
    doc_id: str
    content: str
    chunk_index: Optional[int]
    token_count: Optional[int]
    metadata: Optional[Dict[str, Any]]
    update_time: Optional[str]

    class Config:
        from_attributes = True


class BulkChunkCreate(BaseModel):
    """Model for bulk creating chunks"""

    chunks: List[ChunkCreate] = Field(..., description="List of chunks to create")


class BulkChunkCreateES(BaseModel):
    """Model for bulk creating chunks in ES"""

    chunks: List[ChunkCreateES] = Field(..., description="List of chunks to create")


class BulkChunkCreateMilvus(BaseModel):
    """Model for bulk creating chunks in Milvus"""

    chunks: List[ChunkCreateMilvus] = Field(..., description="List of chunks to create")


# ==================== Search Models ====================

class TextSearchQuery(BaseModel):
    """Model for text search query"""

    query: str = Field(..., description="Search query text")
    top_k: int = Field(default=10, description="Number of results")
    doc_id: Optional[str] = Field(None, description="Filter by document ID")

    class Config:
        json_schema_extra = {
            "example": {
                "query": "情报共享原则",
                "top_k": 5,
                "doc_id": "doc_001"
            }
        }


class VectorSearchQuery(BaseModel):
    """Model for vector similarity search"""

    vector: List[float] = Field(..., description="Query vector")
    top_k: int = Field(default=10, description="Number of results")
    filter_expr: Optional[str] = Field(None, description="Filter expression")

    class Config:
        json_schema_extra = {
            "example": {
                "vector": [0.1, 0.2, 0.3],
                "top_k": 10,
                "filter_expr": 'doc_id == "doc_001"'
            }
        }


class HybridSearchQuery(BaseModel):
    """Model for hybrid search (ES + Milvus)"""

    query_text: str = Field(..., description="Text query for ES")
    query_vector: List[float] = Field(..., description="Query vector for Milvus")
    top_k: int = Field(default=10, description="Number of results per database")
    doc_id: Optional[str] = Field(None, description="Filter by document ID")

    class Config:
        json_schema_extra = {
            "example": {
                "query_text": "情报共享原则",
                "query_vector": [0.1, 0.2, 0.3],
                "top_k": 5,
                "doc_id": "doc_001"
            }
        }


class SearchResult(BaseModel):
    """Model for search result"""

    chunk_id: str
    doc_id: str
    content: str
    metadata: Optional[Dict[str, Any]] = None
    score: Optional[float] = None
    search_type: Optional[str] = None  # "text" or "vector"


class SearchResponse(BaseModel):
    """Model for search response"""

    results: List[SearchResult]
    total: int
    search_type: str  # "text", "vector", or "hybrid"


# ==================== Response Models ====================

class InsertResponse(BaseModel):
    """Model for insert response"""

    success: bool
    id: Optional[str] = None
    message: str


class BulkInsertResponse(BaseModel):
    """Model for bulk insert response"""

    success: bool
    success_count: int
    failed_count: int
    ids: Optional[List[str]] = None
    message: str