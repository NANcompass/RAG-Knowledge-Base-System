"""
MySQL API endpoints - The single source of truth
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List

from app.models.knowledge import (
    DocumentCreate,
    DocumentResponse,
    ChunkCreate,
    ChunkResponse,
    BulkChunkCreate,
    InsertResponse,
    BulkInsertResponse
)
from app.services.mysql_service import get_mysql_service

router = APIRouter(prefix="/mysql", tags=["MySQL"])


# ==================== Document Endpoints ====================

@router.post("/init", summary="Initialize MySQL database tables")
async def initialize_database() -> Dict[str, Any]:
    """Initialize MySQL database tables"""
    service = get_mysql_service()
    success = service.initialize_database()

    if success:
        return {"success": True, "message": "MySQL database tables initialized successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to initialize MySQL database")


@router.post("/documents", response_model=InsertResponse, summary="Create a new document")
async def create_document(doc: DocumentCreate):
    """
    Create a new document record in MySQL

    - **doc_id**: Document unique ID
    - **doc_name**: File name
    - **file_path**: Physical storage path (optional)
    - **file_size**: File size in bytes (optional)
    - **status**: Parsing status (default: PENDING)
    - **user_id**: Uploader ID (optional)
    """
    service = get_mysql_service()
    return service.create_document(doc)


@router.get("/documents/{doc_id}", response_model=DocumentResponse, summary="Get document by ID")
async def get_document(doc_id: str):
    """Get a specific document by its ID"""
    service = get_mysql_service()
    doc = service.get_document(doc_id)

    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    return doc


@router.put("/documents/{doc_id}/status", summary="Update document status")
async def update_document_status(doc_id: str, status: str) -> Dict[str, Any]:
    """Update document parsing status"""
    service = get_mysql_service()
    success = service.update_document_status(doc_id, status)

    if success:
        return {"success": True, "message": f"Document {doc_id} status updated to {status}"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to update document {doc_id}")


@router.delete("/documents/{doc_id}", summary="Delete document")
async def delete_document(doc_id: str) -> Dict[str, Any]:
    """
    Delete document and all its chunks from MySQL

    **Note**: This only deletes from MySQL. You need to manually delete from ES and Milvus.
    """
    service = get_mysql_service()
    success = service.delete_document(doc_id)

    if success:
        return {"success": True, "message": f"Document {doc_id} deleted successfully"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete document {doc_id}")


# ==================== Chunk Endpoints ====================

@router.post("/chunks", response_model=InsertResponse, summary="Create a new chunk")
async def create_chunk(chunk: ChunkCreate):
    """
    Create a new chunk in MySQL (does NOT include vector in MySQL)

    - **chunk_id**: Chunk unique ID
    - **doc_id**: Associated document ID
    - **content**: Chunk text content
    - **vector**: Embedding vector (not stored in MySQL, only used for ES/Milvus)
    - **chunk_index**: Sequence number in document (optional)
    - **token_count**: Token count (optional)
    - **metadata**: Extended metadata (optional)
    """
    service = get_mysql_service()
    return service.create_chunk(chunk)


@router.post("/chunks/bulk", response_model=BulkInsertResponse, summary="Bulk create chunks")
async def bulk_create_chunks(chunks: BulkChunkCreate):
    """Bulk create chunks in MySQL"""
    service = get_mysql_service()
    return service.bulk_create_chunks(chunks.chunks)


@router.get("/chunks/{chunk_id}", response_model=ChunkResponse, summary="Get chunk by ID")
async def get_chunk(chunk_id: str):
    """Get a specific chunk by its ID"""
    service = get_mysql_service()
    chunk = service.get_chunk(chunk_id)

    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found")

    return chunk


@router.get("/documents/{doc_id}/chunks", response_model=List[ChunkResponse], summary="Get all chunks for a document")
async def get_chunks_by_document(doc_id: str):
    """Get all chunks for a specific document"""
    service = get_mysql_service()
    chunks = service.get_chunks_by_doc(doc_id)
    return chunks


@router.delete("/chunks/{chunk_id}", summary="Delete chunk")
async def delete_chunk(chunk_id: str) -> Dict[str, Any]:
    """
    Delete chunk from MySQL

    **Note**: This only deletes from MySQL. You need to manually delete from ES and Milvus.
    """
    service = get_mysql_service()
    success = service.delete_chunk(chunk_id)

    if success:
        return {"success": True, "message": f"Chunk {chunk_id} deleted successfully"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete chunk {chunk_id}")