"""
Main FastAPI application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.core.config import settings
from app.api import aggregated_routes  # 新的聚合路由

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
RAG Knowledge Base HTTP Service with Three-Database Architecture

## Architecture

**MySQL (Single Source of Truth)**:
- Stores all document metadata and chunk content
- Primary data storage for RAG system

**Elasticsearch (Text Search Index)**:
- Provides full-text search capabilities
- Stores: chunk_id, doc_id, doc_name, content

**Milvus (Vector Search Index)**:
- Provides vector similarity search
- Stores: chunk_id, doc_id, doc_name, vector

## API Design

**Business Aggregation APIs** (/api/):
- POST /api/init - Initialize all databases
- POST /api/documents/bulk - Bulk insert document with chunks
- POST /api/search/hybrid - Hybrid search (ES + Milvus)
- DELETE /api/documents/{doc_id} - Delete document from all databases

**Atomic APIs** (/api/mysql/, /api/es/, /api/milvus/):
- Low-level operations for each database
"""
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(aggregated_routes.router)


@app.on_event("startup")
async def startup_event():
    """Application startup"""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info("=" * 60)
    logger.info("Database Connections:")
    logger.info(f"  MySQL: {settings.MYSQL_HOST}:{settings.MYSQL_PORT}/{settings.MYSQL_DATABASE}")
    logger.info(f"  Elasticsearch: {settings.ES_HOST}:{settings.ES_PORT}")
    logger.info(f"  Milvus: {settings.MILVUS_HOST}:{settings.MILVUS_PORT}")
    logger.info("=" * 60)
    logger.info(f"Embedding Service: {settings.EMBEDDING_URL} (for testing only)")
    logger.info(f"Vector Dimension: {settings.VECTOR_DIMENSION}")


@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown"""
    logger.info("Shutting down application")

    # Close database connections
    from app.core.es_client import get_es_client
    from app.core.milvus_client import get_milvus_client

    try:
        es_client = get_es_client()
        es_client.close()
    except Exception as e:
        logger.error(f"Error closing ES client: {e}")

    try:
        milvus_client = get_milvus_client()
        milvus_client.close()
    except Exception as e:
        logger.error(f"Error closing Milvus client: {e}")


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint"""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "architecture": {
            "mysql": "Single source of truth (document & chunk storage)",
            "elasticsearch": "Text search index (with doc_name redundancy)",
            "milvus": "Vector search index (with doc_name redundancy)"
        },
        "endpoints": {
            "aggregated": "/api",
            "init": "/api/init",
            "documents": "/api/documents",
            "search": "/api/search",
            "mysql": "/api/mysql",
            "elasticsearch": "/api/es",
            "milvus": "/api/milvus",
            "docs": "/docs",
            "openapi": "/openapi.json"
        }
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "databases": {
            "mysql": f"{settings.MYSQL_HOST}:{settings.MYSQL_PORT}",
            "elasticsearch": f"{settings.ES_HOST}:{settings.ES_PORT}",
            "milvus": f"{settings.MILVUS_HOST}:{settings.MILVUS_PORT}"
        }
    }