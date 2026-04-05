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

## 备注

- 统计接口当前返回示例数据，后续可替换为真实统计源。
