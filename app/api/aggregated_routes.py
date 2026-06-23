"""
聚合业务接口 - API 路由
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app.models.aggregated import (
    BulkInsertRequest,
    BulkInsertResponse,
    HybridSearchRequest,
    HybridSearchResponse,
    DeleteRequest,
    DeleteResponse,
    DeleteKnowledgeBaseRequest,
    DeleteKnowledgeBaseResponse,
    InitResponse,
    # 底层原子接口模型
    MySQLBulkRequest,
    ESBulkRequest,
    ESSearchRequest,
    MilvusBulkRequest,
    MilvusSearchRequest
)
from app.services.aggregated_service import get_aggregated_service

router = APIRouter(prefix="/api", tags=["Aggregated Business API"])


# ==================== 聚合业务接口 ====================

@router.post("/init", response_model=InitResponse, summary="统一初始化所有数据库")
async def initialize_all():
    """
    统一初始化接口 - 一次性创建MySQL(2张表)、ES(1个索引)、Milvus(1个Collection)

    **无参数输入**

    **返回**: 成功或失败消息
    """
    service = get_aggregated_service()
    success = service.initialize_all()

    if success:
        return InitResponse(success=True, message="All databases initialized successfully.")
    else:
        raise HTTPException(status_code=500, detail="Failed to initialize databases")


@router.post("/documents/bulk", response_model=BulkInsertResponse, summary="批量插入文档")
async def bulk_insert_document(request: BulkInsertRequest):
    """
    批量插入接口 - 接收文档及其全量切片

    **顺序**: MySQL -> ES -> Milvus

    **覆盖更新**: 如果文档ID已存在，自动删除旧文档并插入新文档（覆盖更新）

    **失败处理**: 任一步骤失败，MySQL文档状态置为 FAILED

    **请求体**:
    - kb_id: 知识库ID
    - doc_id: 文档唯一ID
    - doc_name: 文档名称
    - chunks: 切片列表 (包含 chunk_id, content, vector)

    **使用场景**:
    - 新文档插入
    - 文档内容更新（自动覆盖旧版本）
    - 文档重新处理（如切片策略变更）
    """
    service = get_aggregated_service()
    result = service.bulk_insert_document(request)

    if result["success"]:
        return BulkInsertResponse(success=True, message=result["message"])
    else:
        raise HTTPException(status_code=500, detail=result["message"])


@router.post("/search/hybrid", response_model=HybridSearchResponse, summary="混合检索")
async def hybrid_search(request: HybridSearchRequest):
    """
    混合检索接口 - ES文本检索 + Milvus向量检索

    **去重逻辑**:
    - 按chunk_id去重
    - ES结果已含content和doc_name
    - Milvus结果含doc_name，需从MySQL补全content
    - 优先保留ES结果

    **请求体**:
    - kb_id: 知识库ID，锁定搜索范围
    - query_text: 文本检索关键词
    - query_vector: 向量检索查询向量
    - top_k: 每种检索返回数量

    **返回**: 去重后的结果列表，标记 score_type (es_score 或 milvus_score)
    """
    service = get_aggregated_service()
    result = service.hybrid_search(request)

    return HybridSearchResponse(results=result["results"])


@router.post("/documents/delete", response_model=DeleteResponse, summary="删除文档")
async def delete_documents(request: DeleteRequest):
    """
    删除文档接口 - 支持单个或批量删除

    **请求体**:
    - kb_id: 知识库ID
    - doc_ids: 文档ID列表（可以是单个或多个）

    **示例 - 删除单个文档**:
    ```json
    {
      "kb_id": "kb_finance",
      "doc_ids": ["doc_001"]
    }
    ```

    **示例 - 刹量删除**:
    ```json
    {
      "kb_id": "kb_finance",
      "doc_ids": ["doc_001", "doc_002", "doc_003"]
    }
    ```

    **返回**:
    - success_count: 成功删除的文档数量
    - failed_count: 失败的文档数量
    - failed_docs: 失败的文档ID列表
    """
    service = get_aggregated_service()
    result = service.batch_delete_documents(kb_id=request.kb_id, doc_ids=request.doc_ids)

    return DeleteResponse(
        success=result["success"],
        success_count=result["success_count"],
        failed_count=result["failed_count"],
        failed_docs=result["failed_docs"],
        message=result["message"]
    )


@router.post("/knowledge-bases/delete", response_model=DeleteKnowledgeBaseResponse, summary="删除知识库")
async def delete_knowledge_base(request: DeleteKnowledgeBaseRequest):
    """
    删除知识库接口 - 删除整个知识库及其所有文档

    **警告**: 此操作将删除该知识库下的所有文档和切片，不可恢复！

    **请求体**:
    - kb_id: 要删除的知识库ID

    **返回**:
    - deleted_doc_count: 删除的文档数量
    - deleted_chunk_count: 删除的切片数量
    """
    service = get_aggregated_service()
    result = service.delete_knowledge_base(kb_id=request.kb_id)

    if result["success"]:
        return DeleteKnowledgeBaseResponse(
            success=True,
            deleted_doc_count=result["deleted_doc_count"],
            deleted_chunk_count=result["deleted_chunk_count"],
            message=result["message"]
        )
    else:
        raise HTTPException(status_code=500, detail=result["message"])


# ==================== 底层原子接口 ====================

# MySQL原子接口

@router.post("/mysql/chunks/bulk", summary="MySQL批量插入切片")
async def mysql_bulk_insert(request: MySQLBulkRequest) -> Dict[str, Any]:
    """
    MySQL原子接口 - 批量插入切片记录

    **请求体**:
    - chunks: 切片列表 (chunk_id, doc_id, content)
    """
    from app.core.mysql_client import get_mysql_client
    client = get_mysql_client()

    chunks_data = [chunk.dict() for chunk in request.chunks]
    success_count, failed_count = client.bulk_create_chunks(chunks_data)

    return {
        "success": success_count > 0,
        "success_count": success_count,
        "failed_count": failed_count,
        "message": f"MySQL bulk insert: {success_count} successful, {failed_count} failed"
    }


@router.delete("/mysql/chunks/{doc_id}", summary="MySQL删除文档切片")
async def mysql_delete_chunks(doc_id: str, kb_id: str) -> Dict[str, Any]:
    """
    MySQL原子接口 - 根据文档ID和知识库ID删除切片

    **路径参数**:
    - doc_id: 文档ID

    **查询参数**:
    - kb_id: 知识库ID
    """
    from app.core.mysql_client import get_mysql_client
    client = get_mysql_client()

    success = client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)

    if success:
        return {"success": True, "message": f"MySQL chunks for document {doc_id} in KB {kb_id} deleted"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete MySQL chunks for {doc_id} in KB {kb_id}")


# Elasticsearch原子接口

@router.post("/es/chunks/bulk", summary="ES批量插入切片")
async def es_bulk_insert(request: ESBulkRequest) -> Dict[str, Any]:
    """
    ES原子接口 - 批量插入文本索引

    **请求体**:
    - chunks: 切片列表 (chunk_id, doc_id, doc_name, content)
    """
    from app.core.es_client import get_es_client
    client = get_es_client()

    chunks_data = [chunk.dict() for chunk in request.chunks]
    success_count, failed_count = client.bulk_insert_chunks(chunks_data)

    return {
        "success": success_count > 0,
        "success_count": success_count,
        "failed_count": failed_count,
        "message": f"ES bulk insert: {success_count} successful, {failed_count} failed"
    }


@router.post("/es/search", summary="ES文本检索")
async def es_search(request: ESSearchRequest) -> Dict[str, Any]:
    """
    ES原子接口 - 纯文本单路检索

    **请求体**:
    - kb_id: 知识库ID（单个或多个，多个用逗号分隔，如 "kb_finance,kb_hr"）
    - query: 检索关键词
    - top_k: 返回数量
    """
    from app.core.es_client import get_es_client
    client = get_es_client()

    kb_ids = request.get_kb_ids()
    results = client.search_text(query_text=request.query, kb_ids=kb_ids, top_k=request.top_k)

    return {
        "success": True,
        "results": results,
        "total": len(results)
    }


@router.delete("/es/chunks/{doc_id}", summary="ES删除文档切片")
async def es_delete_chunks(doc_id: str, kb_id: str) -> Dict[str, Any]:
    """
    ES原子接口 - 根据文档ID和知识库ID批量删除

    **路径参数**:
    - doc_id: 文档ID

    **查询参数**:
    - kb_id: 知识库ID
    """
    from app.core.es_client import get_es_client
    client = get_es_client()

    success = client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)

    if success:
        return {"success": True, "message": f"ES chunks for document {doc_id} in KB {kb_id} deleted"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete ES chunks for {doc_id} in KB {kb_id}")


# Milvus原子接口

@router.post("/milvus/chunks/bulk", summary="Milvus批量插入向量")
async def milvus_bulk_insert(request: MilvusBulkRequest) -> Dict[str, Any]:
    """
    Milvus原子接口 - 批量插入向量索引

    **请求体**:
    - chunks: 切片列表 (chunk_id, doc_id, doc_name, vector)
    """
    from app.core.milvus_client import get_milvus_client
    client = get_milvus_client()

    chunks_data = [chunk.dict() for chunk in request.chunks]
    success_count, failed_count = client.bulk_insert_chunks(chunks_data)

    return {
        "success": success_count > 0,
        "success_count": success_count,
        "failed_count": failed_count,
        "message": f"Milvus bulk insert: {success_count} successful, {failed_count} failed"
    }


@router.post("/milvus/search", summary="Milvus向量检索")
async def milvus_search(request: MilvusSearchRequest) -> Dict[str, Any]:
    """
    Milvus原子接口 - 纯向量单路检索

    **请求体**:
    - kb_id: 知识库ID（单个或多个，多个用逗号分隔，如 "kb_finance,kb_hr"）
    - vector: 查询向量
    - top_k: 返回数量
    """
    from app.core.milvus_client import get_milvus_client
    client = get_milvus_client()

    kb_ids = request.get_kb_ids()
    results = client.search_vector(query_vector=request.vector, kb_ids=kb_ids, top_k=request.top_k)

    return {
        "success": True,
        "results": results,
        "total": len(results)
    }


@router.delete("/milvus/chunks/{doc_id}", summary="Milvus删除文档向量")
async def milvus_delete_chunks(doc_id: str, kb_id: str) -> Dict[str, Any]:
    """
    Milvus原子接口 - 根据文档ID和知识库ID批量删除

    **路径参数**:
    - doc_id: 文档ID

    **查询参数**:
    - kb_id: 知识库ID
    """
    from app.core.milvus_client import get_milvus_client
    client = get_milvus_client()

    success = client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)

    if success:
        return {"success": True, "message": f"Milvus chunks for document {doc_id} in KB {kb_id} deleted"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete Milvus chunks for {doc_id} in KB {kb_id}")