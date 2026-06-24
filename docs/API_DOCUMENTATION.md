# RAG Knowledge Base System - API Documentation

**版本**: v2.1.0 (多知识库版 - 统一删除接口)
**基础URL**: `http://localhost:8020`
**文档更新日期**: 2026-06-23

---

## 📋 目录

- [概述](#概述)
- [多知识库特性](#多知识库特性)
- [认证](#认证)
- [通用响应格式](#通用响应格式)
- [聚合业务接口](#聚合业务接口)
  - [初始化数据库](#1-初始化数据库)
  - [批量插入文档](#2-批量插入文档)
  - [混合检索](#3-混合检索)
  - [删除文档](#4-删除文档)
  - [删除知识库](#5-删除知识库)
- [原子接口](#原子接口)
  - [MySQL原子接口](#mysql原子接口)
  - [Elasticsearch原子接口](#elasticsearch原子接口)
  - [Milvus原子接口](#milvus原子接口)
- [错误处理](#错误处理)
- [使用示例](#使用示例)

---

## 概述

本文档描述RAG知识库系统的HTTP API接口。系统采用三数据库架构（MySQL + Elasticsearch + Milvus），提供文本和向量的混合检索能力。

**v2.1.0 新特性**：

1. **统一删除接口**: 合并单个删除和批量删除为一个POST接口
   - 旧接口: `DELETE /api/documents/{doc_id}?kb_id=xxx` (已废弃)
   - 旧接口: `POST /api/documents/batch-delete` (已废弃)
   - 新接口: `POST /api/documents/delete` (统一接口)

2. **删除接口优势**:
   - ✅ 单一接口，使用更简洁
   - ✅ `doc_ids` 参数支持单个或多个文档ID
   - ✅ 返回详细的删除统计信息（成功数、失败数、失败列表）
   - ✅ 更好的幂等性处理
   - ✅ 支持混合场景（部分存在、部分不存在的文档）

3. **多知识库逻辑隔离**: 通过 `kb_id` 字段实现不同业务领域数据的完全隔离

### API设计原则

1. **聚合业务接口** (`/api/`): 面向业务的高层接口，自动处理三库同步
2. **原子接口** (`/api/mysql/`, `/api/es/`, `/api/milvus/`): 底层单库操作接口

### 推荐使用方式

- ✅ **推荐**: 使用聚合业务接口，自动保证三库数据一致性
- ⚠️ **谨慎**: 仅在特殊场景下使用原子接口，需自行处理数据同步

---

## 多知识库特性

### 核心概念

**知识库ID (`kb_id`)**：用于逻辑隔离不同业务领域的数据。

- 所有写入操作必须指定 `kb_id`
- 所有查询操作强制过滤 `kb_id`
- 不同 `kb_id` 的数据完全隔离，互不影响
- **支持多知识库查询**：`kb_id` 可以为逗号分隔的多个知识库

### 支持的场景

- 财务知识库 (`kb_finance`)
- HR知识库 (`kb_hr`)
- 技术研发知识库 (`kb_tech`)
- 自定义知识库（任意 `kb_id` 命名）

### kb_id 参数格式

| 场景 | 格式 | 示例 |
|------|------|------|
| 单知识库查询 | 字符串 | `"kb_id": "kb_finance"` |
| 多知识库查询 | 逗号分隔 | `"kb_id": "kb_finance,kb_hr,kb_tech"` |
| 文档插入 | 字符串 | `"kb_id": "kb_finance"` |

### 数据隔离保证

| 操作 | 隔离机制 |
|-----|---------|
| 插入 | 数据写入时绑定 `kb_id`，不同知识库数据物理分离 |
| 单知识库检索 | 强制过滤单个 `kb_id`，只返回该知识库的结果 |
| 多知识库检索 | 过滤多个 `kb_id`，返回合并结果，每条数据标记来源 |
| 删除 | 必须指定 `kb_id`，只删除该知识库的数据 |

### 使用建议

1. **单知识库查询**：适用于明确知道数据在某个知识库的场景
2. **多知识库查询**：适用于跨部门、跨主题的综合搜索场景
3. **返回结果中的 kb_id**：用于识别数据来源，前端可根据 kb_id 分类展示

---

## 认证

当前版本无需认证，后续可扩展Token认证机制。

---

## 通用响应格式

### 成功响应

```json
{
  "success": true,
  "message": "操作成功描述",
  "data": { ... }
}
```

### 错误响应

```json
{
  "detail": "错误描述信息"
}
```

### HTTP状态码

| 状态码 | 描述 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |

---

## 聚合业务接口

### 1. 初始化数据库

**统一初始化接口** - 一次性创建MySQL(2张表)、ES(1个索引)、Milvus(1个Collection)

#### 请求

```http
POST /api/init
Content-Type: application/json
```

#### 参数

无参数

#### 响应

**成功响应 (200)**:
```json
{
  "success": true,
  "message": "All databases initialized successfully."
}
```

**失败响应 (500)**:
```json
{
  "detail": "Failed to initialize databases"
}
```

#### 创建内容

| 数据库 | 创建内容 | 详情 |
|--------|---------|------|
| MySQL | 2张表 | `knowledge_document` (文档主表)<br>`knowledge_chunk` (切片明细表) |
| Elasticsearch | 1个索引 | `rag_knowledge` (含ik分词器配置) |
| Milvus | 1个Collection | `rag_knowledge` (IVF_FLAT索引) |

#### 使用示例

```bash
curl -X POST http://localhost:8020/api/init
```

#### 注意事项

- ⚠️ **幂等操作**: 多次调用不会产生副作用
- ✅ **已存在处理**: 如果表/索引/集合已存在，会跳过创建
- 📋 **执行顺序**: MySQL → Elasticsearch → Milvus

---

### 2. 批量插入文档

**批量插入接口** - 接收文档及其全量切片，三库同步写入

**重要特性**:
- ⚠️ **kb_id 必填**：所有数据必须归属于某个知识库
- ✅ 支持覆盖更新（Upsert）：如果文档ID已存在，自动删除旧文档并插入新文档
- ✅ 无需先手动删除，简化更新流程
- ✅ 适用于文档内容更新、切片策略变更等场景

#### 请求

```http
POST /api/documents/bulk
Content-Type: application/json
```

#### 请求体

```json
{
  "kb_id": "kb_finance",        // 知识库ID（必填）
  "doc_id": "string",           // 文档唯一ID (建议使用文件MD5)
  "doc_name": "string",         // 文档名称 (用于前端展示)
  "chunks": [                   // 切片列表
    {
      "chunk_id": "string",     // 切片唯一ID
      "content": "string",      // 切片文本内容
      "vector": [float, ...]    // 向量 (维度需匹配配置)
    }
  ]
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 描述 |
|-----|------|------|------|
| `kb_id` | string | ✅ | **知识库ID**，用于逻辑隔离不同业务领域的数据 |
| `doc_id` | string | ✅ | 文档唯一ID，建议使用文件MD5值（16-64字符） |
| `doc_name` | string | ✅ | 文档名称，用于前端溯源展示 |
| `chunks` | array | ✅ | 切片列表，至少包含1个切片 |
| `chunks[].chunk_id` | string | ✅ | 切片唯一ID，建议格式: `{doc_id}_para_{index}` |
| `chunks[].content` | string | ✅ | 切片文本内容 |
| `chunks[].vector` | array[float] | ✅ | 向量，维度需与`.env`中`VECTOR_DIMENSION`匹配 |

#### 响应

**成功响应 (200)**:
```json
{
  "success": true,
  "message": "Bulk insert completed: 20 chunks inserted to 3 databases."
}
```

**失败响应 (500)**:
```json
{
  "detail": "Bulk insert failed: MySQL文档创建失败"
}
```

#### 执行流程

```
Step 0: 检查文档是否已存在
    ↓ 如果存在
删除旧文档和切片 (MySQL + ES + Milvus)
    ↓
1. MySQL文档创建 (status=SUCCESS)
    ↓
2. MySQL切片批量插入
    ↓
3. Elasticsearch切片批量插入
    ↓
4. Milvus向量批量插入
    ↓ 任一步骤失败
MySQL文档状态更新为FAILED
```

#### 使用场景

1. **新文档插入**: 插入全新的文档
2. **文档内容更新**: 更新已有文档的内容
3. **切片策略变更**: 重新切片后的文档替换
4. **向量重新生成**: 使用新模型重新生成向量后更新

#### 使用示例

**示例1: 新文档插入**
```bash
curl -X POST http://localhost:8020/api/documents/bulk \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_id": "doc_001",
    "doc_name": "medical_ai.md",
    "chunks": [
      {
        "chunk_id": "doc_001_0",
        "content": "人工智能正在深刻改变医疗行业的面貌...",
        "vector": [0.123, 0.456, ...]
      }
    ]
  }'
```

**示例2: 文档覆盖更新**
```bash
# 更新已有文档（自动删除旧版本）
curl -X POST http://localhost:8020/api/documents/bulk \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_id": "doc_001",
    "doc_name": "medical_ai_v2.md",
    "chunks": [
      {
        "chunk_id": "doc_001_0",
        "content": "更新后的内容...",
        "vector": [0.321, 0.654, ...]
      }
    ]
  }'
```

**响应**:
```json
{
  "success": true,
  "message": "Bulk insert completed: 1 chunks inserted to 3 databases."
}
```

#### 注意事项

- 📊 **向量维度**: 必须与`.env`中`VECTOR_DIMENSION`配置一致
- ⚠️ **kb_id 必填**: 所有数据必须归属于某个知识库
- 🔄 **覆盖更新**: 相同`doc_id`+`kb_id`会自动删除旧数据并插入新数据
- ⚡ **性能建议**: 单次批量插入建议不超过100个切片
- 🔍 **幂等性**: 支持重复调用，自动处理覆盖更新
- ⚠️ **数据清理**: 覆盖更新会完全删除旧数据，无法恢复

---

### 3. 混合检索

**混合检索接口** - ES文本检索 + Milvus向量检索，自动去重

**重要特性**:
- ⚠️ **kb_id 必填**：搜索范围锁定在指定知识库
- ✅ **支持多知识库查询**：`kb_id` 可以为逗号分隔的多个知识库
- ✅ 不同知识库的数据完全隔离

#### 请求

```http
POST /api/search/hybrid
Content-Type: application/json
```

#### 请求体

```json
{
  "kb_id": "kb_finance,kb_hr",  // 知识库ID（单个或多个，多个用逗号分隔）
  "query_text": "string",        // 文本检索关键词
  "query_vector": [float, ...],  // 向量检索查询向量
  "top_k": 10                    // 每种检索返回数量
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|-----|------|------|--------|------|
| `kb_id` | string | ✅ | - | **知识库ID**，支持单个（`"kb_finance"`）或多个（`"kb_finance,kb_hr"`） |
| `query_text` | string | ✅ | - | 文本检索关键词 |
| `query_vector` | array[float] | ✅ | - | 向量检索查询向量 |
| `top_k` | integer | ❌ | 10 | 每种检索返回的数量 |

#### 响应

**成功响应 (200)**:
```json
{
  "results": [
    {
      "chunk_id": "a149c2c6ce75bbda_para_0",
      "doc_id": "a149c2c6ce75bbda",
      "kb_id": "kb_finance",
      "doc_name": "medical_ai.md",
      "content": "人工智能正在深刻改变医疗行业的面貌...",
      "score": 5.3578,
      "score_type": "es_score"
    },
    {
      "chunk_id": "a149c2c6ce75bbda_para_1",
      "doc_id": "a149c2c6ce75bbda",
      "kb_id": "kb_finance",
      "doc_name": "medical_ai.md",
      "content": "AI算法在解读X光片方面表现出色...",
      "score": 0.8885,
      "score_type": "milvus_score"
    }
  ]
}
```

#### 响应字段说明

| 字段 | 类型 | 描述 |
|-----|------|------|
| `chunk_id` | string | 切片唯一ID |
| `doc_id` | string | 文档ID |
| `kb_id` | string | **知识库ID**，标识数据来源 |
| `doc_name` | string | 文档名称 |
| `content` | string | 切片文本内容 |
| `score` | float | 检索分数 |
| `score_type` | string | 分数类型: `es_score` (ES文本分数) 或 `milvus_score` (Milvus距离) |

#### 检索流程

```
1. ES文本检索 (query_text)
    ↓ 返回top_k条结果，包含content和doc_name
2. Milvus向量检索 (query_vector)
    ↓ 返回top_k条结果，包含doc_name，不包含content
3. 按chunk_id去重
    ↓ 优先保留ES结果
4. 对纯Milvus结果从MySQL补全content
    ↓
5. 合并返回，标记score_type
```

#### 分数说明

| score_type | 来源 | 范围 | 含义 |
|-----------|------|------|------|
| `es_score` | Elasticsearch BM25 | 0-10+ | 文本相关性分数，越高越相关 |
| `milvus_score` | Milvus L2距离 | 0-2+ | 向量距离，越低越相似（注意：距离越小越相似） |

#### 使用示例

**示例1: 单知识库查询**
```bash
# 1. 准备查询向量（需要调用Embedding服务）
QUERY_VECTOR=$(python3 -c "
import requests
import json
resp = requests.post('http://192.168.0.4:8011/v1/embeddings',
  json={'model': 'Qwen3-Embedding-8B', 'input': 'AI医疗应用'})
print(json.dumps(resp.json()['data'][0]['embedding']))
")

# 2. 执行单知识库查询
curl -X POST http://localhost:8020/api/search/hybrid \
  -H "Content-Type: application/json" \
  -d "{
    \"kb_id\": \"kb_finance\",
    \"query_text\": \"AI医疗应用\",
    \"query_vector\": $QUERY_VECTOR,
    \"top_k\": 10
  }"
```

**示例2: 多知识库查询**
```bash
# 同时搜索财务和HR知识库
curl -X POST http://localhost:8020/api/search/hybrid \
  -H "Content-Type: application/json" \
  -d "{
    \"kb_id\": \"kb_finance,kb_hr\",
    \"query_text\": \"报销 工作时间\",
    \"query_vector\": $QUERY_VECTOR,
    \"top_k\": 10
  }"
```

**响应示例（多知识库查询）**:
```json
{
  "results": [
    {
      "chunk_id": "doc_001_0",
      "doc_id": "doc_001",
      "kb_id": "kb_finance",
      "doc_name": "财务制度.txt",
      "content": "差旅报销标准：员工出差可报销交通费、住宿费和餐饮费。",
      "score": 5.3578,
      "score_type": "es_score"
    },
    {
      "chunk_id": "doc_002_0",
      "doc_id": "doc_002",
      "kb_id": "kb_hr",
      "doc_name": "考勤制度.txt",
      "content": "工作时间：周一至周五，早9点到晚6点。",
      "score": 0.8885,
      "score_type": "milvus_score"
    }
  ]
}
```

**示例3: 隔离验证**
```bash
# 在 kb_hr 中搜索（不会返回 kb_finance 的数据）
curl -X POST http://localhost:8020/api/search/hybrid \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_hr",
    "query_text": "报销",
    "query_vector": [0.1, 0.2, ...],
    "top_k": 10
  }'
# 响应: {"results": []}  (kb_hr 中没有报销相关数据)
```

#### 去重逻辑

- **去重键**: `chunk_id`
- **优先级**: ES结果 > Milvus结果
- **补全逻辑**: 仅Milvus独有结果从MySQL补全`content`字段

#### 注意事项

- 📊 **向量维度**: `query_vector`维度必须与`.env`中`VECTOR_DIMENSION`一致
- ⚠️ **kb_id 必填**: 必须指定知识库ID
  - 单个知识库: `"kb_id": "kb_finance"`
  - 多个知识库: `"kb_id": "kb_finance,kb_hr,kb_tech"` (逗号分隔)
- 🎯 **分数解读**: ES分数越高越好，Milvus距离越低越好
- 🔍 **性能**: 双路检索并发执行，总耗时取决于最慢的一路
- 🔒 **隔离保证**: 只搜索指定 `kb_id` 的数据，不会返回其他知识库的数据
- 📋 **结果标识**: 返回结果中包含 `kb_id` 字段，方便识别数据来源

---

### 4. 删除文档

**统一的删除文档接口** - 支持单个和批量删除，三库同步删除文档及切片

**重要特性**:
- ✅ **统一接口**: 单一POST接口，支持单个和批量删除
- ✅ **灵活使用**: `doc_ids` 参数可以是单个或多个文档ID
- ✅ **详细统计**: 返回成功/失败数量和失败文档列表
- ⚠️ **kb_id 必填**: 必须指定知识库ID，确保只删除该知识库的数据

#### 请求

```http
POST /api/documents/delete
Content-Type: application/json
```

#### 请求体

**删除单个文档**:
```json
{
  "kb_id": "kb_finance",
  "doc_ids": ["doc_001"]
}
```

**批量删除多个文档**:
```json
{
  "kb_id": "kb_finance",
  "doc_ids": ["doc_001", "doc_002", "doc_003"]
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 描述 |
|-----|------|------|------|
| `kb_id` | string | ✅ | **知识库ID**，只删除该知识库的数据 |
| `doc_ids` | array[string] | ✅ | 要删除的文档ID列表（可以是单个或多个） |

#### 响应

**成功响应 (200)**:
```json
{
  "success": true,
  "success_count": 3,
  "failed_count": 0,
  "failed_docs": [],
  "message": "Batch delete completed: 3 successful, 0 failed"
}
```

**部分失败响应 (200)**:
```json
{
  "success": true,
  "success_count": 2,
  "failed_count": 1,
  "failed_docs": ["doc_002"],
  "message": "Batch delete completed: 2 successful, 1 failed"
}
```

#### 响应字段说明

| 字段 | 类型 | 描述 |
|-----|------|------|
| `success` | boolean | 整体操作是否成功 |
| `success_count` | integer | 成功删除的文档数量 |
| `failed_count` | integer | 删除失败的文档数量 |
| `failed_docs` | array[string] | 删除失败的文档ID列表 |
| `message` | string | 操作结果描述 |

#### 执行流程

```
对每个文档ID执行以下流程:
    ↓
1. 删除MySQL切片记录（先删除切片，因为有外键约束）
    ↓
2. 删除MySQL文档记录
    ↓
3. 删除Elasticsearch切片索引
    ↓
4. 删除Milvus向量数据
    ↓
统计成功和失败数量
    ↓
返回详细的删除统计信息
```

#### 使用示例

**示例1: 删除单个文档**:
```bash
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001"]
  }'
```

**示例2: 批量删除多个文档**:
```bash
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001", "doc_002", "doc_003"]
  }'
```

**示例3: 多知识库删除隔离**:
```bash
# 删除 kb_finance 的文档（不影响 kb_hr 的数据）
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001"]
  }'

# kb_hr 中如果有同名文档，不会被删除
# 需要显式指定 kb_id 才能删除
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_hr",
    "doc_ids": ["doc_001"]
  }'
```

**示例4: 删除不存在的文档（幂等性）**:
```bash
# 删除不存在的文档不会报错，会被视为"已删除"
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_not_exist"]
  }'

# 响应:
# {
#   "success": true,
#   "success_count": 1,
#   "failed_count": 0,
#   "failed_docs": [],
#   "message": "Batch delete completed: 1 successful, 0 failed"
# }
```

#### 注意事项

- 🗑️ **不可逆**: 删除操作不可恢复，请谨慎操作
- ⚠️ **kb_id 必填**: 必须指定知识库ID，确保只删除该知识库的数据
- 📊 **返回详情**: 成功和失败的文档都会在响应中统计
- 🔒 **隔离保证**: 只删除指定 kb_id 的数据，不影响其他知识库
- ✅ **幂等性**: 删除不存在的文档不会报错
- 🔄 **事务性**: 每个文档的删除操作是原子的，但批量删除中某个文档失败不影响其他文档
- ⚡ **性能**: 批量删除时，建议单次不超过100个文档ID

---

### 5. 删除知识库

**删除知识库接口** - 删除整个知识库及其所有数据

**重要特性**:
- ⚠️ **危险操作**: 删除整个知识库的所有文档和切片
- ✅ 返回删除的文档数和切片数
- 🔒 不影响其他知识库的数据

#### 请求

```http
POST /api/knowledge-bases/delete
Content-Type: application/json
```

#### 请求体

```json
{
  "kb_id": "kb_finance"
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 描述 |
|-----|------|------|------|
| `kb_id` | string | ✅ | 要删除的知识库ID |

#### 响应

**成功响应 (200)**:
```json
{
  "success": true,
  "deleted_doc_count": 10,
  "deleted_chunk_count": 50,
  "message": "Knowledge base deleted: 10 documents, 50 chunks removed"
}
```

#### 使用示例

```bash
curl -X POST http://localhost:8020/api/knowledge-bases/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance"
  }'
```

#### 注意事项

- ⚠️ **危险操作**: 删除整个知识库，不可恢复，请谨慎使用
- 📊 **返回统计**: 返回删除的文档数和切片数
- 🔒 **隔离保证**: 只删除指定知识库，不影响其他知识库
- 🗑️ **彻底删除**: 从MySQL、ES、Milvus三个数据库中彻底删除

---

## 原子接口

⚠️ **警告**: 原子接口仅供特殊场景使用，使用时需自行保证三库数据一致性。

---

### MySQL原子接口

#### 1. 批量插入切片

```http
POST /api/mysql/chunks/bulk
Content-Type: application/json
```

**请求体**:
```json
{
  "chunks": [
    {
      "chunk_id": "string",
      "kb_id": "string",
      "doc_id": "string",
      "content": "string"
    }
  ]
}
```

**响应**:
```json
{
  "success": true,
  "success_count": 20,
  "failed_count": 0,
  "message": "MySQL bulk insert: 20 successful, 0 failed"
}
```

---

#### 2. 删除文档切片

```http
DELETE /api/mysql/chunks/{doc_id}?kb_id={kb_id}
```

**响应**:
```json
{
  "success": true,
  "message": "MySQL chunks for document {doc_id} in KB {kb_id} deleted"
}
```

---

### Elasticsearch原子接口

#### 1. 批量插入切片

```http
POST /api/es/chunks/bulk
Content-Type: application/json
```

**请求体**:
```json
{
  "chunks": [
    {
      "chunk_id": "string",
      "kb_id": "string",
      "doc_id": "string",
      "doc_name": "string",
      "content": "string"
    }
  ]
}
```

**响应**:
```json
{
  "success": true,
  "success_count": 20,
  "failed_count": 0,
  "message": "ES bulk insert: 20 successful, 0 failed"
}
```

---

#### 2. 文本检索

```http
POST /api/es/search
Content-Type: application/json
```

**请求体**:
```json
{
  "kb_id": "kb_finance,kb_hr",  // 知识库ID（单个或多个，逗号分隔）
  "query": "string",
  "top_k": 10
}
```

**响应**:
```json
{
  "success": true,
  "results": [
    {
      "chunk_id": "string",
      "doc_id": "string",
      "kb_id": "kb_finance",
      "doc_name": "string",
      "content": "string",
      "score": 5.3578
    }
  ],
  "total": 5
}
```

---

#### 3. 删除文档切片

```http
DELETE /api/es/chunks/{doc_id}?kb_id={kb_id}
```

**响应**:
```json
{
  "success": true,
  "message": "ES chunks for document {doc_id} in KB {kb_id} deleted"
}
```

---

### Milvus原子接口

#### 1. 批量插入向量

```http
POST /api/milvus/chunks/bulk
Content-Type: application/json
```

**请求体**:
```json
{
  "chunks": [
    {
      "chunk_id": "string",
      "kb_id": "string",
      "doc_id": "string",
      "doc_name": "string",
      "vector": [float, ...]
    }
  ]
}
```

**响应**:
```json
{
  "success": true,
  "success_count": 20,
  "failed_count": 0,
  "message": "Milvus bulk insert: 20 successful, 0 failed"
}
```

---

#### 2. 向量检索

```http
POST /api/milvus/search
Content-Type: application/json
```

**请求体**:
```json
{
  "kb_id": "kb_finance,kb_hr",  // 知识库ID（单个或多个，逗号分隔）
  "vector": [float, ...],
  "top_k": 10
}
```

**响应**:
```json
{
  "success": true,
  "results": [
    {
      "chunk_id": "string",
      "doc_id": "string",
      "kb_id": "kb_finance",
      "doc_name": "string",
      "distance": 0.8885
    }
  ],
  "total": 5
}
```

---

#### 3. 删除文档向量

```http
DELETE /api/milvus/chunks/{doc_id}?kb_id={kb_id}
```

**响应**:
```json
{
  "success": true,
  "message": "Milvus chunks for document {doc_id} in KB {kb_id} deleted"
}
```

---

## 错误处理

### 错误响应格式

```json
{
  "detail": "错误描述信息"
}
```

### 常见错误码

| HTTP状态码 | 错误描述 | 解决方案 |
|-----------|---------|---------|
| 400 | 请求参数错误 | 检查请求体格式和必填字段 |
| 404 | 资源不存在 | 检查资源ID是否正确 |
| 500 | 服务器内部错误 | 查看服务日志，检查数据库连接 |

### 常见错误示例

#### 1. 向量维度不匹配

**错误信息**:
```json
{
  "detail": "Vector dimension mismatch: expected 4096, got 768"
}
```

**解决方案**: 确保`query_vector`或`chunks[].vector`的维度与`.env`中`VECTOR_DIMENSION`一致

---

#### 2. 文档已存在

**错误信息**:
```json
{
  "detail": "Bulk insert failed: MySQL文档创建失败"
}
```

**解决方案**: 文档ID已存在，需先删除或使用新的文档ID

---

#### 3. 数据库连接失败

**错误信息**:
```json
{
  "detail": "Failed to connect to MySQL: Connection refused"
}
```

**解决方案**: 检查`.env`中的数据库连接配置

---

## 使用示例

### Python示例

```python
import requests
import json

BASE_URL = "http://localhost:8020"

# 1. 初始化数据库
resp = requests.post(f"{BASE_URL}/api/init")
print(resp.json())

# 2. 批量插入文档（必须指定kb_id）
doc_data = {
    "kb_id": "kb_finance",
    "doc_id": "doc_001",
    "doc_name": "example.txt",
    "chunks": [
        {
            "chunk_id": "doc_001_0",
            "content": "这是一段测试文本",
            "vector": [0.1] * 4096  # 4096维向量
        }
    ]
}
resp = requests.post(f"{BASE_URL}/api/documents/bulk", json=doc_data)
print(resp.json())

# 3. 混合检索（必须指定kb_id）
search_data = {
    "kb_id": "kb_finance",
    "query_text": "测试文本",
    "query_vector": [0.1] * 4096,
    "top_k": 10
}
resp = requests.post(f"{BASE_URL}/api/search/hybrid", json=search_data)
print(json.dumps(resp.json(), indent=2, ensure_ascii=False))

# 4. 删除文档（使用统一接口）
delete_data = {
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001"]
}
resp = requests.post(f"{BASE_URL}/api/documents/delete", json=delete_data)
print(resp.json())

# 5. 批量删除文档
batch_delete_data = {
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001", "doc_002", "doc_003"]
}
resp = requests.post(f"{BASE_URL}/api/documents/delete", json=batch_delete_data)
print(resp.json())

# 6. 删除知识库
delete_kb_data = {"kb_id": "kb_finance"}
resp = requests.post(f"{BASE_URL}/api/knowledge-bases/delete", json=delete_kb_data)
print(resp.json())
```

---

### cURL示例

#### 初始化数据库
```bash
curl -X POST http://localhost:8020/api/init
```

#### 批量插入文档
```bash
curl -X POST http://localhost:8020/api/documents/bulk \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_id": "doc_001",
    "doc_name": "example.txt",
    "chunks": [
      {
        "chunk_id": "doc_001_0",
        "content": "这是一段测试文本",
        "vector": [0.1, 0.2, 0.3]
      }
    ]
  }'
```

#### 混合检索
```bash
# 单知识库查询
curl -X POST http://localhost:8020/api/search/hybrid \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "query_text": "测试文本",
    "query_vector": [0.1, 0.2, 0.3],
    "top_k": 10
  }'

# 多知识库查询
curl -X POST http://localhost:8020/api/search/hybrid \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance,kb_hr",
    "query_text": "报销 工作时间",
    "query_vector": [0.1, 0.2, 0.3],
    "top_k": 10
  }'
```

#### 删除文档（统一接口）
```bash
# 删除单个文档
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001"]
  }'

# 批量删除多个文档
curl -X POST http://localhost:8020/api/documents/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance",
    "doc_ids": ["doc_001", "doc_002", "doc_003"]
  }'
```

#### 删除知识库
```bash
curl -X POST http://localhost:8020/api/knowledge-bases/delete \
  -H "Content-Type: application/json" \
  -d '{
    "kb_id": "kb_finance"
  }'
```

---

## 性能建议

### 1. 批量插入优化

- ✅ 单次批量插入建议不超过100个切片
- ✅ 向量维度建议不超过4096维
- ✅ 使用批量接口而非单个插入接口

### 2. 检索优化

- ✅ 合理设置`top_k`参数（建议10-50）
- ✅ ES文本检索适合关键词精确匹配
- ✅ Milvus向量检索适合语义相似匹配

### 3. 删除优化

- ✅ 避免频繁删除操作
- ✅ 删除操作耗时较长，建议异步处理

---

## 最佳实践

### 1. 文档ID生成

建议使用文件MD5值作为文档ID：

```python
import hashlib

def generate_doc_id(file_path):
    with open(file_path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()[:16]
```

### 2. 切片ID生成

建议使用`{doc_id}_para_{index}`格式：

```python
def generate_chunk_id(doc_id, index):
    return f"{doc_id}_para_{index}"
```

### 3. 向量生成

建议使用外部Embedding服务：

```python
import requests

def get_embedding(text, embedding_url, embedding_model):
    resp = requests.post(
        f"{embedding_url}/embeddings",
        json={"model": embedding_model, "input": text}
    )
    return resp.json()['data'][0]['embedding']
```

---

## 附录

### A. 完整的Python客户端示例

```python
import requests
import hashlib
from typing import List, Dict

class RAGClient:
    def __init__(self, base_url="http://localhost:8020"):
        self.base_url = base_url

    def init_databases(self):
        """初始化数据库"""
        resp = requests.post(f"{self.base_url}/api/init")
        return resp.json()

    def insert_document(self, kb_id: str, doc_id: str, doc_name: str, chunks: List[Dict]):
        """批量插入文档（必须指定kb_id）"""
        data = {
            "kb_id": kb_id,
            "doc_id": doc_id,
            "doc_name": doc_name,
            "chunks": chunks
        }
        resp = requests.post(f"{self.base_url}/api/documents/bulk", json=data)
        return resp.json()

    def hybrid_search(self, kb_id: str, query_text: str, query_vector: List[float], top_k=10):
        """
        混合检索
        
        参数:
            kb_id: 知识库ID，支持单个("kb_finance")或多个("kb_finance,kb_hr")
            query_text: 查询文本
            query_vector: 查询向量
            top_k: 返回数量
        """
        data = {
            "kb_id": kb_id,
            "query_text": query_text,
            "query_vector": query_vector,
            "top_k": top_k
        }
        resp = requests.post(f"{self.base_url}/api/search/hybrid", json=data)
        return resp.json()

    def delete_document(self, doc_id: str, kb_id: str):
        """删除文档（必须指定kb_id）"""
        data = {
            "kb_id": kb_id,
            "doc_ids": [doc_id]
        }
        resp = requests.post(f"{self.base_url}/api/documents/delete", json=data)
        return resp.json()

    def batch_delete_documents(self, kb_id: str, doc_ids: List[str]):
        """批量删除文档"""
        data = {
            "kb_id": kb_id,
            "doc_ids": doc_ids
        }
        resp = requests.post(f"{self.base_url}/api/documents/delete", json=data)
        return resp.json()

    def delete_knowledge_base(self, kb_id: str):
        """删除知识库"""
        data = {"kb_id": kb_id}
        resp = requests.post(f"{self.base_url}/api/knowledge-bases/delete", json=data)
        return resp.json()

# 使用示例
if __name__ == "__main__":
    client = RAGClient()

    # 初始化
    print(client.init_databases())

    # 插入文档到 kb_finance
    chunks = [
        {
            "chunk_id": "doc_001_0",
            "content": "差旅报销标准：员工出差可报销交通费、住宿费和餐饮费。",
            "vector": [0.1] * 4096
        }
    ]
    print(client.insert_document("kb_finance", "doc_001", "财务制度.txt", chunks))

    # 插入文档到 kb_hr
    chunks = [
        {
            "chunk_id": "doc_002_0",
            "content": "工作时间：周一至周五，早9点到晚6点。",
            "vector": [0.1] * 4096
        }
    ]
    print(client.insert_document("kb_hr", "doc_002", "考勤制度.txt", chunks))

    # 单知识库查询
    results = client.hybrid_search("kb_finance", "报销", [0.1] * 4096)
    print(f"kb_finance 查询结果: {len(results['results'])} 条")

    # 多知识库查询
    results = client.hybrid_search("kb_finance,kb_hr", "报销 工作时间", [0.1] * 4096)
    print(f"多知识库查询结果: {len(results['results'])} 条")
    for r in results['results']:
        print(f"  - kb_id: {r['kb_id']}, content: {r['content'][:30]}...")

    # 删除单个文档
    print(client.delete_document("doc_001", "kb_finance"))

    # 批量删除文档
    print(client.batch_delete_documents("kb_hr", ["doc_002"]))

    # 删除知识库
    print(client.delete_knowledge_base("kb_finance"))
```

---

### B. 常见问题

#### Q1: 如何判断向量维度？

A: 查看`.env`文件中的`VECTOR_DIMENSION`配置，或查看Embedding模型文档。

#### Q2: 混合检索的分数如何解读？

A:
- `es_score`: BM25分数，范围0-10+，越高越相关
- `milvus_score`: L2距离，范围0-2+，越低越相似

#### Q3: 为什么删除文档要先改状态？

A: 保证事务性，避免删除过程中有检索请求。

#### Q4: 可以只使用一个数据库吗？

A: 可以，但不推荐。三库架构各有优势，建议使用聚合接口保证数据一致性。

---
