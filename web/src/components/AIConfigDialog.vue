<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑AI配置' : '添加AI配置'"
    width="600px"
    @close="handleClose"
    destroy-on-close
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="100px"
      @submit.prevent
    >
      <!-- 配置名称 -->
      <el-form-item label="配置名称" prop="name">
        <el-input v-model="form.name" placeholder="如: 豆包大模型" />
      </el-form-item>

      <!-- 服务商 -->
      <el-form-item label="服务商" prop="provider">
        <el-select
          v-model="form.provider"
          placeholder="选择服务商"
          @change="handleProviderChange"
          style="width: 100%"
        >
          <el-option
            v-for="p in AI_PROVIDERS"
            :key="p.value"
            :label="p.label"
            :value="p.value"
          />
        </el-select>
      </el-form-item>

      <!-- API Base URL -->
      <el-form-item label="API地址" prop="base_url">
        <el-input v-model="form.base_url" placeholder="https://api.openai.com/v1">
          <template #prepend>URL</template>
        </el-input>
      </el-form-item>

      <!-- API Key -->
      <el-form-item label="API Key" prop="api_key">
        <el-input
          v-model="form.api_key"
          :type="showApiKey ? 'text' : 'password'"
          placeholder="输入API密钥"
        >
          <template #append>
            <el-button @click="showApiKey = !showApiKey">
              <el-icon>
                <View v-if="!showApiKey" />
                <Hide v-else />
              </el-icon>
            </el-button>
          </template>
        </el-input>
        <div class="form-tip">密钥将加密存储，不会明文显示</div>
      </el-form-item>

      <!-- 模型 -->
      <el-form-item label="模型" prop="model">
        <el-autocomplete
          v-model="form.model"
          :fetch-suggestions="queryModels"
          placeholder="选择或输入模型名称"
          style="width: 100%"
          clearable
        />
      </el-form-item>

      <!-- 高级配置 -->
      <el-divider>
        <el-button text @click="showAdvanced = !showAdvanced">
          高级配置
          <el-icon><ArrowDown v-if="showAdvanced" /><ArrowRight v-else /></el-icon>
        </el-button>
      </el-divider>

      <template v-if="showAdvanced">
        <el-form-item label="Temperature">
          <el-slider
            v-model="form.temperature"
            :min="0"
            :max="2"
            :step="0.1"
            show-input
            :show-input-controls="false"
          />
          <div class="form-tip">值越高回复越随机，越低越确定。推荐 0.7</div>
        </el-form-item>

        <el-form-item label="最大Token">
          <el-input-number
            v-model="form.max_tokens"
            :min="100"
            :max="128000"
            :step="100"
            style="width: 100%"
          />
        </el-form-item>

        <el-form-item label="超时时间">
          <el-input-number
            v-model="form.timeout"
            :min="10"
            :max="300"
            :step="10"
            style="width: 100%"
          >
            <template #append>秒</template>
          </el-input-number>
        </el-form-item>
      </template>

      <!-- 测试连接 -->
      <el-form-item>
        <el-button
          @click="handleTest"
          :loading="testing"
          :type="testResult?.success ? 'success' : testResult?.success === false ? 'danger' : 'default'"
        >
          <el-icon v-if="testResult?.success"><CircleCheck /></el-icon>
          <el-icon v-else-if="testResult?.success === false"><CircleClose /></el-icon>
          测试连接
        </el-button>
        <span v-if="testResult" class="test-result" :class="{ success: testResult.success, error: !testResult.success }">
          {{ testResult.message }}
          <template v-if="testResult.response_time"> ({{ testResult.response_time }}ms)</template>
        </span>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button
        type="primary"
        @click="handleSave"
        :loading="saving"
      >
        {{ isEdit ? '保存' : '保存并激活' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { View, Hide, ArrowDown, ArrowRight, CircleCheck, CircleClose } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import * as aiConfigApi from '@/api/aiConfig'
import { AI_PROVIDERS } from '@/api/aiConfig'

const props = defineProps<{
  visible: boolean
  config?: aiConfigApi.AIConfig | null
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'saved'): void
}>()

const formRef = ref<FormInstance>()
const saving = ref(false)
const testing = ref(false)
const showApiKey = ref(false)
const showAdvanced = ref(false)
const testResult = ref<aiConfigApi.AITestResult | null>(null)

const isEdit = computed(() => !!props.config?.id)

const defaultForm = {
  name: '',
  provider: 'doubao' as const,
  base_url: 'https://ark.cn-beijing.volces.com/api/v3',
  api_key: '',
  model: '',
  temperature: 0.7,
  max_tokens: 2000,
  timeout: 30
}

const form = ref({ ...defaultForm })

const rules: FormRules = {
  name: [
    { required: true, message: '请输入配置名称', trigger: 'blur' },
    { min: 2, max: 50, message: '长度在 2 到 50 个字符', trigger: 'blur' }
  ],
  provider: [
    { required: true, message: '请选择服务商', trigger: 'change' }
  ],
  base_url: [
    { required: true, message: '请输入API地址', trigger: 'blur' }
  ],
  api_key: [
    { required: true, message: '请输入API Key', trigger: 'blur' }
  ],
  model: [
    { required: true, message: '请选择或输入模型名称', trigger: 'blur' }
  ]
}

// 监听config变化，填充表单
watch(() => props.config, (newConfig) => {
  if (newConfig) {
    form.value = {
      name: newConfig.name,
      provider: newConfig.provider,
      base_url: newConfig.base_url,
      api_key: '', // API Key不回显
      model: newConfig.model,
      temperature: newConfig.temperature,
      max_tokens: newConfig.max_tokens,
      timeout: newConfig.timeout
    }
  } else {
    form.value = { ...defaultForm }
  }
  testResult.value = null
}, { immediate: true })

// 服务商变化时自动填充默认URL
function handleProviderChange(provider: string) {
  const found = AI_PROVIDERS.find(p => p.value === provider)
  if (found) {
    form.value.base_url = found.defaultUrl
    if (found.models.length > 0 && !form.value.model) {
      form.value.model = found.models[0]
    }
  }
}

// 模型搜索建议
function queryModels(queryString: string, cb: (results: { value: string }[]) => void) {
  const provider = AI_PROVIDERS.find(p => p.value === form.value.provider)
  if (provider && provider.models.length > 0) {
    const results = provider.models
      .filter(m => !queryString || m.toLowerCase().includes(queryString.toLowerCase()))
      .map(m => ({ value: m }))
    cb(results)
  } else {
    cb([])
  }
}

// 测试连接
async function handleTest() {
  if (!form.value.base_url || !form.value.api_key || !form.value.model) {
    ElMessage.warning('请先填写API地址、API Key和模型')
    return
  }

  testing.value = true
  testResult.value = null

  try {
    if (props.config?.id) {
      // 已保存的配置，使用ID测试
      // 如果修改了api_key，需要用新的测试
      testResult.value = await aiConfigApi.testAIConnection({
        base_url: form.value.base_url,
        api_key: form.value.api_key,
        model: form.value.model
      })
    } else {
      // 新配置，直接测试
      testResult.value = await aiConfigApi.testAIConnection({
        base_url: form.value.base_url,
        api_key: form.value.api_key,
        model: form.value.model
      })
    }
  } catch (error: any) {
    testResult.value = {
      success: false,
      message: error.response?.data?.detail || '连接失败'
    }
  } finally {
    testing.value = false
  }
}

// 保存
async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    if (isEdit.value && props.config?.id) {
      // 编辑
      await aiConfigApi.updateAIConfig(props.config.id, form.value)
      ElMessage.success('保存成功')
    } else {
      // 新建并激活
      await aiConfigApi.createAIConfig(form.value)
      ElMessage.success('创建成功')
    }
    emit('saved')
    handleClose()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

function handleClose() {
  emit('update:visible', false)
  formRef.value?.resetFields()
  form.value = { ...defaultForm }
  testResult.value = null
}
</script>

<style scoped>
.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.test-result {
  margin-left: 12px;
  font-size: 13px;
}

.test-result.success {
  color: #67c23a;
}

.test-result.error {
  color: #f56c6c;
}

:deep(.el-slider) {
  padding-right: 60px;
}

:deep(.el-slider__input) {
  width: 50px;
}
</style>
