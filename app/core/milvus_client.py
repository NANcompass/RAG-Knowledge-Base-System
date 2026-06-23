"""
Milvus database connection and operations
Vector search index only - no text fields
"""
from pymilvus import (
    connections,
    Collection,
    FieldSchema,
    CollectionSchema,
    DataType,
    utility
)
from typing import List, Dict, Any, Optional
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class MilvusClient:
    """Milvus client wrapper for vector search only"""

    def __init__(self):
        """Initialize Milvus connection"""
        try:
            connections.connect(
                alias="default",
                host=settings.MILVUS_HOST,
                port=settings.MILVUS_PORT,
                user=settings.MILVUS_USER if settings.MILVUS_USER else None,
                password=settings.MILVUS_PASSWORD if settings.MILVUS_PASSWORD else None
            )

            logger.info(f"Connected to Milvus at {settings.MILVUS_HOST}:{settings.MILVUS_PORT}")

        except Exception as e:
            logger.error(f"Failed to initialize Milvus client: {e}")
            raise

    def create_collection(self, collection_name: str = None) -> bool:
        """
        Create a collection with RAG-optimized schema for vector search only

        Args:
            collection_name: Name of the collection (uses default from settings if not provided)

        Returns:
            bool: Success status
        """
        if collection_name is None:
            collection_name = settings.MILVUS_COLLECTION

        try:
            # Use GrpcHandler to create collection directly without has_collection check
            from pymilvus.client.grpc_handler import GrpcHandler

            handler = GrpcHandler(host=settings.MILVUS_HOST, port=settings.MILVUS_PORT)

            # Define fields in dict format (required by GrpcHandler)
            # Add kb_id field for multi-knowledge-base support
            fields = {
                "fields": [
                    {
                        "name": "chunk_id",
                        "type": DataType.VARCHAR,
                        "is_primary": True,
                        "auto_id": False,
                        "params": {"max_length": 64}
                    },
                    {
                        "name": "doc_id",
                        "type": DataType.VARCHAR,
                        "params": {"max_length": 64}
                    },
                    {
                        "name": "kb_id",
                        "type": DataType.VARCHAR,
                        "params": {"max_length": 64}
                    },
                    {
                        "name": "doc_name",
                        "type": DataType.VARCHAR,
                        "params": {"max_length": 255}
                    },
                    {
                        "name": "vector",
                        "type": DataType.FLOAT_VECTOR,
                        "params": {"dim": settings.VECTOR_DIMENSION}
                    }
                ],
                "description": "RAG Vector Index Collection with Multi-KB Support"
            }

            # Create collection using raw gRPC
            handler.create_collection(
                collection_name=collection_name,
                fields=fields
            )

            logger.info(f"Created collection: {collection_name}")

            # Get collection and create index
            collection = Collection(name=collection_name)
            index_params = {
                "metric_type": "L2",
                "index_type": "IVF_FLAT",
                "params": {"nlist": 1024}
            }
            collection.create_index(field_name="vector", index_params=index_params)

            # Load collection into memory
            collection.load()

            logger.info(f"Collection initialized successfully: {collection_name}")
            return True

        except Exception as e:
            error_msg = str(e).lower()
            # If collection already exists, it's OK
            if "already exists" in error_msg or "duplicate" in error_msg:
                logger.info(f"Collection already exists: {collection_name}")
                # Try to load it
                try:
                    collection = Collection(name=collection_name)
                    collection.load()
                    logger.info(f"Collection loaded successfully: {collection_name}")
                except Exception as load_error:
                    logger.warning(f"Collection exists but failed to load: {load_error}")
                return True

            logger.error(f"Failed to create collection {collection_name}: {e}")
            import traceback
            traceback.print_exc()
            return False

    def insert_chunk(self, chunk_id: str, doc_id: str, kb_id: str, doc_name: str, vector: List[float]) -> bool:
        """
        Insert a chunk for vector search

        Args:
            chunk_id: Chunk unique ID
            doc_id: Document ID
            kb_id: Knowledge base ID
            doc_name: Document name (redundant for retrieval)
            vector: Embedding vector

        Returns:
            bool: Success status
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)

            data = [[chunk_id], [doc_id], [kb_id], [doc_name], [vector]]
            collection.insert(data)
            collection.flush()

            logger.info(f"Inserted chunk into Milvus: {chunk_id} in KB: {kb_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to insert chunk {chunk_id} into Milvus: {e}")
            return False

    def bulk_insert_chunks(self, chunks: List[Dict[str, Any]]) -> tuple:
        """
        Bulk insert chunks

        Args:
            chunks: List of chunk dictionaries with chunk_id, doc_id, kb_id, doc_name, vector

        Returns:
            tuple: (success_count, failed_count)
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)

            # Prepare data
            chunk_ids = [chunk["chunk_id"] for chunk in chunks]
            doc_ids = [chunk["doc_id"] for chunk in chunks]
            kb_ids = [chunk["kb_id"] for chunk in chunks]
            doc_names = [chunk["doc_name"] for chunk in chunks]
            vectors = [chunk["vector"] for chunk in chunks]

            data = [chunk_ids, doc_ids, kb_ids, doc_names, vectors]
            result = collection.insert(data)
            collection.flush()

            success_count = len(result.primary_keys)
            logger.info(f"Milvus bulk insert: {success_count} successful")

            return success_count, 0

        except Exception as e:
            logger.error(f"Failed to bulk insert chunks to Milvus: {e}")
            return 0, len(chunks)

    def search_vector(
        self,
        query_vector: List[float],
        kb_ids: List[str],
        top_k: int = 10,
        filter_expr: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search chunks by vector similarity within knowledge bases

        Args:
            query_vector: Query vector
            kb_ids: Knowledge base IDs (list, required filter)
            top_k: Number of results
            filter_expr: Optional additional filter expression

        Returns:
            List of search results
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)

            # Ensure collection is loaded
            try:
                collection.load()
            except Exception as load_error:
                # If load fails due to missing index, create it first
                if "index not found" in str(load_error).lower():
                    logger.info("Index not found, creating index...")
                    collection.create_index(
                        field_name="vector",
                        index_params={
                            "metric_type": "L2",
                            "index_type": "IVF_FLAT",
                            "params": {"nlist": 1024}
                        }
                    )
                    collection.load()
                else:
                    raise load_error

            search_params = {"metric_type": "L2", "params": {"nprobe": 10}}

            # Build filter expression with kb_ids (using IN operator)
            kb_filter = f'kb_id in {kb_ids}'
            if filter_expr:
                final_filter = f'{kb_filter} and {filter_expr}'
            else:
                final_filter = kb_filter

            results = collection.search(
                data=[query_vector],
                anns_field="vector",
                param=search_params,
                limit=top_k,
                expr=final_filter,
                output_fields=["chunk_id", "doc_id", "kb_id", "doc_name"]
            )

            # Format results
            formatted_results = []
            for hits in results:
                for hit in hits:
                    # Use hit.id or hit.fields for chunk_id
                    chunk_id = hit.id if hasattr(hit, 'id') else hit.fields.get('chunk_id')
                    formatted_results.append({
                        "chunk_id": chunk_id,
                        "doc_id": hit.fields.get('doc_id') if hasattr(hit, 'fields') else None,
                        "kb_id": hit.fields.get('kb_id') if hasattr(hit, 'fields') else None,
                        "doc_name": hit.fields.get('doc_name') if hasattr(hit, 'fields') else None,
                        "distance": hit.distance
                    })

            logger.info(f"Milvus vector search returned {len(formatted_results)} results from KB: {kb_ids}")
            return formatted_results

        except Exception as e:
            logger.error(f"Failed to search vector in Milvus: {e}")
            import traceback
            traceback.print_exc()
            return []

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a chunk by ID

        Args:
            chunk_id: Chunk ID

        Returns:
            Chunk if found, None otherwise
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)
            collection.load()

            results = collection.query(
                expr=f'chunk_id == "{chunk_id}"',
                output_fields=["chunk_id", "doc_id", "kb_id", "doc_name", "vector"]
            )

            if results:
                return results[0]
            return None

        except Exception as e:
            logger.error(f"Failed to get chunk {chunk_id} from Milvus: {e}")
            return None

    def delete_chunk(self, chunk_id: str) -> bool:
        """
        Delete a chunk by ID

        Args:
            chunk_id: Chunk ID

        Returns:
            bool: Success status
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)
            collection.delete(expr=f'chunk_id == "{chunk_id}"')
            collection.flush()

            logger.info(f"Deleted chunk from Milvus: {chunk_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete chunk {chunk_id} from Milvus: {e}")
            return False

    def delete_chunks_by_doc(self, doc_id: str, kb_id: str) -> bool:
        """
        Delete all chunks for a document in a knowledge base

        Args:
            doc_id: Document ID
            kb_id: Knowledge base ID

        Returns:
            bool: Success status
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)
            collection.delete(expr=f'doc_id == "{doc_id}" and kb_id == "{kb_id}"')
            collection.flush()

            logger.info(f"Deleted chunks for document: {doc_id} in KB: {kb_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete chunks for {doc_id} in KB {kb_id}: {e}")
            return False

    def delete_knowledge_base(self, kb_id: str) -> int:
        """
        Delete all chunks in a knowledge base

        Args:
            kb_id: Knowledge base ID

        Returns:
            int: Number of deleted entities
        """
        try:
            collection = Collection(settings.MILVUS_COLLECTION)
            collection.delete(expr=f'kb_id == "{kb_id}"')
            collection.flush()

            logger.info(f"Deleted chunks for knowledge base: {kb_id}")
            # Milvus doesn't return exact count, so we return a placeholder
            return 0

        except Exception as e:
            logger.error(f"Failed to delete knowledge base {kb_id}: {e}")
            return 0

    def close(self):
        """Close the Milvus connection"""
        try:
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing Milvus connection: {e}")


# Global Milvus client instance
milvus_client = None


def get_milvus_client() -> MilvusClient:
    """Get or create Milvus client instance"""
    global milvus_client
    if milvus_client is None:
        milvus_client = MilvusClient()
    return milvus_client
