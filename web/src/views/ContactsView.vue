<template>
  <div class="contacts-page">
    <el-container class="main-container">
      <el-header class="header">
        <div class="logo">AutoWeChat</div>
        <el-menu
          :default-active="activeMenu"
          mode="horizontal"
          :ellipsis="false"
          @select="handleMenuSelect"
        >
          <el-menu-item index="/conversations">会话</el-menu-item>
          <el-menu-item index="/contacts">联系人</el-menu-item>
          <el-menu-item index="/chatrooms">群聊</el-menu-item>
          <el-menu-item index="/settings">设置</el-menu-item>
        </el-menu>
      </el-header>

      <el-main class="main">
        <div class="toolbar">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索联系人..."
            clearable
            style="width: 300px;"
            @keyup.enter="loadContacts"
          />
          <el-select v-model="filterLevel" placeholder="等级筛选" clearable style="width: 120px;">
            <el-option label="全部" value="" />
            <el-option label="A级" value="A" />
            <el-option label="B级" value="B" />
            <el-option label="C级" value="C" />
            <el-option label="D级" value="D" />
          </el-select>
          <el-checkbox v-model="filterStarred">仅星标</el-checkbox>
          <el-button type="primary" @click="loadContacts">
            <el-icon><Search /></el-icon>
            搜索
          </el-button>
          <el-button type="success" @click="doSyncContacts" :loading="syncLoading">
            <el-icon><Refresh /></el-icon>
            同步联系人
          </el-button>
        </div>

        <div class="content">
          <el-table
            v-loading="loading"
            :data="contacts"
            style="width: 100%"
            @sort-change="handleSortChange"
            @row-click="showDetail"
          >
            <el-table-column label="头像" width="70" align="center">
              <template #default="{ row }">
                <el-avatar :size="40">
                  {{ (row.remark || row.nick_name || '?').charAt(0) }}
                </el-avatar>
              </template>
            </el-table-column>
            <el-table-column prop="remark" label="备注" min-width="120">
              <template #default="{ row }">
                <span>{{ row.remark || row.nick_name || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="nick_name" label="昵称" min-width="120">
              <template #default="{ row }">
                <span class="sub-text">{{ row.nick_name || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="level" label="等级" width="100" sortable="custom">
              <template #default="{ row }">
                <el-tag v-if="row.level" :type="getLevelType(row.level)" size="small">
                  {{ row.level }}级
                </el-tag>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
            <el-table-column label="星标" width="70" align="center">
              <template #default="{ row }">
                <el-icon
                  class="star-icon"
                  :class="{ active: row.is_starred }"
                  @click.stop="toggleStar(row)"
                >
                  <StarFilled v-if="row.is_starred" />
                  <Star v-else />
                </el-icon>
              </template>
            </el-table-column>
            <el-table-column prop="last_msg_time" label="最后联系" width="160" sortable="custom">
              <template #default="{ row }">
                <span v-if="row.last_msg_time">{{ formatDate(row.last_msg_time) }}</span>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
            <el-table-column prop="updated_at" label="更新时间" width="160" sortable="custom">
              <template #default="{ row }">
                {{ formatDate(row.updated_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" link size="small" @click.stop="openEditDialog(row)">编辑</el-button>
                <el-button type="primary" link size="small" @click.stop="goToChat(row)">聊天</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="pagination">
            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :page-sizes="[20, 50, 100]"
              :total="total"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleSizeChange"
              @current-change="handlePageChange"
            />
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 详情抽屉 -->
    <el-drawer
      v-model="detailDrawerVisible"
      title="联系人详情"
      size="450px"
      :destroy-on-close="true"
    >
      <div v-if="currentContact" class="detail-content">
        <!-- 头部信息 -->
        <div class="detail-header">
          <el-avatar :size="64">
            {{ (currentContact.remark || currentContact.nick_name || '?').charAt(0) }}
          </el-avatar>
          <div class="detail-name">
            <h3>{{ currentContact.remark || currentContact.nick_name || '未知' }}</h3>
            <span class="wxid">{{ currentContact.user_name }}</span>
          </div>
        </div>

        <!-- 基础信息 -->
        <el-descriptions :column="1" border class="detail-section">
          <el-descriptions-item label="昵称">{{ currentContact.nick_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="微信号">{{ currentContact.alias || '-' }}</el-descriptions-item>
          <el-descriptions-item label="等级">
            <el-tag v-if="currentContact.level" :type="getLevelType(currentContact.level)">
              {{ currentContact.level }}级
            </el-tag>
            <span v-else>未设置</span>
          </el-descriptions-item>
          <el-descriptions-item label="星标">
            <el-icon v-if="currentContact.is_starred" style="color: #E6A23C; font-size: 18px;"><StarFilled /></el-icon>
            <span v-else>未星标</span>
          </el-descriptions-item>
          <el-descriptions-item label="好友">
            <el-tag :type="currentContact.is_friend ? 'success' : 'info'" size="small">
              {{ currentContact.is_friend ? '是' : '否' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <!-- 备注 -->
        <div class="detail-section" v-if="currentContact.description">
          <h4>备注描述</h4>
          <p class="description-text">{{ currentContact.description }}</p>
        </div>

        <!-- 联系统计 -->
        <el-descriptions :column="1" border class="detail-section">
          <el-descriptions-item label="最后联系">
            {{ currentContact.last_msg_time ? formatDate(currentContact.last_msg_time) : '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="未读消息">{{ currentContact.unread_count || 0 }} 条</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatDate(currentContact.created_at) }}</el-descriptions-item>
        </el-descriptions>

        <!-- 快捷操作 -->
        <div class="quick-actions">
          <el-button type="primary" @click="goToChat(currentContact)">
            <el-icon><ChatDotRound /></el-icon> 发起聊天
          </el-button>
          <el-button @click="openEditDialog(currentContact)">
            <el-icon><Edit /></el-icon> 编辑
          </el-button>
          <el-button @click="toggleStarFromDetail">
            <el-icon><StarFilled v-if="currentContact.is_starred" /><Star v-else /></el-icon>
            {{ currentContact.is_starred ? '取消星标' : '添加星标' }}
          </el-button>
        </div>
      </div>
    </el-drawer>

    <!-- 编辑对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑联系人"
      width="500px"
      :destroy-on-close="true"
    >
      <el-form :model="editForm" label-width="80px">
        <el-form-item label="备注名称">
          <el-input v-model="editForm.remark" placeholder="输入备注名称" />
        </el-form-item>
        <el-form-item label="客户等级">
          <el-radio-group v-model="editForm.level">
            <el-radio-button value="A">A级</el-radio-button>
            <el-radio-button value="B">B级</el-radio-button>
            <el-radio-button value="C">C级</el-radio-button>
            <el-radio-button value="D">D级</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="星标">
          <el-switch v-model="editForm.is_starred" />
        </el-form-item>
        <el-form-item label="备注描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="输入备注描述"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveContact" :loading="saveLoading">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Star, StarFilled, ChatDotRound, Edit } from '@element-plus/icons-vue'
import * as contactApi from '@/api/contact'
import type { Contact } from '@/api/contact'

const router = useRouter()
const route = useRoute()

const loading = ref(false)
const syncLoading = ref(false)
const saveLoading = ref(false)
const contacts = ref<Contact[]>([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchKeyword = ref('')
const filterLevel = ref('')
const filterStarred = ref(false)

// 排序
const sortBy = ref('updated_at')
const sortOrder = ref('desc')

// 详情抽屉
const detailDrawerVisible = ref(false)
const currentContact = ref<Contact | null>(null)

// 编辑对话框
const editDialogVisible = ref(false)
const editForm = reactive({
  id: 0,
  remark: '',
  level: 'C',
  is_starred: false,
  description: ''
})

const activeMenu = computed(() => route.path)

function handleMenuSelect(index: string) {
  router.push(index)
}

function getLevelType(level: string) {
  const typeMap: Record<string, string> = {
    'A': 'danger',
    'B': 'warning',
    'C': 'success',
    'D': 'info'
  }
  return typeMap[level] || 'info'
}

function formatDate(dateStr: string) {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

async function loadContacts() {
  loading.value = true
  try {
    const params: Record<string, any> = {
      page: currentPage.value,
      page_size: pageSize.value,
      sort_by: sortBy.value,
      sort_order: sortOrder.value
    }
    if (searchKeyword.value) {
      params.keyword = searchKeyword.value
    }
    if (filterLevel.value) {
      params.level = filterLevel.value
    }
    if (filterStarred.value) {
      params.is_starred = true
    }

    const res = await contactApi.getContacts(params)
    if (res.items) {
      contacts.value = res.items as Contact[]
      total.value = res.total || 0
    } else if (res.data?.items) {
      contacts.value = res.data.items
      total.value = res.data.total
    }
  } catch (error) {
    console.error('Load contacts error:', error)
    ElMessage.error('加载联系人失败')
  } finally {
    loading.value = false
  }
}

async function doSyncContacts() {
  syncLoading.value = true
  try {
    const res = await contactApi.syncContacts()
    const syncedCount = res.synced_count || 0
    const cleanupCandidateCount = res.cleanup_candidate_count || 0
    const keepUserNames = (res.contacts || [])
      .map((item) => item.userName)
      .filter((name): name is string => Boolean(name))

    if (cleanupCandidateCount <= 0) {
      ElMessage.success(`同步成功，共 ${syncedCount} 个联系人，无需清理`)
      await loadContacts()
      return
    }

    try {
      await ElMessageBox.confirm(
        `同步完成，检测到 ${cleanupCandidateCount} 个本地多余联系人，是否立即清理？`,
        '联系人清理确认',
        {
          confirmButtonText: '确认清理',
          cancelButtonText: '暂不清理',
          type: 'warning'
        }
      )
    } catch {
      ElMessage.success(`同步成功，共 ${syncedCount} 个联系人（已跳过清理）`)
      await loadContacts()
      return
    }

    const cleanupRes = await contactApi.cleanupContacts({
      keep_user_names: keepUserNames
    })
    const deletedCount = cleanupRes.deleted_count || 0
    if (deletedCount > 0) {
      ElMessage.success(`同步成功 ${syncedCount} 个联系人，已清理 ${deletedCount} 个多余联系人`)
    } else {
      ElMessage.success(`同步成功，共 ${syncedCount} 个联系人，无需清理`)
    }
    await loadContacts()
  } catch (error: any) {
    console.error('Sync contacts error:', error)
    ElMessage.error(error.response?.data?.detail || '同步联系人失败')
  } finally {
    syncLoading.value = false
  }
}

function handleSortChange({ prop, order }: { prop: string; order: string | null }) {
  if (prop && order) {
    sortBy.value = prop
    sortOrder.value = order === 'ascending' ? 'asc' : 'desc'
  } else {
    sortBy.value = 'updated_at'
    sortOrder.value = 'desc'
  }
  loadContacts()
}

function handlePageChange(page: number) {
  currentPage.value = page
  loadContacts()
}

function handleSizeChange(size: number) {
  pageSize.value = size
  currentPage.value = 1
  loadContacts()
}

// 显示详情抽屉
function showDetail(contact: Contact) {
  currentContact.value = contact
  detailDrawerVisible.value = true
}

// 打开编辑对话框
function openEditDialog(contact: Contact) {
  editForm.id = contact.id
  editForm.remark = contact.remark || ''
  editForm.level = contact.level || 'C'
  editForm.is_starred = contact.is_starred || false
  editForm.description = contact.description || ''
  editDialogVisible.value = true
}

// 保存联系人
async function saveContact() {
  saveLoading.value = true
  try {
    await contactApi.updateContact(editForm.id, {
      remark: editForm.remark,
      level: editForm.level,
      is_starred: editForm.is_starred,
      description: editForm.description
    })
    ElMessage.success('保存成功')
    editDialogVisible.value = false
    // 更新列表中的数据
    const index = contacts.value.findIndex(c => c.id === editForm.id)
    if (index !== -1) {
      contacts.value[index].remark = editForm.remark
      contacts.value[index].level = editForm.level
      contacts.value[index].is_starred = editForm.is_starred
      contacts.value[index].description = editForm.description
    }
    // 更新详情抽屉中的数据
    if (currentContact.value && currentContact.value.id === editForm.id) {
      currentContact.value.remark = editForm.remark
      currentContact.value.level = editForm.level
      currentContact.value.is_starred = editForm.is_starred
      currentContact.value.description = editForm.description
    }
  } catch (error) {
    console.error('Save contact error:', error)
    ElMessage.error('保存失败')
  } finally {
    saveLoading.value = false
  }
}

// 切换星标
async function toggleStar(contact: Contact) {
  try {
    const res = await contactApi.toggleContactStar(contact.id)
    contact.is_starred = res.is_starred
    // 同步更新详情抽屉中的数据
    if (currentContact.value && currentContact.value.id === contact.id) {
      currentContact.value.is_starred = res.is_starred
    }
    ElMessage.success(res.is_starred ? '已添加星标' : '已取消星标')
  } catch (error) {
    console.error('Toggle star error:', error)
    ElMessage.error('操作失败')
  }
}

// 从详情抽屉切换星标
async function toggleStarFromDetail() {
  if (currentContact.value) {
    await toggleStar(currentContact.value)
  }
}

function goToChat(contact: Contact) {
  detailDrawerVisible.value = false
  router.push({
    path: '/conversations',
    query: { contact_id: contact.id, wxid: contact.user_name }
  })
}

onMounted(() => {
  loadContacts()
})
</script>

<style scoped>
.contacts-page {
  width: 100%;
  height: 100%;
}

.main-container {
  height: 100%;
}

.header {
  display: flex;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  padding: 0 20px;
}

.logo {
  font-size: 20px;
  font-weight: bold;
  margin-right: 40px;
}

.main {
  background: #f5f7fa;
  padding: 20px;
}

.toolbar {
  background: #fff;
  padding: 16px;
  margin-bottom: 16px;
  border-radius: 4px;
  display: flex;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
}

.content {
  background: #fff;
  border-radius: 4px;
  padding: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.sub-text {
  color: #909399;
}

.star-icon {
  cursor: pointer;
  font-size: 18px;
  color: #C0C4CC;
  transition: color 0.2s;
}

.star-icon:hover {
  color: #E6A23C;
}

.star-icon.active {
  color: #E6A23C;
}

/* 详情抽屉样式 */
.detail-content {
  padding: 0 20px;
}

.detail-header {
  display: flex;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid #EBEEF5;
}

.detail-name {
  margin-left: 16px;
}

.detail-name h3 {
  margin: 0 0 8px 0;
  font-size: 18px;
}

.detail-name .wxid {
  color: #909399;
  font-size: 13px;
}

.detail-section {
  margin-bottom: 20px;
}

.detail-section h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #606266;
}

.description-text {
  background: #F5F7FA;
  padding: 12px;
  border-radius: 4px;
  margin: 0;
  line-height: 1.6;
  color: #606266;
}

.quick-actions {
  margin-top: 24px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

:deep(.el-table__row) {
  cursor: pointer;
}

:deep(.el-table__row:hover) {
  background-color: #F5F7FA;
}
</style>
