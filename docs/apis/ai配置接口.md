# AI配置接口

## 基本信息

- 路由文件：`service/app/api/v1/ai_config.py`
- 前缀：`/api/v1/ai`

## 接口列表

### 一、配置管理

- `GET /api/v1/ai/configs` 获取配置列表
- `GET /api/v1/ai/configs/{config_id}` 获取单个配置
- `POST /api/v1/ai/configs` 创建配置（新建后默认激活）
- `PUT /api/v1/ai/configs/{config_id}` 更新配置
- `DELETE /api/v1/ai/configs/{config_id}` 删除配置（激活配置不可删）
- `PATCH /api/v1/ai/configs/{config_id}/activate` 激活配置
- `POST /api/v1/ai/configs/test` 测试未保存配置
- `POST /api/v1/ai/configs/{config_id}/test` 测试已保存配置

### 二、人格管理

- `GET /api/v1/ai/personas` 获取人格列表（首次会初始化预设）
- `POST /api/v1/ai/personas` 创建自定义人格
- `PUT /api/v1/ai/personas/{persona_id}` 更新自定义人格
- `DELETE /api/v1/ai/personas/{persona_id}` 删除自定义人格
- `PATCH /api/v1/ai/personas/{persona_id}/activate` 激活人格

### 三、使用统计

- `GET /api/v1/ai/stats/today` 今日统计
- `GET /api/v1/ai/stats/trend?range=7days|30days` 趋势数据
- `GET /api/v1/ai/stats/distribution` 使用分布

### 四、调用记录（调试阶段设计）

- `GET /api/v1/ai/call-logs` 获取调用记录列表（分页+筛选）
- `GET /api/v1/ai/call-logs/{log_id}` 获取调用记录详情
- `DELETE /api/v1/ai/call-logs` 清理调用记录（按时间范围或全部）

#### 4.1 列表接口

- 方法：`GET`
- 路径：`/api/v1/ai/call-logs`
- Query（建议）：
  - `page`、`page_size`
  - `scene`：`recommendations | archive | config_test | fetch_models`
  - `success`：`true | false`
  - `provider`
  - `config_id`
  - `trace_id`
  - `keyword`（匹配 url/model/error）
  - `time_from`、`time_to`

响应示例：

```json
{
  "items": [
    {
      "id": 1024,
      "trace_id": "3f6419c90a1b4b0f8df6c26dc5f3f3e2",
      "scene": "recommendations",
      "provider": "deepseek",
      "model": "deepseek-chat",
      "url": "https://api.deepseek.com/chat/completions",
      "method": "POST",
      "attempt_label": "ipv4",
      "attempt_index": 2,
      "response_status_code": 200,
      "success": true,
      "duration_ms": 612,
      "error_message": null,
      "created_at": "2026-04-06T14:33:12"
    }
  ],
  "total": 1
}
```

#### 4.2 详情接口

- 方法：`GET`
- 路径：`/api/v1/ai/call-logs/{log_id}`
- 用途：查看完整请求与响应内容，便于调试

响应关键字段：

- `request_headers_json`
- `request_body_json`
- `response_headers_json`
- `response_body_text`
- 以及基础元信息（scene/trace_id/url/status/duration/error）

#### 4.3 清理接口

- 方法：`DELETE`
- 路径：`/api/v1/ai/call-logs`
- Query（建议）：
  - `before`：清理某个时间点之前的数据
  - `all`：是否清理全部（`true` 时忽略 `before`）

#### 4.4 业务记录规则（设计）

1. 在统一网络调用函数 `_request_with_fallback` 中落库，覆盖推荐、归档、测试连接、拉模型。
2. 同一次调用链路使用同一个 `trace_id`，每次 attempt（default/ipv4/ipv4_no_env）单独记一条日志。
3. `scene` 字段区分调用来源：`recommendations`、`archive`、`config_test`、`fetch_models`。
4. 调试阶段默认允许明文查看 API Key/Authorization（后续可通过配置切换脱敏）。
5. 超长请求/响应体做截断保存，防止日志表无限增长。

## 备注与状态

- 统计接口当前返回示例数据，后续可替换为真实统计源。
- 调用记录接口当前为设计文档，下一步按本设计实现。
