<template>
  <div class="chat-layout">
    <div class="sidebar">
      <div class="sidebar-header">
        <div class="logo">
          <span class="logo-icon">💜</span>
          <span class="logo-text">魅魔 IM</span>
        </div>
        <el-button type="primary" size="small" @click="showCreateDialog = true">
          新建会话
        </el-button>
      </div>

      <div class="conversation-list">
        <div
          v-for="conv in conversations"
          :key="conv.id"
          :class="['conversation-item', { active: currentConversation?.id === conv.id, archived: conv.is_archived }]"
          @click="selectConversation(conv)"
        >
          <div class="conv-icon">💬</div>
          <div class="conv-info">
            <div class="conv-title">{{ conv.title }}</div>
            <div class="conv-meta">{{ conv.message_count }} 条消息</div>
          </div>
          <div class="conv-actions" v-if="!conv.is_archived">
            <el-dropdown @command="(cmd) => handleConvAction(cmd, conv)">
              <el-button text size="small">
                <el-icon><MoreFilled /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="rename">重命名</el-dropdown-item>
                  <el-dropdown-item command="archive">归档</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div v-if="conversations.length === 0" class="empty-conv">
          暂无会话，点击上方按钮创建
        </div>
      </div>

      <div class="sidebar-footer">
        <div class="user-info">
          <div class="user-avatar">{{ authStore.user?.username?.[0]?.toUpperCase() || 'U' }}</div>
          <div class="user-detail">
            <div class="username">{{ authStore.user?.username || '用户' }}</div>
            <div class="user-role">主人</div>
          </div>
        </div>
        <el-button text @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
          退出
        </el-button>
      </div>
    </div>

    <div class="chat-main">
      <div v-if="!currentConversation" class="welcome-screen">
        <div class="welcome-icon">😈</div>
        <h2>欢迎回来，主人～</h2>
        <p>选择左侧会话开始聊天，或创建新的会话</p>
      </div>

      <div v-else class="chat-content">
        <div class="chat-header">
          <div class="chat-title">
            <h3>{{ currentConversation.title }}</h3>
            <span v-if="currentConversation.is_archived" class="archived-badge">已归档</span>
          </div>
        </div>

        <div class="message-list" ref="messageListRef" @scroll="handleScroll">
          <div v-if="loadingMessages" class="loading-more">加载中...</div>
          <div
            v-for="msg in messages"
            :key="msg.id"
            :class="['message', msg.role]"
          >
            <div class="msg-avatar">
              {{ msg.role === 'user' ? '👤' : '😈' }}
            </div>
            <div class="msg-content">
              <div class="msg-bubble">{{ msg.content }}</div>
              <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
            </div>
          </div>
          <div v-if="sending" class="message assistant">
            <div class="msg-avatar">😈</div>
            <div class="msg-content">
              <div class="msg-bubble typing">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>

        <div class="chat-input">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :rows="2"
            placeholder="输入您的指令，主人..."
            :disabled="!currentConversation || currentConversation.is_archived || sending"
            @keydown.enter.ctrl="sendMessage"
          />
          <div class="input-actions">
            <span class="hint">Ctrl + Enter 发送</span>
            <el-button
              type="primary"
              :loading="sending"
              :disabled="!canSend || !currentConversation || currentConversation.is_archived"
              @click="sendMessage"
            >
              发送
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <el-dialog v-model="showCreateDialog" title="新建会话" width="400px">
      <el-input v-model="newConvTitle" placeholder="请输入会话标题" />
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="createConversation">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showRenameDialog" title="重命名会话" width="400px">
      <el-input v-model="renameTitle" placeholder="请输入新的会话标题" />
      <template #footer>
        <el-button @click="showRenameDialog = false">取消</el-button>
        <el-button type="primary" @click="renameConversation">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MoreFilled, SwitchButton } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/utils/api'

const router = useRouter()
const authStore = useAuthStore()

const conversations = ref([])
const currentConversation = ref(null)
const messages = ref([])
const inputMessage = ref('')
const sending = ref(false)
const loadingMessages = ref(false)
const messageListRef = ref(null)
const page = ref(1)
const hasMore = ref(true)

const showCreateDialog = ref(false)
const showRenameDialog = ref(false)
const newConvTitle = ref('')
const renameTitle = ref('')
const renamingConv = ref(null)

const canSend = computed(() => inputMessage.value.trim() && !sending.value)

function generateClientMsgId() {
  return 'client_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
}

function formatTime(timeStr) {
  const date = new Date(timeStr)
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

async function loadConversations() {
  try {
    const response = await api.get('/conversations', { params: { include_archived: true, page_size: 100 } })
    conversations.value = response.data.items
    if (conversations.value.length > 0 && !currentConversation.value) {
      selectConversation(conversations.value[0])
    }
  } catch (e) {
    console.error('加载会话列表失败', e)
  }
}

async function selectConversation(conv) {
  currentConversation.value = conv
  messages.value = []
  page.value = 1
  hasMore.value = true
  await loadMessages()
  scrollToBottom()
}

async function loadMessages() {
  if (!currentConversation.value || loadingMessages.value) return

  loadingMessages.value = true
  try {
    const response = await api.get(`/conversations/${currentConversation.value.id}/messages`, {
      params: { page: page.value, page_size: 50 }
    })
    const newMessages = response.data.items
    if (page.value === 1) {
      messages.value = newMessages
    } else {
      messages.value = [...newMessages, ...messages.value]
    }
    hasMore.value = response.data.has_more
  } catch (e) {
    console.error('加载消息失败', e)
  } finally {
    loadingMessages.value = false
  }
}

function handleScroll() {
  if (messageListRef.value?.scrollTop === 0 && hasMore.value && !loadingMessages.value) {
    page.value++
    loadMessages()
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight
    }
  })
}

async function sendMessage() {
  if (!canSend.value || !currentConversation.value) return

  const content = inputMessage.value.trim()
  const clientMsgId = generateClientMsgId()

  sending.value = true
  inputMessage.value = ''

  try {
    const response = await api.post(
      `/conversations/${currentConversation.value.id}/messages`,
      { content, client_msg_id: clientMsgId }
    )

    messages.value.push(response.data.user_message)
    messages.value.push(response.data.assistant_message)

    currentConversation.value.message_count += 2

    scrollToBottom()
  } catch (e) {
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  } finally {
    sending.value = false
  }
}

async function createConversation() {
  if (!newConvTitle.value.trim()) {
    ElMessage.warning('请输入会话标题')
    return
  }

  try {
    const response = await api.post('/conversations', { title: newConvTitle.value.trim() })
    showCreateDialog.value = false
    newConvTitle.value = ''
    await nextTick()
    const newConv = response.data
    await loadConversations()
    const matched = conversations.value.find(c => c.id === newConv.id) || newConv
    await selectConversation(matched)
    ElMessage.success('会话创建成功')
  } catch (e) {
    console.error('创建会话失败', e)
    showCreateDialog.value = false
    newConvTitle.value = ''
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    } else {
      ElMessage.error('创建会话失败')
    }
  }
}

function handleConvAction(cmd, conv) {
  if (cmd === 'rename') {
    renamingConv.value = conv
    renameTitle.value = conv.title
    showRenameDialog.value = true
  } else if (cmd === 'archive') {
    archiveConversation(conv)
  }
}

async function renameConversation() {
  if (!renamingConv.value || !renameTitle.value.trim()) return

  try {
    await api.patch(`/conversations/${renamingConv.value.id}`, { title: renameTitle.value.trim() })
    showRenameDialog.value = false
    renamingConv.value = null
    renameTitle.value = ''
    await loadConversations()
    if (currentConversation.value?.id === renamingConv.value?.id) {
      currentConversation.value.title = renameTitle.value.trim()
    }
    ElMessage.success('重命名成功')
  } catch (e) {
    if (e?.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  }
}

async function archiveConversation(conv) {
  try {
    await ElMessageBox.confirm(
      `确定要归档会话「${conv.title}」吗？`,
      '确认归档',
      { type: 'warning' }
    )
    await api.patch(`/conversations/${conv.id}`, { is_archived: true })
    await loadConversations()
    if (currentConversation.value?.id === conv.id) {
      currentConversation.value = null
    }
    ElMessage.success('归档成功')
  } catch (e) {
    if (e !== 'cancel') {
      console.error(e)
    }
  }
}

function handleLogout() {
  authStore.logout()
  router.push('/login')
}

onMounted(async () => {
  await loadConversations()
})
</script>

<style scoped>
.chat-layout {
  display: flex;
  height: 100vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
}

.sidebar {
  width: 280px;
  background: rgba(0, 0, 0, 0.3);
  border-right: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  flex-direction: column;
}

.sidebar-header {
  padding: 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 15px;
}

.logo-icon {
  font-size: 28px;
}

.logo-text {
  color: #fff;
  font-size: 18px;
  font-weight: bold;
}

.conversation-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
}

.conversation-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.2s;
  margin-bottom: 4px;
}

.conversation-item:hover {
  background: rgba(255, 255, 255, 0.1);
}

.conversation-item.active {
  background: rgba(233, 69, 96, 0.3);
}

.conversation-item.archived {
  opacity: 0.6;
}

.conv-icon {
  font-size: 24px;
}

.conv-info {
  flex: 1;
  overflow: hidden;
}

.conv-title {
  color: #fff;
  font-size: 14px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-meta {
  color: rgba(255, 255, 255, 0.5);
  font-size: 12px;
  margin-top: 4px;
}

.empty-conv {
  text-align: center;
  color: rgba(255, 255, 255, 0.5);
  padding: 40px 20px;
  font-size: 14px;
}

.sidebar-footer {
  padding: 15px 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: linear-gradient(135deg, #e94560, #ff6b6b);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: bold;
}

.user-detail .username {
  color: #fff;
  font-size: 14px;
}

.user-detail .user-role {
  color: rgba(255, 255, 255, 0.5);
  font-size: 12px;
}

.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.welcome-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #fff;
}

.welcome-icon {
  font-size: 80px;
  margin-bottom: 20px;
}

.welcome-screen h2 {
  font-size: 28px;
  margin-bottom: 10px;
}

.welcome-screen p {
  color: rgba(255, 255, 255, 0.6);
}

.chat-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-header {
  padding: 15px 25px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.chat-title h3 {
  color: #fff;
  font-size: 16px;
  margin: 0;
  display: inline-block;
}

.archived-badge {
  margin-left: 10px;
  padding: 2px 8px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.7);
}

.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.message {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}

.message.user {
  flex-direction: row-reverse;
}

.msg-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
}

.msg-content {
  max-width: 60%;
}

.message.user .msg-content {
  text-align: right;
}

.msg-bubble {
  display: inline-block;
  padding: 12px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  line-height: 1.6;
  word-wrap: break-word;
  max-width: 100%;
}

.message.user .msg-bubble {
  background: linear-gradient(135deg, #e94560, #ff6b6b);
}

.msg-time {
  color: rgba(255, 255, 255, 0.4);
  font-size: 12px;
  margin-top: 4px;
}

.typing {
  display: flex;
  gap: 4px;
  padding: 16px;
}

.typing span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.5);
  animation: typing 1.4s infinite;
}

.typing span:nth-child(2) {
  animation-delay: 0.2s;
}

.typing span:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes typing {
  0%, 60%, 100% { transform: translateY(0); opacity: 0.5; }
  30% { transform: translateY(-8px); opacity: 1; }
}

.loading-more {
  text-align: center;
  color: rgba(255, 255, 255, 0.5);
  padding: 10px;
  font-size: 14px;
}

.chat-input {
  padding: 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.input-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 10px;
}

.hint {
  color: rgba(255, 255, 255, 0.4);
  font-size: 12px;
}

:deep(.el-textarea__inner) {
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

:deep(.el-textarea__inner::placeholder) {
  color: rgba(255, 255, 255, 0.4);
}
</style>
