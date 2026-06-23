"""
聚合数据模型 - 业务层接口模型
"""
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional


# ==================== 请求模型 ====================

class BulkInsertRequest(BaseModel):
    """批量插入请求 - 文档+切片"""
    kb_id: str = Field(..., description="知识库ID")
    doc_id: str = Field(..., description="文档唯一ID (建议使用文件MD5)")
    doc_name: str = Field(..., description="文档名称")
    chunks: List[Dict[str, Any]] = Field(..., description="切片列表")

    class Config:
        json_schema_extra = {
            "example": {
                "kb_id": "kb_finance_001",
                "doc_id": "doc_01",
                "doc_name": "手册.txt",
                "chunks": [
                    {
                        "chunk_id": "doc_01_0",
                        "content": "第一段文本内容",
                        "vector": [0.012, -0.345, 0.891]
                    }
                ]
            }
        }


class HybridSearchRequest(BaseModel):
    """混合检索请求"""
    kb_id: str = Field(..., description="知识库ID，锁定搜索范围（单个或多个，多个用逗号分隔，如 'kb_finance,kb_hr'）")
    query_text: str = Field(..., description="文本检索关键词")
    query_vector: List[float] = Field(..., description="向量检索的查询向量")
    top_k: int = Field(default=10, description="每种检索返回数量")

    class Config:
        json_schema_extra = {
            "example": {
                "kb_id": "kb_finance",
                "query_text": "检索关键词",
                "query_vector": [0.012, -0.345, 0.891],
                "top_k": 10
            }
        }

    def get_kb_ids(self) -> List[str]:
        """获取知识库ID列表"""
        return [kb.strip() for kb in self.kb_id.split(",") if kb.strip()]


# ==================== 响应模型 ====================

class BulkInsertResponse(BaseModel):
    """批量插入响应"""
    success: bool = Field(..., description="成功状态")
    message: str = Field(..., description="响应消息")


class SearchResultItem(BaseModel):
    """检索结果项"""
    chunk_id: str = Field(..., description="切片ID")
    doc_id: str = Field(..., description="文档ID")
    kb_id: str = Field(..., description="知识库ID")
    doc_name: str = Field(..., description="文档名称")
    content: str = Field(..., description="文本内容")
    score: float = Field(..., description="检索分数")
    score_type: str = Field(..., description="分数类型: es_score 或 milvus_score")


class HybridSearchResponse(BaseModel):
    """混合检索响应"""
    results: List[SearchResultItem] = Field(..., description="检索结果列表")


class DeleteRequest(BaseModel):
    """删除文档请求（支持单个或批量）"""
    kb_id: str = Field(..., description="知识库ID")
    doc_ids: List[str] = Field(..., description="文档ID列表（单个或多个）")

    class Config:
        json_schema_extra = {
            "example": {
                "kb_id": "kb_finance",
                "doc_ids": ["doc_001"]
            }
        }


class DeleteResponse(BaseModel):
    """删除响应"""
    success: bool = Field(..., description="成功状态")
    success_count: int = Field(default=0, description="成功删除的文档数量")
    failed_count: int = Field(default=0, description="失败的文档数量")
    failed_docs: List[str] = Field(default=[], description="失败的文档ID列表")
    message: str = Field(..., description="响应消息")


class DeleteKnowledgeBaseRequest(BaseModel):
    """删除知识库请求"""
    kb_id: str = Field(..., description="要删除的知识库ID")

    class Config:
        json_schema_extra = {
            "example": {
                "kb_id": "kb_finance"
            }
        }


class DeleteKnowledgeBaseResponse(BaseModel):
    """删除知识库响应"""
    success: bool = Field(..., description="成功状态")
    deleted_doc_count: int = Field(..., description="删除的文档数量")
    deleted_chunk_count: int = Field(..., description="删除的切片数量")
    message: str = Field(..., description="响应消息")


class InitResponse(BaseModel):
    """初始化响应"""
    success: bool = Field(..., description="成功状态")
    message: str = Field(..., description="响应消息")


# ==================== 底层原子接口模型 ====================

class MySQLChunkItem(BaseModel):
    """MySQL切片项"""
    chunk_id: str
    kb_id: str
    doc_id: str
    content: str


class MySQLBulkRequest(BaseModel):
    """MySQL批量插入请求"""
    chunks: List[MySQLChunkItem]


class ESChunkItem(BaseModel):
    """ES切片项"""
    chunk_id: str
    kb_id: str
    doc_id: str
    doc_name: str
    content: str


class ESBulkRequest(BaseModel):
    """ES批量插入请求"""
    chunks: List[ESChunkItem]


class ESSearchRequest(BaseModel):
    """ES检索请求"""
    kb_id: str = Field(..., description="知识库ID（单个或多个，多个用逗号分隔）")
    query: str
    top_k: int = 10

    def get_kb_ids(self) -> List[str]:
        """获取知识库ID列表"""
        return [kb.strip() for kb in self.kb_id.split(",") if kb.strip()]


class MilvusChunkItem(BaseModel):
    """Milvus切片项"""
    chunk_id: str
    kb_id: str
    doc_id: str
    doc_name: str
    vector: List[float]


class MilvusBulkRequest(BaseModel):
    """Milvus批量插入请求"""
    chunks: List[MilvusChunkItem]


class MilvusSearchRequest(BaseModel):
    """Milvus检索请求"""
    kb_id: str = Field(..., description="知识库ID（单个或多个，多个用逗号分隔）")
    vector: List[float]
    top_k: int = 10

    def get_kb_ids(self) -> List[str]:
        """获取知识库ID列表"""
        return [kb.strip() for kb in self.kb_id.split(",") if kb.strip()]
    vector: List[float]
    top_k: int = 10