<template>
  <div class="admin-layout">
    <div class="admin-sidebar">
      <div class="admin-logo">
        <span class="logo-icon">🔐</span>
        <span class="logo-text">管理后台</span>
      </div>

      <div class="admin-menu">
        <div
          :class="['menu-item', { active: activeTab === 'dashboard' }]"
          @click="activeTab = 'dashboard'"
        >
          <span class="menu-icon">📊</span>
          <span>数据概览</span>
        </div>
        <div
          :class="['menu-item', { active: activeTab === 'messages' }]"
          @click="activeTab = 'messages'"
        >
          <span class="menu-icon">💬</span>
          <span>消息审计</span>
        </div>
        <div
          :class="['menu-item', { active: activeTab === 'persona' }]"
          @click="activeTab = 'persona'"
        >
          <span class="menu-icon">🎭</span>
          <span>人设规则</span>
        </div>
      </div>

      <div class="admin-footer">
        <el-button text @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
          退出登录
        </el-button>
      </div>
    </div>

    <div class="admin-content">
      <div v-if="activeTab === 'dashboard'" class="dashboard">
        <h2 class="page-title">数据概览</h2>

        <div class="stats-grid">
          <div class="stat-card">
            <div class="stat-icon">👥</div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.total_users }}</div>
              <div class="stat-label">总用户数</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">💬</div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.total_conversations }}</div>
              <div class="stat-label">总会话数</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">📨</div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.total_messages }}</div>
              <div class="stat-label">总消息数</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon">🔍</div>
            <div class="stat-info">
              <div class="stat-value">{{ stats.total_audits }}</div>
              <div class="stat-label">审计记录</div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="activeTab === 'messages'" class="messages-audit">
        <h2 class="page-title">消息审计</h2>

        <div class="filter-bar">
          <el-input
            v-model="filters.keyword"
            placeholder="搜索关键词"
            clearable
            style="width: 200px"
            @keyup.enter="loadMessages"
          />
          <el-input
            v-model.number="filters.user_id"
            type="number"
            placeholder="用户ID"
            clearable
            style="width: 150px"
          />
          <el-date-picker
            v-model="dateRange"
            type="datetimerange"
            range-separator="至"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            value-format="YYYY-MM-DD HH:mm:ss"
            style="width: 350px"
          />
          <el-button type="primary" @click="loadMessages">查询</el-button>
          <el-button type="success" @click="exportCSV">导出 CSV</el-button>
        </div>

        <div class="message-table">
          <el-table :data="auditMessages" border stripe style="width: 100%">
            <el-table-column prop="message_id" label="消息ID" width="100" />
            <el-table-column label="用户ID" width="100">
              <template #default="{ row }">
                {{ getUserIdByMessage(row.message_id) }}
              </template>
            </el-table-column>
            <el-table-column prop="processed_content" label="处理后内容" min-width="300">
              <template #default="{ row }">
                <div class="content-preview">{{ row.processed_content }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="persona_rule_version" label="规则版本" width="120" />
            <el-table-column prop="sensitive_filtered" label="敏感过滤" width="100">
              <template #default="{ row }">
                <el-tag :type="row.sensitive_filtered ? 'danger' : 'success'" size="small">
                  {{ row.sensitive_filtered ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="180">
              <template #default="{ row }">
                {{ formatTime(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button type="primary" size="small" @click="showDiff(row)">
                  查看Diff
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="pagination">
          <el-pagination
            v-model:current-page="filters.page"
            v-model:page-size="filters.page_size"
            :total="totalMessages"
            layout="total, prev, pager, next, jumper"
            @current-change="loadMessages"
          />
        </div>
      </div>

      <div v-if="activeTab === 'persona'" class="persona-rules">
        <h2 class="page-title">人设规则管理</h2>

        <div class="action-bar">
          <el-button type="primary" @click="showCreateRule = true">
            新建规则
          </el-button>
        </div>

        <div class="rules-list">
          <div
            v-for="rule in personaRules"
            :key="rule.id"
            :class="['rule-card', { production: rule.is_production }]"
          >
            <div class="rule-header">
              <span class="rule-version">v{{ rule.version }}</span>
              <el-tag v-if="rule.is_production" type="success" size="small">生产版本</el-tag>
            </div>
            <div class="rule-desc">{{ rule.description || '暂无描述' }}</div>
            <div class="rule-section">
              <div class="rule-label">系统提示词</div>
              <div class="rule-content">{{ rule.system_prompt }}</div>
            </div>
            <div class="rule-section">
              <div class="rule-label">口癖模式</div>
              <div class="rule-content mono">{{ rule.speech_pattern }}</div>
            </div>
            <div class="rule-footer">
              <span class="rule-date">创建于 {{ formatTime(rule.created_at) }}</span>
              <div>
                <el-button
                  v-if="!rule.is_production"
                  size="small"
                  type="primary"
                  @click="setProduction(rule.version)"
                >
                  设为生产
                </el-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <el-dialog v-model="showDiffDialog" title="消息 Diff 详情" width="700px">
        <div v-if="diffData" class="diff-content">
          <div class="diff-section">
            <div class="diff-label">原始内容（LLM 生成）</div>
            <div class="diff-box original">{{ diffData.speech_pattern_before || diffData.original_content }}</div>
          </div>
          <div class="diff-arrow">⬇️ 口癖追加</div>
          <div class="diff-section">
            <div class="diff-label">口癖追加后</div>
            <div class="diff-box speech">{{ diffData.speech_pattern_after }}</div>
          </div>
          <div class="diff-arrow">⬇️ 敏感过滤</div>
          <div class="diff-section">
            <div class="diff-label">最终入库内容</div>
            <div class="diff-box final">{{ diffData.processed_content }}</div>
          </div>
          <div class="diff-meta">
            <el-tag>规则版本: {{ diffData.persona_rule_version }}</el-tag>
            <el-tag :type="diffData.sensitive_filtered ? 'danger' : 'success'">
              敏感过滤: {{ diffData.sensitive_filtered ? '是' : '否' }}
            </el-tag>
          </div>
        </div>
      </el-dialog>

      <el-dialog v-model="showCreateRule" title="新建人设规则" width="500px">
        <el-form :model="newRule" label-width="100px">
          <el-form-item label="版本号">
            <el-input v-model="newRule.version" placeholder="例如: v1.1.0" />
          </el-form-item>
          <el-form-item label="系统提示词">
            <el-input v-model="newRule.system_prompt" type="textarea" :rows="3" />
          </el-form-item>
          <el-form-item label="口癖模式">
            <el-input v-model="newRule.speech_pattern" type="textarea" :rows="2" placeholder="suffix:♡ | replace:我->人家" />
          </el-form-item>
          <el-form-item label="描述">
            <el-input v-model="newRule.description" type="textarea" :rows="2" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showCreateRule = false">取消</el-button>
          <el-button type="primary" @click="createRule">创建</el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { SwitchButton } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { adminApi } from '@/utils/api'

const router = useRouter()
const authStore = useAuthStore()

const activeTab = ref('dashboard')
const stats = reactive({
  total_users: 0,
  total_conversations: 0,
  total_messages: 0,
  total_audits: 0
})

const filters = reactive({
  page: 1,
  page_size: 20,
  keyword: '',
  user_id: null,
  start_time: null,
  end_time: null
})

const dateRange = ref([])
const auditMessages = ref([])
const totalMessages = ref(0)
const showDiffDialog = ref(false)
const diffData = ref(null)
const messageUserMap = ref({})

const personaRules = ref([])
const showCreateRule = ref(false)
const newRule = reactive({
  version: '',
  system_prompt: '',
  speech_pattern: '',
  description: ''
})

function formatTime(timeStr) {
  if (!timeStr) return '-'
  const date = new Date(timeStr)
  return date.toLocaleString('zh-CN')
}

function getUserIdByMessage(messageId) {
  return messageUserMap.value[messageId] || '-'
}

async function loadStats() {
  try {
    const response = await adminApi.get('/admin/stats')
    Object.assign(stats, response.data)
  } catch (e) {
    console.error('加载统计数据失败', e)
  }
}

async function loadMessages() {
  if (dateRange.value && dateRange.value.length === 2) {
    filters.start_time = dateRange.value[0]
    filters.end_time = dateRange.value[1]
  } else {
    filters.start_time = null
    filters.end_time = null
  }

  const params = { ...filters }
  if (!params.user_id) delete params.user_id
  if (!params.keyword) delete params.keyword
  if (!params.start_time) delete params.start_time
  if (!params.end_time) delete params.end_time

  try {
    const response = await adminApi.get('/admin/messages', { params })
    auditMessages.value = response.data.items
    totalMessages.value = response.data.total

    auditMessages.value.forEach(item => {
      messageUserMap.value[item.message_id] = item.user_id || '-'
    })
  } catch (e) {
    console.error('加载消息列表失败', e)
  }
}

async function showDiff(audit) {
  try {
    const response = await adminApi.get(`/admin/messages/${audit.message_id}/diff`)
    diffData.value = response.data
    showDiffDialog.value = true
  } catch (e) {
    console.error('加载diff失败', e)
  }
}

async function exportCSV() {
  if (dateRange.value && dateRange.value.length === 2) {
    filters.start_time = dateRange.value[0]
    filters.end_time = dateRange.value[1]
  }

  const params = {}
  if (filters.keyword) params.keyword = filters.keyword
  if (filters.user_id) params.user_id = filters.user_id
  if (filters.start_time) params.start_time = filters.start_time
  if (filters.end_time) params.end_time = filters.end_time

  try {
    const response = await adminApi.get('/admin/export/csv', {
      params,
      responseType: 'blob'
    })

    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `messages_export_${Date.now()}.csv`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    ElMessage.success('导出成功')
  } catch (e) {
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  }
}

async function loadPersonaRules() {
  try {
    const response = await adminApi.get('/admin/persona-rules')
    personaRules.value = response.data
  } catch (e) {
    console.error('加载人设规则失败', e)
  }
}

async function createRule() {
  if (!newRule.version || !newRule.system_prompt || !newRule.speech_pattern) {
    ElMessage.warning('请填写完整信息')
    return
  }

  try {
    await adminApi.post('/admin/persona-rules', newRule)
    showCreateRule.value = false
    Object.assign(newRule, { version: '', system_prompt: '', speech_pattern: '', description: '' })
    await loadPersonaRules()
    ElMessage.success('规则创建成功')
  } catch (e) {
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  }
}

async function setProduction(version) {
  try {
    await adminApi.post(`/admin/persona-rules/${version}/set-production`)
    await loadPersonaRules()
    ElMessage.success('已设为生产版本')
  } catch (e) {
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  }
}

function handleLogout() {
  authStore.adminLogout()
  router.push('/admin/login')
}

onMounted(async () => {
  await loadStats()
  await loadMessages()
  await loadPersonaRules()
})
</script>

<style scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  background: #f0f2f5;
}

.admin-sidebar {
  width: 220px;
  background: #001529;
  display: flex;
  flex-direction: column;
}

.admin-logo {
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.logo-icon {
  font-size: 24px;
}

.logo-text {
  color: #fff;
  font-size: 16px;
  font-weight: bold;
}

.admin-menu {
  flex: 1;
  padding: 10px 0;
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 20px;
  color: rgba(255, 255, 255, 0.7);
  cursor: pointer;
  transition: all 0.3s;
}

.menu-item:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
}

.menu-item.active {
  background: #1890ff;
  color: #fff;
}

.menu-icon {
  font-size: 18px;
}

.admin-footer {
  padding: 15px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.admin-footer :deep(.el-button) {
  color: rgba(255, 255, 255, 0.7);
  width: 100%;
  justify-content: center;
}

.admin-content {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
}

.page-title {
  font-size: 22px;
  color: #333;
  margin-bottom: 20px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 20px;
}

.stat-card {
  background: #fff;
  border-radius: 8px;
  padding: 24px;
  display: flex;
  align-items: center;
  gap: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.stat-icon {
  font-size: 48px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
}

.stat-label {
  font-size: 14px;
  color: #666;
  margin-top: 4px;
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.message-table {
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
}

.content-preview {
  max-width: 400px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.action-bar {
  margin-bottom: 20px;
}

.rules-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 20px;
}

.rule-card {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  border: 2px solid transparent;
}

.rule-card.production {
  border-color: #67c23a;
}

.rule-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.rule-version {
  font-size: 18px;
  font-weight: bold;
  color: #333;
}

.rule-desc {
  color: #666;
  font-size: 14px;
  margin-bottom: 15px;
}

.rule-section {
  margin-bottom: 12px;
}

.rule-label {
  font-size: 12px;
  color: #999;
  margin-bottom: 4px;
}

.rule-content {
  font-size: 13px;
  color: #333;
  line-height: 1.5;
}

.rule-content.mono {
  font-family: monospace;
  background: #f5f5f5;
  padding: 8px;
  border-radius: 4px;
}

.rule-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 12px;
  border-top: 1px solid #eee;
  margin-top: 12px;
}

.rule-date {
  font-size: 12px;
  color: #999;
}

.diff-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.diff-section {
  margin-bottom: 8px;
}

.diff-label {
  font-size: 13px;
  color: #666;
  margin-bottom: 6px;
  font-weight: 500;
}

.diff-box {
  padding: 12px;
  border-radius: 6px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.diff-box.original {
  background: #f0f9ff;
  border: 1px solid #bae0ff;
}

.diff-box.speech {
  background: #fff7e6;
  border: 1px solid #ffd591;
}

.diff-box.final {
  background: #f6ffed;
  border: 1px solid #b7eb8f;
}

.diff-arrow {
  text-align: center;
  color: #999;
  font-size: 14px;
}

.diff-meta {
  display: flex;
  gap: 10px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #eee;
}
</style>
