"""
MySQL service layer - The single source of truth
"""
from typing import List, Dict, Any, Optional
import logging

from app.core.mysql_client import get_mysql_client, init_db
from app.models.knowledge import (
    DocumentCreate,
    DocumentResponse,
    ChunkCreate,
    ChunkResponse,
    InsertResponse,
    BulkInsertResponse
)

logger = logging.getLogger(__name__)


class MySQLService:
    """MySQL service for document and chunk management"""

    def __init__(self):
        self.client = get_mysql_client()

    def initialize_database(self) -> bool:
        """Initialize database tables"""
        try:
            init_db()
            logger.info("Database tables initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize database tables: {e}")
            return False

    # ==================== Document Operations ====================

    def create_document(self, doc: DocumentCreate) -> InsertResponse:
        """Create a new document record"""
        try:
            result = self.client.create_document(
                doc_id=doc.doc_id,
                doc_name=doc.doc_name,
                file_path=doc.file_path,
                file_size=doc.file_size,
                status=doc.status,
                user_id=doc.user_id
            )

            if result:
                return InsertResponse(
                    success=True,
                    id=result.doc_id,
                    message="Document created successfully"
                )
            else:
                return InsertResponse(
                    success=False,
                    message="Failed to create document"
                )

        except Exception as e:
            logger.error(f"Error creating document: {e}")
            return InsertResponse(success=False, message=f"Error: {str(e)}")

    def get_document(self, doc_id: str) -> Optional[DocumentResponse]:
        """Get document by ID"""
        try:
            doc = self.client.get_document(doc_id)
            if doc:
                return DocumentResponse(
                    doc_id=doc.doc_id,
                    doc_name=doc.doc_name,
                    file_path=doc.file_path,
                    file_size=doc.file_size,
                    status=doc.status,
                    user_id=doc.user_id,
                    create_time=doc.create_time.isoformat() if doc.create_time else None
                )
            return None
        except Exception as e:
            logger.error(f"Error getting document: {e}")
            return None

    def update_document_status(self, doc_id: str, status: str) -> bool:
        """Update document status"""
        return self.client.update_document_status(doc_id, status)

    def delete_document(self, doc_id: str) -> bool:
        """Delete document and its chunks"""
        return self.client.delete_document(doc_id)

    # ==================== Chunk Operations ====================

    def create_chunk(self, chunk: ChunkCreate) -> InsertResponse:
        """Create a new chunk record"""
        try:
            result = self.client.create_chunk(
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                token_count=chunk.token_count,
                metadata=chunk.metadata
            )

            if result:
                return InsertResponse(
                    success=True,
                    id=result.chunk_id,
                    message="Chunk created successfully"
                )
            else:
                return InsertResponse(
                    success=False,
                    message="Failed to create chunk"
                )

        except Exception as e:
            logger.error(f"Error creating chunk: {e}")
            return InsertResponse(success=False, message=f"Error: {str(e)}")

    def get_chunk(self, chunk_id: str) -> Optional[ChunkResponse]:
        """Get chunk by ID"""
        try:
            chunk = self.client.get_chunk(chunk_id)
            if chunk:
                # Convert metadata to dict if it's not already
                metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}

                return ChunkResponse(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    token_count=chunk.token_count,
                    metadata=metadata,
                    update_time=chunk.update_time.isoformat() if chunk.update_time else None
                )
            return None
        except Exception as e:
            logger.error(f"Error getting chunk: {e}")
            return None

    def get_chunks_by_doc(self, doc_id: str) -> List[ChunkResponse]:
        """Get all chunks for a document"""
        try:
            chunks = self.client.get_chunks_by_doc(doc_id)
            return [
                ChunkResponse(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    token_count=chunk.token_count,
                    metadata=chunk.metadata if isinstance(chunk.metadata, dict) else {},
                    update_time=chunk.update_time.isoformat() if chunk.update_time else None
                )
                for chunk in chunks
            ]
        except Exception as e:
            logger.error(f"Error getting chunks: {e}")
            return []

    def delete_chunk(self, chunk_id: str) -> bool:
        """Delete chunk by ID"""
        return self.client.delete_chunk(chunk_id)

    def bulk_create_chunks(self, chunks: List[ChunkCreate]) -> BulkInsertResponse:
        """Bulk create chunks"""
        try:
            chunk_data = [
                {
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "content": chunk.content,
                    "chunk_index": chunk.chunk_index,
                    "token_count": chunk.token_count,
                    "metadata": chunk.metadata
                }
                for chunk in chunks
            ]

            success_count, failed_count = self.client.bulk_create_chunks(chunk_data)

            return BulkInsertResponse(
                success=success_count > 0,
                success_count=success_count,
                failed_count=failed_count,
                ids=[chunk.chunk_id for chunk in chunks] if success_count > 0 else None,
                message=f"Bulk insert completed: {success_count} successful, {failed_count} failed"
            )

        except Exception as e:
            logger.error(f"Error in bulk create chunks: {e}")
            return BulkInsertResponse(
                success=False,
                success_count=0,
                failed_count=len(chunks),
                message=f"Error: {str(e)}"
            )


# Global MySQL service instance
mysql_service = None


def get_mysql_service() -> MySQLService:
    """Get or create MySQL service instance"""
    global mysql_service
    if mysql_service is None:
        mysql_service = MySQLService()
    return mysql_service