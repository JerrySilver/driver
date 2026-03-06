<template>
  <div class="monitor">
    <el-card class="monitor-card">
      <template #header>
        <div class="card-header">
          <span>实时监控</span>
          <div class="header-actions">
            <el-switch
              v-model="alertSoundEnabled"
              inline-prompt
              active-text="声音开"
              inactive-text="声音关"
              size="small"
            />
            <el-tag size="small" :type="wsConnected ? 'success' : 'warning'">
              {{ wsConnected ? '实时推送中' : wsUnavailable ? '浏览器不支持 WS' : '轮询模式' }}
            </el-tag>
            <el-button :icon="Refresh" @click="refreshAll">刷新</el-button>
          </div>
        </div>
      </template>

      <el-row :gutter="16" class="toolbar-row">
        <el-col :xs="24" :md="10">
          <el-select
            v-model="selectedDeviceId"
            placeholder="请选择设备"
            style="width: 100%"
            filterable
            :loading="devicesLoading"
          >
            <el-option
              v-for="device in devices"
              :key="device.id"
              :label="`${device.name} (${device.device_type || '-'})`"
              :value="device.id"
            />
          </el-select>
        </el-col>
        <el-col :xs="24" :md="14" class="task-actions">
          <el-button
            type="success"
            :disabled="!selectedDeviceId || !isAdmin || taskRunning"
            :loading="taskChanging"
            @click="startTask"
          >
            启动推理
          </el-button>
          <el-button
            type="danger"
            :disabled="!selectedDeviceId || !isAdmin || !taskRunning"
            :loading="taskChanging"
            @click="stopTask"
          >
            停止推理
          </el-button>
          <el-tag v-if="!isAdmin" type="warning">仅管理员可控制推理任务</el-tag>
        </el-col>
      </el-row>

      <el-card shadow="never" class="video-panel">
        <template #header>
          <div class="video-header">
            <span>实时画面预览</span>
            <el-button link type="primary" @click="reloadStream">重连画面</el-button>
          </div>
        </template>

        <img
          v-if="streamUrl && !streamError"
          :src="streamUrl"
          class="live-stream"
          alt="实时监控画面"
          @error="onStreamError"
        />
        <div v-else class="video-placeholder">
          {{ streamError || '请选择设备后预览画面' }}
        </div>
      </el-card>

      <el-row :gutter="16" class="status-row">
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">状态</div>
            <el-tag :type="statusType(taskStatus.status)">{{ taskStatus.status }}</el-tag>
          </div>
        </el-col>
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">模式</div>
            <div class="value">{{ taskStatus.mode || '-' }}</div>
          </div>
        </el-col>
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">FPS</div>
            <div class="value">{{ taskStatus.fps }}</div>
          </div>
        </el-col>
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">总帧数</div>
            <div class="value">{{ taskStatus.total_frames }}</div>
          </div>
        </el-col>
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">事件数</div>
            <div class="value">{{ taskStatus.events_detected }}</div>
          </div>
        </el-col>
        <el-col :xs="12" :md="4">
          <div class="stat-box">
            <div class="label">启动时间</div>
            <div class="value small">{{ formatDate(taskStatus.started_at) }}</div>
          </div>
        </el-col>
      </el-row>

      <el-alert
        v-if="taskStatus.last_error"
        type="error"
        :closable="false"
        show-icon
        :title="`任务异常：${taskStatus.last_error}`"
        class="error-alert"
      />

      <el-alert
        v-if="latestAlertEvent"
        type="error"
        show-icon
        :closable="true"
        class="realtime-alert"
        @close="latestAlertEvent = null"
      >
        <template #title>
          实时报警：{{ eventDisplayName(latestAlertEvent.event_type) }}（设备 {{ latestAlertEvent.device_id }}）
        </template>
        <template #default>
          时间：{{ formatDate(latestAlertEvent.created_at) }}，置信度：{{ Number(latestAlertEvent.confidence || 0).toFixed(2) }}，
          状态：{{ dispositionLabel(latestAlertEvent.disposition_status) }}
          <el-button link type="danger" @click="goToEventsPage(latestAlertEvent)">去历史页检索</el-button>
          <el-button link type="primary" @click="openEventDetail(latestAlertEvent)">查看详情</el-button>
        </template>
      </el-alert>

      <el-card shadow="never" class="events-panel">
        <template #header>
          <span>最近事件（当前设备）</span>
        </template>
        <el-table
          :data="recentEvents"
          size="small"
          v-loading="eventsLoading"
          :row-class-name="eventRowClassName"
        >
          <el-table-column prop="event_type" label="事件类型" width="130">
            <template #default="{ row }">
              <el-tag :type="eventTagType(row.event_type)">
                {{ row.event_type }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="dispositionTagType(row.disposition_status)">
                {{ dispositionLabel(row.disposition_status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="confidence" label="置信度" width="100">
            <template #default="{ row }">
              {{ Number(row.confidence || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="时间" min-width="180">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="元数据" min-width="260">
            <template #default="{ row }">
              <el-text truncated>
                {{ stringifyMeta(row.extra_data) }}
              </el-text>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEventDetail(row)">详情</el-button>
              <el-button link type="danger" @click="goToEventsPage(row)">检索</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="alerts-history-panel">
        <template #header>
          <div class="history-header">
            <span>实时报警记录</span>
            <el-button link @click="clearAlertHistory">清空</el-button>
          </div>
        </template>
        <el-empty v-if="alertHistory.length === 0" description="暂无实时报警记录" :image-size="60" />
        <el-table v-else :data="alertHistory" size="small" max-height="240">
          <el-table-column prop="event_type" label="类型" width="130">
            <template #default="{ row }">
              <el-tag :type="eventTagType(row.event_type)">
                {{ eventDisplayName(row.event_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="dispositionTagType(row.disposition_status)">
                {{ dispositionLabel(row.disposition_status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="confidence" label="置信度" width="100">
            <template #default="{ row }">
              {{ Number(row.confidence || 0).toFixed(2) }}
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="时间" min-width="180">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEventDetail(row)">详情</el-button>
              <el-button link type="danger" @click="goToEventsPage(row)">检索</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </el-card>

    <el-drawer v-model="detailVisible" title="事件详情" size="40%">
      <el-descriptions :column="1" border>
        <el-descriptions-item label="ID">{{ currentEvent?.id || '-' }}</el-descriptions-item>
        <el-descriptions-item label="设备ID">{{ currentEvent?.device_id || '-' }}</el-descriptions-item>
        <el-descriptions-item label="事件类型">
          {{ eventDisplayName(currentEvent?.event_type || '-') }}
        </el-descriptions-item>
        <el-descriptions-item label="置信度">
          {{ Number(currentEvent?.confidence || 0).toFixed(2) }}
        </el-descriptions-item>
        <el-descriptions-item label="时间">{{ formatDate(currentEvent?.created_at) }}</el-descriptions-item>
        <el-descriptions-item label="处置状态">
          <el-tag :type="dispositionTagType(currentEvent?.disposition_status)">
            {{ dispositionLabel(currentEvent?.disposition_status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="处置时间">{{ formatDate(currentEvent?.disposition_at) }}</el-descriptions-item>
        <el-descriptions-item label="处置备注">{{ currentEvent?.disposition_note || '-' }}</el-descriptions-item>
      </el-descriptions>
      <div v-if="isAdmin" class="drawer-actions">
        <el-space wrap>
          <el-button size="small" type="success" :loading="dispositionSaving" @click="setCurrentEventDisposition('confirmed')">
            标记已确认
          </el-button>
          <el-button size="small" type="warning" :loading="dispositionSaving" @click="setCurrentEventDisposition('false_alarm')">
            标记误报
          </el-button>
          <el-button size="small" :loading="dispositionSaving" @click="setCurrentEventDisposition('ignored')">
            标记忽略
          </el-button>
          <el-button size="small" :loading="dispositionSaving" @click="setCurrentEventDisposition('pending')">
            恢复待处理
          </el-button>
        </el-space>
      </div>
      <div class="media-title">事件证据</div>
      <div v-if="!hasMedia(currentEvent)" class="media-empty">暂无截图或视频片段</div>
      <div v-else class="media-grid">
        <div v-if="currentEvent?.snapshot_url" class="media-item">
          <div class="media-item-title">截图</div>
          <el-image
            :src="resolveMediaUrl(currentEvent.snapshot_url)"
            fit="cover"
            class="snapshot-image"
            :preview-src-list="[resolveMediaUrl(currentEvent.snapshot_url)]"
            preview-teleported
          />
        </div>
        <div v-if="currentEvent?.video_url" class="media-item">
          <div class="media-item-title">片段</div>
          <video
            ref="clipVideoRef"
            class="clip-video"
            controls
            preload="metadata"
            :src="resolveMediaUrl(currentEvent.video_url)"
            @loadedmetadata="handleVideoLoadedMetadata"
            @timeupdate="handleVideoTimeUpdate"
            @play="clipPlaying = true"
            @pause="clipPlaying = false"
          />
          <div class="timeline-panel">
            <div class="timeline-actions">
              <el-button size="small" @click="seekVideoBy(-10)">-10s</el-button>
              <el-button size="small" @click="seekVideoBy(-5)">-5s</el-button>
              <el-button size="small" type="primary" @click="toggleVideoPlayback">
                {{ clipPlaying ? '暂停' : '播放' }}
              </el-button>
              <el-button size="small" @click="seekVideoBy(5)">+5s</el-button>
              <el-button size="small" @click="seekVideoBy(10)">+10s</el-button>
            </div>
            <el-slider
              :model-value="clipCurrentTime"
              :max="Math.max(clipDuration, 0.1)"
              :step="0.1"
              @input="seekVideoTo"
            />
            <div class="timeline-meta">
              <span>{{ formatDuration(clipCurrentTime) }} / {{ formatDuration(clipDuration) }}</span>
              <span v-if="eventOffsetSeconds !== null">事件点约在 {{ formatDuration(eventOffsetSeconds) }}</span>
            </div>
          </div>
        </div>
      </div>
      <div class="json-title">extra_data</div>
      <pre class="json-block">{{ prettyMeta(currentEvent?.extra_data) }}</pre>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getDevices } from '@/api/devices'
import { getEvent, getEvents, updateEventDisposition } from '@/api/events'
import { getInferenceStatus, startInference, stopInference } from '@/api/inference'

const POLL_INTERVAL_MS = 3000
const WS_HEARTBEAT_MS = 20000
const WS_RECONNECT_MS = 3000

const router = useRouter()
const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.role === 'admin')

const devices = ref([])
const devicesLoading = ref(false)
const eventsLoading = ref(false)
const taskChanging = ref(false)
const selectedDeviceId = ref(null)

const taskStatus = ref({
  device_id: null,
  status: 'stopped',
  mode: 'unknown',
  fps: 0,
  total_frames: 0,
  events_detected: 0,
  started_at: null,
  last_error: null
})

const recentEvents = ref([])
const taskRunning = computed(() => taskStatus.value.status === 'running')
const wsConnected = ref(false)
const wsUnavailable = ref(false)
const alertSoundEnabled = ref(true)
const latestAlertEvent = ref(null)
const highlightedEventIds = ref([])
const streamReloadSeed = ref(Date.now())
const streamError = ref('')
const alertHistory = ref([])
const detailVisible = ref(false)
const currentEvent = ref(null)
const clipVideoRef = ref(null)
const clipDuration = ref(0)
const clipCurrentTime = ref(0)
const clipPlaying = ref(false)
const dispositionSaving = ref(false)

let pollingTimer = null
let heartbeatTimer = null
let reconnectTimer = null
let socket = null
let isUnmounted = false
let manualSocketClose = false
let audioContext = null
const highlightTimers = new Map()

const EVENT_LABELS = {
  fatigue: '疲劳驾驶',
  phone_use: '使用手机',
  no_seatbelt: '未系安全带',
  smoking: '抽烟驾驶'
}

const statusType = (status) => {
  if (status === 'running') return 'success'
  if (status === 'error') return 'danger'
  return 'info'
}

const eventTagType = (eventType) => {
  if (eventType === 'fatigue') return 'warning'
  if (eventType === 'phone_use') return 'danger'
  if (eventType === 'no_seatbelt') return 'info'
  if (eventType === 'smoking') return 'success'
  return 'info'
}

const dispositionLabel = (status) => {
  if (status === 'confirmed') return '已确认'
  if (status === 'false_alarm') return '误报'
  if (status === 'ignored') return '忽略'
  return '待处理'
}

const dispositionTagType = (status) => {
  if (status === 'confirmed') return 'success'
  if (status === 'false_alarm') return 'danger'
  if (status === 'ignored') return 'info'
  return 'warning'
}

const formatDate = (value) => {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN')
}

const stringifyMeta = (meta) => {
  if (!meta) return '-'
  try {
    return JSON.stringify(meta)
  } catch (error) {
    return String(meta)
  }
}

const prettyMeta = (meta) => {
  if (!meta) return '{}'
  try {
    return JSON.stringify(meta, null, 2)
  } catch (error) {
    return String(meta)
  }
}

const resolveMediaUrl = (rawUrl) => {
  if (!rawUrl) return ''
  if (/^https?:\/\//i.test(rawUrl)) return rawUrl
  return rawUrl.startsWith('/') ? rawUrl : `/${rawUrl}`
}

const hasMedia = (eventItem) => {
  if (!eventItem) return false
  return Boolean(eventItem.snapshot_url || eventItem.video_url)
}

const eventOffsetSeconds = computed(() => {
  const offset = Number(currentEvent.value?.extra_data?.clip_event_offset_seconds)
  return Number.isFinite(offset) ? Math.max(0, offset) : null
})

const formatDuration = (secondsValue) => {
  const seconds = Math.max(0, Number(secondsValue || 0))
  if (!Number.isFinite(seconds)) return '00:00'

  const totalSeconds = Math.floor(seconds)
  const h = Math.floor(totalSeconds / 3600)
  const m = Math.floor((totalSeconds % 3600) / 60)
  const s = totalSeconds % 60
  const pad = (value) => String(value).padStart(2, '0')
  if (h > 0) return `${pad(h)}:${pad(m)}:${pad(s)}`
  return `${pad(m)}:${pad(s)}`
}

const resetVideoState = () => {
  clipDuration.value = 0
  clipCurrentTime.value = 0
  clipPlaying.value = false
}

const handleVideoLoadedMetadata = () => {
  const video = clipVideoRef.value
  if (!video) return
  clipDuration.value = Number.isFinite(video.duration) ? Math.max(0, video.duration) : 0
  clipCurrentTime.value = Number.isFinite(video.currentTime) ? Math.max(0, video.currentTime) : 0
}

const handleVideoTimeUpdate = () => {
  const video = clipVideoRef.value
  if (!video) return
  clipCurrentTime.value = Number.isFinite(video.currentTime) ? Math.max(0, video.currentTime) : 0
}

const seekVideoTo = (nextValue) => {
  const video = clipVideoRef.value
  if (!video) return
  const target = Math.min(Math.max(0, Number(nextValue || 0)), Math.max(clipDuration.value, 0))
  video.currentTime = target
  clipCurrentTime.value = target
}

const seekVideoBy = (offsetSeconds) => {
  const video = clipVideoRef.value
  if (!video) return
  seekVideoTo((video.currentTime || 0) + Number(offsetSeconds || 0))
}

const toggleVideoPlayback = async () => {
  const video = clipVideoRef.value
  if (!video) return

  try {
    if (video.paused) {
      await video.play()
    } else {
      video.pause()
    }
  } catch (error) {
    console.debug('切换视频播放状态失败:', error)
  }
}

const streamUrl = computed(() => {
  if (!selectedDeviceId.value) return ''
  const token = authStore.token || localStorage.getItem('token') || ''
  if (!token) return ''
  const qs = new URLSearchParams({
    token,
    ts: String(streamReloadSeed.value)
  })
  return `/api/inference/stream/${selectedDeviceId.value}?${qs.toString()}`
})

const eventDisplayName = (eventType) => EVENT_LABELS[eventType] || eventType

const eventRowClassName = ({ row }) => {
  return highlightedEventIds.value.includes(row.id) ? 'event-row-highlight' : ''
}

const clearHighlightTimer = (eventId) => {
  const timer = highlightTimers.get(eventId)
  if (!timer) return
  window.clearTimeout(timer)
  highlightTimers.delete(eventId)
}

const markEventHighlighted = (eventId) => {
  if (!eventId) return
  if (!highlightedEventIds.value.includes(eventId)) {
    highlightedEventIds.value = [eventId, ...highlightedEventIds.value].slice(0, 20)
  }
  clearHighlightTimer(eventId)
  const timer = window.setTimeout(() => {
    highlightedEventIds.value = highlightedEventIds.value.filter((id) => id !== eventId)
    highlightTimers.delete(eventId)
  }, 6000)
  highlightTimers.set(eventId, timer)
}

const playAlertSound = async () => {
  if (!alertSoundEnabled.value) return
  if (typeof window === 'undefined') return

  const AudioContextConstructor = window.AudioContext || window.webkitAudioContext
  if (!AudioContextConstructor) return

  try {
    audioContext = audioContext || new AudioContextConstructor()
    if (audioContext.state === 'suspended') {
      await audioContext.resume()
    }

    const scheduleBeep = (startOffsetSeconds) => {
      const startAt = audioContext.currentTime + startOffsetSeconds
      const oscillator = audioContext.createOscillator()
      const gainNode = audioContext.createGain()
      oscillator.type = 'sine'
      oscillator.frequency.setValueAtTime(880, startAt)
      gainNode.gain.setValueAtTime(0.0001, startAt)
      gainNode.gain.exponentialRampToValueAtTime(0.08, startAt + 0.01)
      gainNode.gain.exponentialRampToValueAtTime(0.0001, startAt + 0.18)
      oscillator.connect(gainNode)
      gainNode.connect(audioContext.destination)
      oscillator.start(startAt)
      oscillator.stop(startAt + 0.2)
    }

    scheduleBeep(0)
    scheduleBeep(0.24)
  } catch (error) {
    console.debug('播放告警音失败:', error)
  }
}

const loadDevices = async () => {
  devicesLoading.value = true
  try {
    devices.value = await getDevices()
    const preferredDevice = devices.value.find((device) => {
      return device.device_type === 'usb' && String(device.source_url || '').trim() === '0'
    })
    const hasSelectedDevice = devices.value.some((device) => Number(device.id) === Number(selectedDeviceId.value))
    if (!hasSelectedDevice && devices.value.length > 0) {
      selectedDeviceId.value = (preferredDevice || devices.value[0]).id
    }
  } catch (error) {
    devices.value = []
    console.error('加载监控设备失败:', error)
    ElMessage.error('加载设备失败，请检查后端服务')
  } finally {
    devicesLoading.value = false
  }
}

const loadTaskStatus = async () => {
  if (!selectedDeviceId.value) return
  try {
    taskStatus.value = await getInferenceStatus(selectedDeviceId.value)
  } catch (error) {
    console.error('加载推理任务状态失败:', error)
  }
}

const loadRecentEvents = async () => {
  if (!selectedDeviceId.value) return
  eventsLoading.value = true
  try {
    const data = await getEvents({
      device_id: selectedDeviceId.value,
      page: 1,
      page_size: 10
    })
    recentEvents.value = data.items || []
  } catch (error) {
    recentEvents.value = []
    console.error('加载最近事件失败:', error)
  } finally {
    eventsLoading.value = false
  }
}

const refreshAll = async () => {
  try {
    await Promise.all([loadTaskStatus(), loadRecentEvents()])
  } catch (error) {
    console.error('刷新监控数据失败:', error)
  }
}

const buildWsUrl = () => {
  const token = authStore.token || localStorage.getItem('token')
  if (!token || !selectedDeviceId.value) return ''

  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const params = new URLSearchParams({
    token,
    device_id: String(selectedDeviceId.value)
  })
  return `${protocol}://${window.location.host}/ws/events?${params.toString()}`
}

const mergeTaskStatus = (payload) => {
  if (!payload || Number(payload.device_id) !== Number(selectedDeviceId.value)) return
  taskStatus.value = {
    ...taskStatus.value,
    ...payload
  }
}

const prependEvent = (eventPayload) => {
  if (!eventPayload || Number(eventPayload.device_id) !== Number(selectedDeviceId.value)) return
  recentEvents.value = [eventPayload, ...recentEvents.value].slice(0, 10)
  markEventHighlighted(eventPayload.id)
}

const appendAlertHistory = (eventPayload) => {
  if (!eventPayload || Number(eventPayload.device_id) !== Number(selectedDeviceId.value)) return
  const next = [eventPayload, ...alertHistory.value.filter((item) => item.id !== eventPayload.id)]
  alertHistory.value = next.slice(0, 20)
}

const formatQueryDateTime = (value) => {
  const date = value ? new Date(value) : new Date()
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

const goToEventsPage = (eventPayload) => {
  const deviceId = Number(eventPayload?.device_id || selectedDeviceId.value || 0)
  const eventTime = eventPayload?.created_at ? new Date(eventPayload.created_at) : new Date()
  const endTime = Number.isNaN(eventTime.getTime()) ? new Date() : eventTime
  const startTime = new Date(endTime.getTime() - 10 * 60 * 1000)

  const query = {
    start_time: formatQueryDateTime(startTime),
    end_time: formatQueryDateTime(endTime)
  }

  if (deviceId > 0) {
    query.device_id = String(deviceId)
  }
  if (eventPayload?.event_type) {
    query.event_type = eventPayload.event_type
  }
  if (eventPayload?.id) {
    query.event_id = String(eventPayload.id)
  }

  router.push({ path: '/events', query })
}

const reloadStream = () => {
  streamError.value = ''
  streamReloadSeed.value = Date.now()
}

const onStreamError = () => {
  streamError.value = '画面加载失败：请确认设备源可访问（RTSP/USB）并重试。'
}

const clearAlertHistory = () => {
  alertHistory.value = []
}

const openEventDetail = async (eventPayload) => {
  if (!eventPayload) return

  if (eventPayload.id) {
    try {
      currentEvent.value = await getEvent(eventPayload.id)
    } catch (error) {
      currentEvent.value = eventPayload
    }
  } else {
    currentEvent.value = eventPayload
  }

  resetVideoState()
  detailVisible.value = true
}

const setCurrentEventDisposition = async (status) => {
  if (!isAdmin.value || !currentEvent.value?.id) return
  dispositionSaving.value = true
  try {
    await updateEventDisposition(currentEvent.value.id, {
      status,
      note: currentEvent.value.disposition_note || ''
    })
    currentEvent.value = await getEvent(currentEvent.value.id)
    await loadRecentEvents()
    ElMessage.success('事件处置状态已更新')
  } catch (error) {
    console.error('更新事件处置状态失败:', error)
    ElMessage.error('更新事件处置状态失败')
  } finally {
    dispositionSaving.value = false
  }
}

const handleRealtimeAlert = async (eventPayload) => {
  if (!eventPayload || Number(eventPayload.device_id) !== Number(selectedDeviceId.value)) return
  latestAlertEvent.value = eventPayload
  appendAlertHistory(eventPayload)
  ElMessage.warning(`检测到${eventDisplayName(eventPayload.event_type)}风险`)
  await playAlertSound()
}

const handleSocketMessage = (rawData) => {
  let message
  try {
    message = JSON.parse(rawData)
  } catch (error) {
    return
  }

  const { type, payload } = message
  if (type === 'task_status') {
    mergeTaskStatus(payload)
    return
  }

  if (type === 'behavior_event') {
    prependEvent(payload)
    handleRealtimeAlert(payload)
    return
  }

  if (type === 'task_snapshot') {
    const tasks = payload?.tasks || []
    const currentTask = tasks.find(task => Number(task.device_id) === Number(selectedDeviceId.value))
    if (currentTask) {
      mergeTaskStatus(currentTask)
    }
    return
  }

  if (type === 'ping' && socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ type: 'pong', timestamp: Date.now() }))
  }
}

const clearReconnectTimer = () => {
  if (reconnectTimer) {
    window.clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
}

const stopHeartbeat = () => {
  if (heartbeatTimer) {
    window.clearInterval(heartbeatTimer)
    heartbeatTimer = null
  }
}

const startHeartbeat = () => {
  stopHeartbeat()
  heartbeatTimer = window.setInterval(() => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: 'ping', timestamp: Date.now() }))
    }
  }, WS_HEARTBEAT_MS)
}

const closeSocket = () => {
  clearReconnectTimer()
  stopHeartbeat()
  wsConnected.value = false

  if (socket) {
    manualSocketClose = true
    socket.close()
    socket = null
  }
}

const scheduleReconnect = () => {
  if (isUnmounted || reconnectTimer) return
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = null
    connectSocket()
  }, WS_RECONNECT_MS)
}

const connectSocket = () => {
  if (isUnmounted || !selectedDeviceId.value) return
  if (typeof window.WebSocket === 'undefined') {
    wsUnavailable.value = true
    return
  }

  wsUnavailable.value = false
  const wsUrl = buildWsUrl()
  if (!wsUrl) return

  if (socket && [WebSocket.OPEN, WebSocket.CONNECTING].includes(socket.readyState)) {
    return
  }

  const nextSocket = new WebSocket(wsUrl)
  socket = nextSocket

  nextSocket.onopen = () => {
    wsConnected.value = true
    startHeartbeat()
  }

  nextSocket.onmessage = (event) => {
    handleSocketMessage(event.data)
  }

  nextSocket.onerror = () => {
    wsConnected.value = false
  }

  nextSocket.onclose = () => {
    if (socket === nextSocket) {
      socket = null
    }
    wsConnected.value = false
    stopHeartbeat()

    if (manualSocketClose) {
      manualSocketClose = false
      return
    }
    scheduleReconnect()
  }
}

const reconnectSocket = () => {
  closeSocket()
  connectSocket()
}

const pollIfNeeded = async () => {
  if (wsConnected.value) return
  try {
    await refreshAll()
  } catch (error) {
    console.error('轮询监控数据失败:', error)
  }
}

const startTask = async () => {
  if (!selectedDeviceId.value) return
  taskChanging.value = true
  try {
    await startInference(selectedDeviceId.value)
    ElMessage.success('推理任务已启动')
    await refreshAll()
  } catch (error) {
    console.error('启动推理任务失败:', error)
    ElMessage.error('启动推理任务失败')
  } finally {
    taskChanging.value = false
  }
}

const stopTask = async () => {
  if (!selectedDeviceId.value) return
  taskChanging.value = true
  try {
    await stopInference(selectedDeviceId.value)
    ElMessage.success('推理任务已停止')
    await refreshAll()
  } catch (error) {
    console.error('停止推理任务失败:', error)
    ElMessage.error('停止推理任务失败')
  } finally {
    taskChanging.value = false
  }
}

watch(selectedDeviceId, async () => {
  try {
    latestAlertEvent.value = null
    highlightedEventIds.value = []
    streamError.value = ''
    reloadStream()
    alertHistory.value = []
    detailVisible.value = false
    currentEvent.value = null
    dispositionSaving.value = false
    resetVideoState()
    highlightTimers.forEach((timer) => window.clearTimeout(timer))
    highlightTimers.clear()
    await refreshAll()
    reconnectSocket()
  } catch (error) {
    console.error('切换监控设备失败:', error)
  }
})

watch(
  () => detailVisible.value,
  (visible) => {
    if (!visible) {
      const video = clipVideoRef.value
      if (video && !video.paused) {
        video.pause()
      }
      resetVideoState()
      dispositionSaving.value = false
    }
  }
)

onMounted(async () => {
  try {
    if (authStore.token && !authStore.user) {
      await authStore.fetchUser()
    }
    await loadDevices()
    await refreshAll()
    connectSocket()
    pollingTimer = window.setInterval(pollIfNeeded, POLL_INTERVAL_MS)
  } catch (error) {
    console.error('初始化监控页面失败:', error)
  }
})

onUnmounted(() => {
  isUnmounted = true
  closeSocket()
  if (pollingTimer) {
    window.clearInterval(pollingTimer)
  }

  highlightTimers.forEach((timer) => window.clearTimeout(timer))
  highlightTimers.clear()

  if (audioContext && typeof audioContext.close === 'function') {
    audioContext.close().catch(() => {})
    audioContext = null
  }

  const video = clipVideoRef.value
  if (video && !video.paused) {
    video.pause()
  }
  resetVideoState()
})
</script>

<style scoped>
.monitor {
  padding: 20px;
}

.monitor-card {
  border-radius: 14px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.toolbar-row {
  margin-bottom: 16px;
}

.video-panel {
  margin-bottom: 16px;
  border-radius: 10px;
}

.video-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.live-stream {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  background: #000;
  border-radius: 10px;
}

.video-placeholder {
  min-height: 220px;
  border-radius: 10px;
  border: 1px dashed #d1d5db;
  background: #f9fafb;
  color: #6b7280;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 20px;
}

.task-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.status-row {
  margin-bottom: 16px;
}

.stat-box {
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 10px;
  padding: 12px;
  min-height: 86px;
}

.label {
  color: #6b7280;
  font-size: 12px;
  margin-bottom: 8px;
}

.value {
  font-size: 20px;
  font-weight: 700;
  color: #111827;
}

.value.small {
  font-size: 12px;
  font-weight: 500;
  line-height: 1.4;
}

.error-alert {
  margin-bottom: 16px;
}

.realtime-alert {
  margin-bottom: 16px;
}

.events-panel {
  border-radius: 10px;
}

.alerts-history-panel {
  margin-top: 16px;
  border-radius: 10px;
}

.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.drawer-actions {
  margin-top: 12px;
}

.media-title {
  margin-top: 16px;
  font-weight: 600;
}

.media-empty {
  margin-top: 8px;
  color: #6b7280;
  background: #f8fafc;
  border: 1px dashed #d1d5db;
  border-radius: 8px;
  padding: 10px;
}

.media-grid {
  margin-top: 10px;
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}

.media-item {
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 10px;
  background: #f9fafb;
}

.media-item-title {
  margin-bottom: 8px;
  font-weight: 600;
}

.snapshot-image {
  width: 100%;
  max-height: 260px;
  border-radius: 8px;
}

.clip-video {
  width: 100%;
  max-height: 280px;
  border-radius: 8px;
  background: #000;
}

.timeline-panel {
  margin-top: 10px;
  padding: 10px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fff;
}

.timeline-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.timeline-meta {
  margin-top: 6px;
  display: flex;
  justify-content: space-between;
  color: #6b7280;
  font-size: 12px;
}

.json-title {
  margin-top: 16px;
  font-weight: 600;
}

.json-block {
  margin-top: 8px;
  background: #111827;
  color: #f9fafb;
  padding: 12px;
  border-radius: 8px;
  max-height: 320px;
  overflow: auto;
}

:deep(.event-row-highlight td) {
  background: #fff2f2 !important;
  animation: row-flash 1s ease-in-out 3;
}

@keyframes row-flash {
  0% {
    background: #ffe1e1;
  }
  50% {
    background: #fff8f8;
  }
  100% {
    background: #fff2f2;
  }
}
</style>
