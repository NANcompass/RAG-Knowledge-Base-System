"""
Elasticsearch API endpoints - Text search index
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app.models.knowledge import (
    ChunkCreateES,
    BulkChunkCreateES,
    TextSearchQuery,
    SearchResponse,
    InsertResponse,
    BulkInsertResponse
)
from app.services.es_service import get_es_service

router = APIRouter(prefix="/es", tags=["Elasticsearch"])


@router.post("/init", summary="Initialize Elasticsearch index")
async def initialize_index() -> Dict[str, Any]:
    """
    Initialize the Elasticsearch index with text-only mappings for RAG knowledge chunks
    """
    service = get_es_service()
    success = service.initialize_index()

    if success:
        return {"success": True, "message": "Elasticsearch index initialized successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to initialize Elasticsearch index")


@router.post("/chunks", response_model=InsertResponse, summary="Insert a chunk for text search")
async def insert_chunk(chunk: ChunkCreateES):
    """
    Insert a chunk into Elasticsearch for text search

    **Note**: Only text fields are stored in ES (no vector)

    - **chunk_id**: Chunk unique ID
    - **doc_id**: Document ID
    - **content**: Text content (for text search)
    """
    service = get_es_service()
    return service.insert_chunk(
        chunk_id=chunk.chunk_id,
        doc_id=chunk.doc_id,
        content=chunk.content,
    )


@router.post("/chunks/bulk", response_model=BulkInsertResponse, summary="Bulk insert chunks")
async def bulk_insert_chunks(chunks: BulkChunkCreateES):
    """
    Bulk insert chunks into Elasticsearch for text search

    **Note**: Only text fields are stored in ES (no vector)
    """
    service = get_es_service()

    chunk_data = [
        {
            "chunk_id": chunk.chunk_id,
            "doc_id": chunk.doc_id,
            "content": chunk.content
        }
        for chunk in chunks.chunks
    ]

    return service.bulk_insert_chunks(chunk_data)


@router.post("/search", response_model=SearchResponse, summary="Text search")
async def search_text(query: TextSearchQuery):
    """
    Search chunks by text query

    - **query**: Search query text
    - **top_k**: Number of results to return (default: 10)
    - **doc_id**: Filter by document ID (optional)
    """
    service = get_es_service()
    return service.search_text(query)


@router.get("/chunks/{chunk_id}", summary="Get chunk by ID")
async def get_chunk(chunk_id: str) -> Dict[str, Any]:
    """Get a specific chunk by its ID from Elasticsearch"""
    service = get_es_service()
    chunk = service.get_chunk(chunk_id)

    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found in Elasticsearch")

    return chunk


@router.delete("/chunks/{chunk_id}", summary="Delete chunk by ID")
async def delete_chunk(chunk_id: str) -> Dict[str, Any]:
    """Delete a specific chunk by its ID from Elasticsearch"""
    service = get_es_service()
    success = service.delete_chunk(chunk_id)

    if success:
        return {"success": True, "message": f"Chunk {chunk_id} deleted from Elasticsearch"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete chunk {chunk_id}")