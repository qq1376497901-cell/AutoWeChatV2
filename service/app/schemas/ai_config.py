from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class AIProviderEnum(str, Enum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    CLAUDE = "claude"
    DOUBAO = "doubao"
    QWEN = "qwen"
    LOCAL = "local"
    CUSTOM = "custom"


# ============== AI 配置 ==============

class AIConfigBase(BaseModel):
    name: str
    provider: AIProviderEnum
    base_url: str
    model: str
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 2000
    timeout: Optional[int] = 30


class AIConfigCreate(AIConfigBase):
    api_key: str


class AIConfigUpdate(BaseModel):
    name: Optional[str] = None
    provider: Optional[AIProviderEnum] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    timeout: Optional[int] = None


class AIConfigResponse(BaseModel):
    id: int
    name: str
    provider: str
    base_url: str
    api_key: str
    model: str
    temperature: float
    max_tokens: int
    timeout: int
    is_active: bool
    last_test_at: Optional[datetime] = None
    last_test_result: Optional[str] = None
    total_calls: int
    total_tokens: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AIConfigListResponse(BaseModel):
    items: List[AIConfigResponse]
    total: int


# ============== 测试连接 ==============

class AITestRequest(BaseModel):
    base_url: str
    api_key: str
    model: str


class AITestResult(BaseModel):
    success: bool
    message: str
    model_info: Optional[dict] = None
    response_time: Optional[int] = None  # ms


class AIModelsRequest(BaseModel):
    base_url: str
    api_key: str


class AIModelsResponse(BaseModel):
    items: List[str]


# ============== AI 调用记录 ==============

class AICallLogItemResponse(BaseModel):
    id: int
    trace_id: str
    scene: str
    config_id: Optional[int] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    url: str
    method: str
    attempt_label: str
    attempt_index: int
    response_status_code: Optional[int] = None
    success: bool
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AICallLogDetailResponse(AICallLogItemResponse):
    request_headers_json: Optional[Dict[str, Any]] = None
    request_body_json: Optional[Dict[str, Any]] = None
    response_headers_json: Optional[Dict[str, Any]] = None
    response_body_text: Optional[str] = None


class AICallLogListResponse(BaseModel):
    items: List[AICallLogItemResponse]
    total: int


class AICallLogDeleteResponse(BaseModel):
    success: bool
    deleted_count: int


# ============== 人格配置 ==============

class AIPersonaBase(BaseModel):
    name: str
    icon: Optional[str] = "🎯"
    description: str
    tone_examples: Optional[List[str]] = None
    do_list: Optional[List[str]] = None
    dont_list: Optional[List[str]] = None


class AIPersonaCreate(AIPersonaBase):
    pass


class AIPersonaUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    description: Optional[str] = None
    tone_examples: Optional[List[str]] = None
    do_list: Optional[List[str]] = None
    dont_list: Optional[List[str]] = None


class AIPersonaResponse(BaseModel):
    id: int
    name: str
    icon: str
    description: str
    tone_examples: Optional[List[str]] = None
    do_list: Optional[List[str]] = None
    dont_list: Optional[List[str]] = None
    is_preset: bool
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AIPersonaListResponse(BaseModel):
    presets: List[AIPersonaResponse]
    customs: List[AIPersonaResponse]


class AIPersonaTrainRequest(BaseModel):
    contact_id: Optional[int] = None
    scope: Optional[str] = "recent_90d"  # all/recent_90d/recent_30d
    max_messages: Optional[int] = 5000
    min_reply_length: Optional[int] = 2
    rebuild: Optional[bool] = True


class AIPersonaTrainResponse(BaseModel):
    success: bool
    persona_id: int
    profile_version: int
    processed_messages: int
    sample_pairs: int
    incremental: Optional[bool] = None
    last_message_id: Optional[int] = None
    conflict_candidates: Optional[List[str]] = None
    applied_corrections: Optional[int] = None
    updated_at: datetime


class AIPersonaCorrectionRequest(BaseModel):
    contact_id: Optional[int] = None
    scope: Optional[str] = "persona"  # persona|memory
    field_path: str
    old_value: Optional[Any] = None
    new_value: Any
    source_text: Optional[str] = None


class AIPersonaCorrectionResponse(BaseModel):
    success: bool
    persona_id: int
    contact_id: Optional[int] = None
    profile_version: int
    corrections_count: int
    correction: Dict[str, Any]
    updated_at: datetime


class AIPersonaProfileResponse(BaseModel):
    persona_id: int
    contact_id: Optional[int] = None
    profile_version: int
    summary: Dict[str, Any]
    source_message_count: int
    sample_pairs: int
    updated_at: datetime


# ============== 使用统计 ==============

class AIUsageStats(BaseModel):
    total_calls: int
    total_tokens: int
    avg_response_time: int
    success_rate: float
    calls_change: int
    tokens_change: int
    response_time_change: int
    success_rate_change: float


class AITrendItem(BaseModel):
    date: str
    calls: int
    tokens: int
    success_rate: float


class AITrendResponse(BaseModel):
    data: List[AITrendItem]


class AIUsageDistribution(BaseModel):
    type: str
    count: int
    percent: float


class AIUsageDistributionResponse(BaseModel):
    items: List[AIUsageDistribution]
