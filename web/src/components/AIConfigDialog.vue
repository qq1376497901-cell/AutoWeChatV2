<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑 AI 配置' : '新增 AI 配置'"
    width="600px"
    @close="handleClose"
    destroy-on-close
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="110px"
      @submit.prevent
    >
      <el-form-item label="配置名称" prop="name">
        <el-input v-model="form.name" placeholder="如：DeepSeek 主配置" />
      </el-form-item>

      <el-form-item label="服务商" prop="provider">
        <el-select
          v-model="form.provider"
          placeholder="请选择服务商"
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

      <el-form-item label="API 地址" prop="base_url">
        <el-input v-model="form.base_url" placeholder="https://api.openai.com/v1">
          <template #prepend>URL</template>
        </el-input>
      </el-form-item>

      <el-form-item label="API Key" prop="api_key">
        <el-input
          v-model="form.api_key"
          :type="showApiKey ? 'text' : 'password'"
          placeholder="请输入 API Key"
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
        <div class="form-tip">测试阶段支持明文回填展示。</div>
      </el-form-item>

      <el-form-item label="模型" prop="model">
        <div class="model-row">
          <el-select
            v-model="form.model"
            placeholder="请选择模型"
            style="width: 100%"
            clearable
            filterable
            :loading="isDeepSeek && modelLoading"
          >
            <el-option
              v-for="model in modelOptions"
              :key="model"
              :label="model"
              :value="model"
            />
          </el-select>
          <el-button
            v-if="isDeepSeek"
            @click="refreshModels"
            :loading="modelLoading"
          >
            拉取模型
          </el-button>
        </div>
        <div v-if="isDeepSeek" class="form-tip">
          DeepSeek 会通过官方模型接口实时拉取，填写 API Key 后可直接获取。
        </div>
      </el-form-item>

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
          <div class="form-tip">值越高越随机，推荐 0.7。</div>
        </el-form-item>

        <el-form-item label="最大 Token">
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
            <template #append>s</template>
          </el-input-number>
        </el-form-item>
      </template>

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
import { computed, ref, watch } from 'vue'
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

type AIForm = {
  name: string
  provider: aiConfigApi.AIConfig['provider']
  base_url: string
  api_key: string
  model: string
  temperature: number
  max_tokens: number
  timeout: number
}

const formRef = ref<FormInstance>()
const saving = ref(false)
const testing = ref(false)
const showApiKey = ref(false)
const showAdvanced = ref(false)
const testResult = ref<aiConfigApi.AITestResult | null>(null)
const originalApiKey = ref('')
const modelLoading = ref(false)
const remoteModels = ref<string[]>([])
const lastModelsFetchKey = ref('')
let modelsDebounceTimer: ReturnType<typeof setTimeout> | null = null

const isEdit = computed(() => !!props.config?.id)
const isDeepSeek = computed(() => form.value.provider === 'deepseek')

const defaultForm: AIForm = {
  name: '',
  provider: 'doubao',
  base_url: 'https://ark.cn-beijing.volces.com/api/v3',
  api_key: '',
  model: '',
  temperature: 0.7,
  max_tokens: 2000,
  timeout: 30
}

const form = ref<AIForm>({ ...defaultForm })

const modelOptions = computed(() => {
  const provider = AI_PROVIDERS.find(p => p.value === form.value.provider)
  const options = isDeepSeek.value ? remoteModels.value : (provider?.models || [])

  if (form.value.model && !options.includes(form.value.model)) {
    return [form.value.model, ...options]
  }

  return options
})

const rules: FormRules = {
  name: [
    { required: true, message: '请输入配置名称', trigger: 'blur' },
    { min: 2, max: 50, message: '长度应为 2-50 个字符', trigger: 'blur' }
  ],
  provider: [
    { required: true, message: '请选择服务商', trigger: 'change' }
  ],
  base_url: [
    { required: true, message: '请输入 API 地址', trigger: 'blur' }
  ],
  api_key: [
    { required: true, message: '请输入 API Key', trigger: 'blur' }
  ],
  model: [
    { required: true, message: '请选择模型', trigger: 'change' }
  ]
}

function fillFormFromConfig(config?: aiConfigApi.AIConfig | null) {
  if (config) {
    form.value = {
      name: config.name,
      provider: config.provider,
      base_url: config.base_url,
      api_key: config.api_key || '',
      model: config.model,
      temperature: config.temperature,
      max_tokens: config.max_tokens,
      timeout: config.timeout
    }
    originalApiKey.value = config.api_key || ''
  } else {
    form.value = { ...defaultForm }
    originalApiKey.value = ''
  }

  remoteModels.value = []
  lastModelsFetchKey.value = ''
  showApiKey.value = false
  testResult.value = null

  if (config?.provider === 'deepseek' && config.base_url && config.api_key) {
    loadRemoteModels(true)
  }
}

watch(
  [() => props.visible, () => props.config],
  ([visible, config]) => {
    if (!visible) return
    fillFormFromConfig(config)
  },
  { immediate: true }
)

function handleProviderChange(provider: string) {
  const found = AI_PROVIDERS.find(p => p.value === provider)
  if (!found) return

  form.value.base_url = found.defaultUrl
  remoteModels.value = []
  lastModelsFetchKey.value = ''

  if (provider === 'deepseek') {
    form.value.model = ''
    return
  }

  if (found.models.length > 0 && !form.value.model) {
    form.value.model = found.models[0]
  }
}

function getModelsFetchKey(): string {
  return `${form.value.provider}|${form.value.base_url}|${form.value.api_key}`
}

async function loadRemoteModels(silent: boolean = false, force: boolean = false) {
  if (!isDeepSeek.value) return
  if (!form.value.base_url || !form.value.api_key) return

  const key = getModelsFetchKey()
  if (!force && key === lastModelsFetchKey.value && remoteModels.value.length > 0) {
    return
  }

  modelLoading.value = true
  try {
    const res = await aiConfigApi.fetchAIModels({
      base_url: form.value.base_url,
      api_key: form.value.api_key
    })

    remoteModels.value = res.items || []
    lastModelsFetchKey.value = key

    if (!form.value.model && remoteModels.value.length > 0) {
      form.value.model = remoteModels.value[0]
    }
  } catch (error: any) {
    remoteModels.value = []
    if (!silent) {
      ElMessage.error(error.response?.data?.detail || '获取模型列表失败')
    }
  } finally {
    modelLoading.value = false
  }
}

async function refreshModels() {
  await loadRemoteModels(false, true)
}

async function handleTest() {
  if (!form.value.base_url || !form.value.api_key || !form.value.model) {
    ElMessage.warning('请先填写 API 地址、API Key 和模型')
    return
  }

  testing.value = true
  testResult.value = null

  try {
    testResult.value = await aiConfigApi.testAIConnection({
      base_url: form.value.base_url,
      api_key: form.value.api_key,
      model: form.value.model
    })
  } catch (error: any) {
    testResult.value = {
      success: false,
      message: error.response?.data?.detail || '连接失败'
    }
  } finally {
    testing.value = false
  }
}

async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    if (isEdit.value && props.config?.id) {
      const payload: aiConfigApi.AIConfigUpdate = { ...form.value }
      if (form.value.api_key === originalApiKey.value) {
        delete payload.api_key
      }
      await aiConfigApi.updateAIConfig(props.config.id, payload)
      ElMessage.success('保存成功')
    } else {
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
  if (modelsDebounceTimer) {
    clearTimeout(modelsDebounceTimer)
    modelsDebounceTimer = null
  }

  emit('update:visible', false)
  formRef.value?.resetFields()
  form.value = { ...defaultForm }
  originalApiKey.value = ''
  showApiKey.value = false
  testResult.value = null
}

watch(
  [() => form.value.provider, () => form.value.base_url, () => form.value.api_key],
  ([provider, baseUrl, apiKey]) => {
    if (modelsDebounceTimer) {
      clearTimeout(modelsDebounceTimer)
      modelsDebounceTimer = null
    }

    if (provider !== 'deepseek') return

    remoteModels.value = []
    lastModelsFetchKey.value = ''

    if (baseUrl && apiKey) {
      modelsDebounceTimer = setTimeout(() => {
        loadRemoteModels(true, true)
      }, 500)
    }
  }
)
</script>

<style scoped>
.model-row {
  display: flex;
  gap: 8px;
  width: 100%;
}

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