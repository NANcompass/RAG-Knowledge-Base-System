"""
Milvus service layer - Vector search index
"""
from typing import List, Dict, Any, Optional
import logging

from app.core.milvus_client import get_milvus_client
from app.models.knowledge import (
    VectorSearchQuery,
    SearchResult,
    SearchResponse,
    InsertResponse,
    BulkInsertResponse
)

logger = logging.getLogger(__name__)


class MilvusService:
    """Milvus service for vector search operations"""

    def __init__(self):
        self.client = get_milvus_client()

    def initialize_collection(self) -> bool:
        """Initialize the Milvus collection"""
        return self.client.create_collection()

    def insert_chunk(self, chunk_id: str, doc_id: str, vector: List[float]) -> InsertResponse:
        """
        Insert a chunk into Milvus for vector search

        Args:
            chunk_id: Chunk unique ID
            doc_id: Document ID
            vector: Embedding vector

        Returns:
            InsertResponse with result
        """
        try:
            success = self.client.insert_chunk(chunk_id, doc_id, vector)

            if success:
                return InsertResponse(
                    success=True,
                    id=chunk_id,
                    message="Chunk inserted into Milvus successfully"
                )
            else:
                return InsertResponse(
                    success=False,
                    message="Failed to insert chunk into Milvus"
                )

        except Exception as e:
            logger.error(f"Error inserting chunk into Milvus: {e}")
            return InsertResponse(success=False, message=f"Error: {str(e)}")

    def bulk_insert_chunks(self, chunks: List[Dict[str, Any]]) -> BulkInsertResponse:
        """
        Bulk insert chunks into Milvus

        Args:
            chunks: List of chunk dictionaries

        Returns:
            BulkInsertResponse with result
        """
        try:
            success_count, failed_count = self.client.bulk_insert_chunks(chunks)

            return BulkInsertResponse(
                success=success_count > 0,
                success_count=success_count,
                failed_count=failed_count,
                ids=[chunk["chunk_id"] for chunk in chunks] if success_count > 0 else None,
                message=f"Milvus bulk insert completed: {success_count} successful, {failed_count} failed"
            )

        except Exception as e:
            logger.error(f"Error in Milvus bulk insert: {e}")
            return BulkInsertResponse(
                success=False,
                success_count=0,
                failed_count=len(chunks),
                message=f"Error: {str(e)}"
            )

    def search_vector(self, query: VectorSearchQuery) -> SearchResponse:
        """
        Search chunks by vector similarity

        Args:
            query: Vector search query

        Returns:
            SearchResponse with results
        """
        try:
            results = self.client.search_vector(
                query_vector=query.vector,
                top_k=query.top_k,
                filter_expr=query.filter_expr
            )

            search_results = [
                SearchResult(
                    chunk_id=r["chunk_id"],
                    doc_id=r["doc_id"],
                    content="",  # Milvus doesn't store content
                    score=r["distance"],
                    search_type="vector"
                )
                for r in results
            ]

            return SearchResponse(
                results=search_results,
                total=len(search_results),
                search_type="vector"
            )

        except Exception as e:
            logger.error(f"Error searching vector in Milvus: {e}")
            return SearchResponse(results=[], total=0, search_type="vector")

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """Get a chunk by ID"""
        return self.client.get_chunk(chunk_id)

    def delete_chunk(self, chunk_id: str) -> bool:
        """Delete a chunk by ID"""
        return self.client.delete_chunk(chunk_id)


# Global Milvus service instance
milvus_service = None


def get_milvus_service() -> MilvusService:
    """Get or create Milvus service instance"""
    global milvus_service
    if milvus_service is None:
        milvus_service = MilvusService()
    return milvus_service