<template>
  <el-dialog
    :model-value="visible"
    title="人格管理"
    width="800px"
    @close="handleClose"
    destroy-on-close
  >
    <el-tabs v-model="activeTab">
      <!-- 预设人格 -->
      <el-tab-pane label="预设人格" name="presets">
        <div class="persona-grid">
          <div
            v-for="persona in presets"
            :key="persona.id"
            class="persona-card"
            :class="{ active: persona.is_active }"
          >
            <div class="persona-icon">{{ persona.icon }}</div>
            <div class="persona-name">{{ persona.name }}</div>
            <div class="persona-desc">{{ persona.description }}</div>
            <div class="persona-actions">
              <el-button
                v-if="!persona.is_active"
                type="primary"
                size="small"
                @click="activatePersona(persona.id)"
              >
                使用
              </el-button>
              <el-tag v-else type="success" size="small">使用中</el-tag>
              <el-button size="small" text @click="previewPersona(persona)">
                预览
              </el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 自定义人格 -->
      <el-tab-pane label="自定义人格" name="customs">
        <div class="custom-header">
          <el-button type="primary" @click="openCreateDialog">
            <el-icon><Plus /></el-icon>
            创建自定义人格
          </el-button>
        </div>

        <div class="persona-list" v-if="customs.length > 0">
          <div
            v-for="persona in customs"
            :key="persona.id"
            class="persona-item"
            :class="{ active: persona.is_active }"
          >
            <div class="persona-info">
              <span class="persona-icon-small">{{ persona.icon }}</span>
              <div class="persona-details">
                <div class="persona-name">{{ persona.name }}</div>
                <div class="persona-desc">{{ persona.description }}</div>
              </div>
            </div>
            <div class="persona-actions">
              <el-button
                v-if="!persona.is_active"
                size="small"
                @click="activatePersona(persona.id)"
              >
                使用
              </el-button>
              <el-tag v-else type="success" size="small">使用中</el-tag>
              <el-button size="small" text @click="openEditDialog(persona)">编辑</el-button>
              <el-button size="small" text type="danger" @click="deletePersona(persona)">删除</el-button>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无自定义人格" />
      </el-tab-pane>
    </el-tabs>

    <!-- 创建/编辑人格弹窗 -->
    <el-dialog
      v-model="showEditDialog"
      :title="editingPersona ? '编辑人格' : '创建人格'"
      width="500px"
      append-to-body
    >
      <el-form :model="personaForm" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="personaForm.name" placeholder="如: 客服专员" />
        </el-form-item>
        <el-form-item label="图标">
          <el-input v-model="personaForm.icon" placeholder="输入emoji" style="width: 100px" />
        </el-form-item>
        <el-form-item label="描述" required>
          <el-input
            v-model="personaForm.description"
            type="textarea"
            :rows="2"
            placeholder="描述这个人格的特点..."
          />
        </el-form-item>
        <el-form-item label="语气示例">
          <el-input
            v-model="personaForm.tone_examples_text"
            type="textarea"
            :rows="3"
            placeholder="每行一个示例，如：&#10;您好，很高兴为您服务！&#10;感谢您的反馈，我们会尽快处理。"
          />
        </el-form-item>
        <el-form-item label="应该做">
          <el-input
            v-model="personaForm.do_list_text"
            type="textarea"
            :rows="2"
            placeholder="每行一条，如：&#10;保持专业态度&#10;主动询问是否需要帮助"
          />
        </el-form-item>
        <el-form-item label="不应该做">
          <el-input
            v-model="personaForm.dont_list_text"
            type="textarea"
            :rows="2"
            placeholder="每行一条"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" @click="savePersona" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- 预览弹窗 -->
    <el-dialog v-model="showPreview" title="人格详情" width="450px" append-to-body>
      <div class="persona-preview" v-if="previewingPersona">
        <div class="preview-header">
          <span class="preview-icon">{{ previewingPersona.icon }}</span>
          <span class="preview-name">{{ previewingPersona.name }}</span>
        </div>
        <el-divider />
        <p class="preview-desc">{{ previewingPersona.description }}</p>
        <template v-if="previewingPersona.tone_examples?.length">
          <h4>语气示例</h4>
          <ul class="preview-list">
            <li v-for="(item, i) in previewingPersona.tone_examples" :key="i">{{ item }}</li>
          </ul>
        </template>
        <template v-if="previewingPersona.do_list?.length">
          <h4>应该做</h4>
          <ul class="preview-list do">
            <li v-for="(item, i) in previewingPersona.do_list" :key="i">✓ {{ item }}</li>
          </ul>
        </template>
        <template v-if="previewingPersona.dont_list?.length">
          <h4>不应该做</h4>
          <ul class="preview-list dont">
            <li v-for="(item, i) in previewingPersona.dont_list" :key="i">✗ {{ item }}</li>
          </ul>
        </template>
      </div>
    </el-dialog>

    <template #footer>
      <el-button @click="handleClose">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import * as aiConfigApi from '@/api/aiConfig'

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
}>()

const activeTab = ref('presets')
const presets = ref<aiConfigApi.AIPersona[]>([])
const customs = ref<aiConfigApi.AIPersona[]>([])
const showEditDialog = ref(false)
const showPreview = ref(false)
const editingPersona = ref<aiConfigApi.AIPersona | null>(null)
const previewingPersona = ref<aiConfigApi.AIPersona | null>(null)
const saving = ref(false)

const personaForm = ref({
  name: '',
  icon: '🎯',
  description: '',
  tone_examples_text: '',
  do_list_text: '',
  dont_list_text: ''
})

async function loadPersonas() {
  try {
    const res = await aiConfigApi.getAIPersonas()
    presets.value = res.presets || []
    customs.value = res.customs || []
  } catch (error) {
    console.error('Load personas error:', error)
  }
}

async function activatePersona(id: number) {
  try {
    await aiConfigApi.activateAIPersona(id)
    ElMessage.success('已切换人格')
    await loadPersonas()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '切换失败')
  }
}

function previewPersona(persona: aiConfigApi.AIPersona) {
  previewingPersona.value = persona
  showPreview.value = true
}

function openCreateDialog() {
  editingPersona.value = null
  personaForm.value = {
    name: '',
    icon: '🎯',
    description: '',
    tone_examples_text: '',
    do_list_text: '',
    dont_list_text: ''
  }
  showEditDialog.value = true
}

function openEditDialog(persona: aiConfigApi.AIPersona) {
  editingPersona.value = persona
  personaForm.value = {
    name: persona.name,
    icon: persona.icon || '🎯',
    description: persona.description,
    tone_examples_text: persona.tone_examples?.join('\n') || '',
    do_list_text: persona.do_list?.join('\n') || '',
    dont_list_text: persona.dont_list?.join('\n') || ''
  }
  showEditDialog.value = true
}

async function savePersona() {
  if (!personaForm.value.name || !personaForm.value.description) {
    ElMessage.warning('请填写名称和描述')
    return
  }

  saving.value = true
  try {
    const data: aiConfigApi.AIPersonaCreate | aiConfigApi.AIPersonaUpdate = {
      name: personaForm.value.name,
      icon: personaForm.value.icon,
      description: personaForm.value.description,
      tone_examples: personaForm.value.tone_examples_text.split('\n').filter(Boolean),
      do_list: personaForm.value.do_list_text.split('\n').filter(Boolean),
      dont_list: personaForm.value.dont_list_text.split('\n').filter(Boolean)
    }

    if (editingPersona.value) {
      await aiConfigApi.updateAIPersona(editingPersona.value.id, data)
      ElMessage.success('更新成功')
    } else {
      await aiConfigApi.createAIPersona(data as aiConfigApi.AIPersonaCreate)
      ElMessage.success('创建成功')
    }

    showEditDialog.value = false
    await loadPersonas()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function deletePersona(persona: aiConfigApi.AIPersona) {
  try {
    await ElMessageBox.confirm(`确定要删除人格 "${persona.name}" 吗？`, '确认删除', { type: 'warning' })
    await aiConfigApi.deleteAIPersona(persona.id)
    ElMessage.success('删除成功')
    await loadPersonas()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

function handleClose() {
  emit('update:visible', false)
}

watch(() => props.visible, (val) => {
  if (val) {
    loadPersonas()
  }
})

onMounted(() => {
  if (props.visible) {
    loadPersonas()
  }
})
</script>

<style scoped>
.persona-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.persona-card {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
  border: 2px solid transparent;
  transition: all 0.3s;
}

.persona-card:hover {
  border-color: #409eff;
}

.persona-card.active {
  border-color: #67c23a;
  background: #f0f9eb;
}

.persona-icon {
  font-size: 32px;
  margin-bottom: 8px;
}

.persona-name {
  font-weight: 600;
  margin-bottom: 4px;
}

.persona-desc {
  font-size: 12px;
  color: #909399;
  margin-bottom: 12px;
}

.persona-actions {
  display: flex;
  justify-content: center;
  gap: 8px;
}

.custom-header {
  margin-bottom: 16px;
}

.persona-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.persona-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px 16px;
}

.persona-item.active {
  background: #f0f9eb;
  border: 1px solid #67c23a;
}

.persona-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.persona-icon-small {
  font-size: 24px;
}

.persona-details .persona-name {
  font-weight: 600;
}

.persona-details .persona-desc {
  font-size: 12px;
  color: #909399;
  margin: 0;
}

.persona-preview .preview-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.preview-icon {
  font-size: 32px;
}

.preview-name {
  font-size: 18px;
  font-weight: 600;
}

.preview-desc {
  color: #606266;
  line-height: 1.6;
}

.preview-list {
  padding-left: 20px;
  margin: 8px 0;
}

.preview-list li {
  margin: 4px 0;
  color: #606266;
}

.preview-list.do li {
  color: #67c23a;
}

.preview-list.dont li {
  color: #f56c6c;
}

h4 {
  margin: 16px 0 8px;
  font-size: 14px;
  color: #303133;
}
</style>
