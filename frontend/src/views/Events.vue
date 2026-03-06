<template>
  <div class="events">
    <el-card class="events-card">
      <template #header>
        <div class="card-header">
          <span>历史事件</span>
          <el-button :icon="Refresh" @click="loadEvents">刷新</el-button>
        </div>
      </template>

      <el-form :model="filters" inline class="filter-form">
        <el-form-item label="设备">
          <el-select
            v-model="filters.device_id"
            clearable
            filterable
            placeholder="全部设备"
            style="width: 180px"
          >
            <el-option v-for="d in devices" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="事件类型">
          <el-select v-model="filters.event_type" clearable placeholder="全部类型" style="width: 160px">
            <el-option label="fatigue" value="fatigue" />
            <el-option label="phone_use" value="phone_use" />
            <el-option label="no_seatbelt" value="no_seatbelt" />
            <el-option label="smoking" value="smoking" />
          </el-select>
        </el-form-item>
        <el-form-item label="处置状态">
          <el-select v-model="filters.disposition_status" clearable placeholder="全部状态" style="width: 160px">
            <el-option label="待处理" value="pending" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="误报" value="false_alarm" />
            <el-option label="忽略" value="ignored" />
          </el-select>
        </el-form-item>
        <el-form-item label="证据">
          <el-select v-model="filters.has_media" placeholder="全部" style="width: 140px">
            <el-option label="全部" value="" />
            <el-option label="仅有证据" value="true" />
            <el-option label="仅无证据" value="false" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="filters.time_range"
            type="datetimerange"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            value-format="YYYY-MM-DDTHH:mm:ss"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <div class="batch-toolbar">
        <el-space wrap>
          <el-tag>已选 {{ selectedEventIds.length }} 条</el-tag>
          <el-button
            type="primary"
            plain
            :disabled="!isAdmin || selectedEventIds.length === 0"
            @click="openBatchDisposition('confirmed')"
          >
            批量标记已确认
          </el-button>
          <el-button
            type="warning"
            plain
            :disabled="!isAdmin || selectedEventIds.length === 0"
            @click="openBatchDisposition('false_alarm')"
          >
            批量标记误报
          </el-button>
          <el-button
            plain
            :disabled="!isAdmin || selectedEventIds.length === 0"
            @click="openBatchDisposition('ignored')"
          >
            批量标记忽略
          </el-button>
          <el-button
            plain
            :disabled="!isAdmin || selectedEventIds.length === 0"
            @click="openBatchDisposition('pending')"
          >
            批量恢复待处理
          </el-button>
        </el-space>
      </div>

      <el-table :data="events" v-loading="loading" stripe @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="45" />
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="device_id" label="设备ID" width="90" />
        <el-table-column prop="event_type" label="事件类型" width="130">
          <template #default="{ row }">
            <el-tag :type="eventTagType(row.event_type)">
              {{ row.event_type }}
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
        <el-table-column label="处置状态" width="120">
          <template #default="{ row }">
            <el-tag :type="dispositionTagType(row.disposition_status)">
              {{ dispositionLabel(row.disposition_status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="证据" width="170">
          <template #default="{ row }">
            <el-space wrap>
              <el-tag v-if="row.snapshot_url" type="success" size="small">截图</el-tag>
              <el-tag v-if="row.video_url" type="warning" size="small">片段</el-tag>
              <el-tag v-if="!hasMedia(row)" type="info" size="small">无</el-tag>
            </el-space>
          </template>
        </el-table-column>
        <el-table-column label="元数据" min-width="280">
          <template #default="{ row }">
            <el-text truncated>
              {{ stringifyMeta(row.extra_data) }}
            </el-text>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">详情</el-button>
            <el-button v-if="row.video_url" link type="warning" @click="showDetail(row)">回放</el-button>
            <el-button v-if="isAdmin" link type="success" @click="openSingleDisposition(row)">处置</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadEvents"
          @current-change="loadEvents"
        />
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" title="事件详情" size="40%">
      <el-descriptions :column="1" border>
        <el-descriptions-item label="ID">{{ currentEvent?.id }}</el-descriptions-item>
        <el-descriptions-item label="设备ID">{{ currentEvent?.device_id }}</el-descriptions-item>
        <el-descriptions-item label="事件类型">{{ currentEvent?.event_type }}</el-descriptions-item>
        <el-descriptions-item label="置信度">
          {{ Number(currentEvent?.confidence || 0).toFixed(2) }}
        </el-descriptions-item>
        <el-descriptions-item label="时间">{{ formatDate(currentEvent?.created_at) }}</el-descriptions-item>
        <el-descriptions-item label="处置状态">
          <el-tag :type="dispositionTagType(currentEvent?.disposition_status)">
            {{ dispositionLabel(currentEvent?.disposition_status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="处置时间">
          {{ formatDate(currentEvent?.disposition_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="处置备注">
          {{ currentEvent?.disposition_note || '-' }}
        </el-descriptions-item>
      </el-descriptions>
      <div v-if="isAdmin" class="drawer-actions">
        <el-button size="small" type="success" @click="openSingleDisposition(currentEvent)">处置当前事件</el-button>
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

    <el-dialog v-model="dispositionDialogVisible" :title="dispositionDialogTitle" width="500px">
      <el-form label-width="100px">
        <el-form-item label="目标状态">
          <el-select v-model="dispositionForm.status" style="width: 220px">
            <el-option label="待处理" value="pending" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="误报" value="false_alarm" />
            <el-option label="忽略" value="ignored" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input
            v-model="dispositionForm.note"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
            placeholder="可选，记录处置说明"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dispositionDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="dispositionSaving" @click="submitDisposition">
          确认
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { getDevices } from '@/api/devices'
import { batchUpdateEventDisposition, getEvent, getEvents, updateEventDisposition } from '@/api/events'

const route = useRoute()
const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.role === 'admin')

const ALLOWED_EVENT_TYPES = new Set(['fatigue', 'phone_use', 'no_seatbelt', 'smoking'])
const ALLOWED_DISPOSITION_STATUSES = new Set(['pending', 'confirmed', 'false_alarm', 'ignored'])

const loading = ref(false)
const devices = ref([])
const events = ref([])

const filters = reactive({
  device_id: null,
  event_type: '',
  disposition_status: '',
  has_media: '',
  time_range: []
})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

const detailVisible = ref(false)
const currentEvent = ref(null)
const clipVideoRef = ref(null)
const clipDuration = ref(0)
const clipCurrentTime = ref(0)
const clipPlaying = ref(false)
const selectedEventIds = ref([])

const dispositionDialogVisible = ref(false)
const dispositionDialogMode = ref('single')
const dispositionDialogTitle = ref('事件处置')
const dispositionSaving = ref(false)
const dispositionTargetId = ref(null)
const dispositionForm = reactive({
  status: 'confirmed',
  note: ''
})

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

const parsePositiveInt = (value) => {
  const strValue = Array.isArray(value) ? value[0] : value
  const parsed = Number.parseInt(strValue, 10)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null
}

const normalizeDateTime = (value) => {
  const strValue = Array.isArray(value) ? value[0] : value
  if (!strValue) return ''
  const date = new Date(strValue)
  if (Number.isNaN(date.getTime())) return ''

  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

const applyRouteQueryFilters = () => {
  const deviceId = parsePositiveInt(route.query.device_id)
  filters.device_id = deviceId

  const eventTypeRaw = Array.isArray(route.query.event_type) ? route.query.event_type[0] : route.query.event_type
  filters.event_type = ALLOWED_EVENT_TYPES.has(eventTypeRaw) ? eventTypeRaw : ''

  const dispositionStatusRaw = Array.isArray(route.query.disposition_status)
    ? route.query.disposition_status[0]
    : route.query.disposition_status
  filters.disposition_status = ALLOWED_DISPOSITION_STATUSES.has(dispositionStatusRaw)
    ? dispositionStatusRaw
    : ''

  const hasMediaRaw = Array.isArray(route.query.has_media) ? route.query.has_media[0] : route.query.has_media
  if (hasMediaRaw === 'true' || hasMediaRaw === '1') {
    filters.has_media = 'true'
  } else if (hasMediaRaw === 'false' || hasMediaRaw === '0') {
    filters.has_media = 'false'
  } else {
    filters.has_media = ''
  }

  const startTime = normalizeDateTime(route.query.start_time)
  const endTime = normalizeDateTime(route.query.end_time)
  filters.time_range = startTime && endTime ? [startTime, endTime] : []
}

const openDetailFromRouteIfNeeded = async () => {
  const eventId = parsePositiveInt(route.query.event_id)
  if (!eventId) return

  try {
    currentEvent.value = await getEvent(eventId)
    resetVideoState()
    detailVisible.value = true
  } catch (error) {
    console.error('根据路由参数加载事件详情失败:', error)
  }
}

const buildQuery = () => {
  const query = {
    page: pagination.page,
    page_size: pagination.page_size
  }

  if (filters.device_id) query.device_id = filters.device_id
  if (filters.event_type) query.event_type = filters.event_type
  if (filters.disposition_status) query.disposition_status = filters.disposition_status
  if (filters.has_media === 'true') query.has_media = true
  if (filters.has_media === 'false') query.has_media = false
  if (filters.time_range?.length === 2) {
    query.start_time = filters.time_range[0]
    query.end_time = filters.time_range[1]
  }

  return query
}

const loadDevices = async () => {
  try {
    devices.value = await getDevices()
  } catch (error) {
    devices.value = []
    console.error('加载设备列表失败:', error)
    ElMessage.error('加载设备列表失败，请检查后端服务')
  }
}

const loadEvents = async () => {
  loading.value = true
  try {
    const data = await getEvents(buildQuery())
    events.value = data.items || []
    pagination.total = data.total || 0
    selectedEventIds.value = []
  } catch (error) {
    events.value = []
    pagination.total = 0
    selectedEventIds.value = []
    console.error('加载事件列表失败:', error)
    ElMessage.error('加载事件列表失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const handleSearch = async () => {
  pagination.page = 1
  await loadEvents()
}

const resetFilters = async () => {
  filters.device_id = null
  filters.event_type = ''
  filters.disposition_status = ''
  filters.has_media = ''
  filters.time_range = []
  pagination.page = 1
  await loadEvents()
}

const showDetail = async (row) => {
  try {
    currentEvent.value = await getEvent(row.id)
    resetVideoState()
    detailVisible.value = true
  } catch (error) {
    console.error('加载事件详情失败:', error)
    ElMessage.error('加载事件详情失败')
  }
}

const handleSelectionChange = (rows) => {
  selectedEventIds.value = (rows || []).map((row) => Number(row.id)).filter((id) => Number.isFinite(id) && id > 0)
}

const resetDispositionForm = () => {
  dispositionForm.status = 'confirmed'
  dispositionForm.note = ''
}

const openSingleDisposition = (eventItem) => {
  if (!isAdmin.value || !eventItem?.id) return
  dispositionDialogMode.value = 'single'
  dispositionTargetId.value = eventItem.id
  dispositionForm.status = ALLOWED_DISPOSITION_STATUSES.has(eventItem.disposition_status)
    ? eventItem.disposition_status
    : 'confirmed'
  dispositionForm.note = eventItem.disposition_note || ''
  dispositionDialogTitle.value = `处置事件 #${eventItem.id}`
  dispositionDialogVisible.value = true
}

const openBatchDisposition = (status) => {
  if (!isAdmin.value || selectedEventIds.value.length === 0) return
  dispositionDialogMode.value = 'batch'
  dispositionTargetId.value = null
  dispositionForm.status = ALLOWED_DISPOSITION_STATUSES.has(status) ? status : 'confirmed'
  dispositionForm.note = ''
  dispositionDialogTitle.value = `批量处置（${selectedEventIds.value.length} 条）`
  dispositionDialogVisible.value = true
}

const submitDisposition = async () => {
  if (!isAdmin.value) return
  if (!ALLOWED_DISPOSITION_STATUSES.has(dispositionForm.status)) {
    ElMessage.error('请选择有效处置状态')
    return
  }

  dispositionSaving.value = true
  try {
    if (dispositionDialogMode.value === 'single') {
      if (!dispositionTargetId.value) return
      await updateEventDisposition(dispositionTargetId.value, {
        status: dispositionForm.status,
        note: dispositionForm.note || ''
      })
      if (currentEvent.value?.id === dispositionTargetId.value) {
        currentEvent.value = await getEvent(dispositionTargetId.value)
      }
    } else {
      await batchUpdateEventDisposition({
        event_ids: selectedEventIds.value,
        status: dispositionForm.status,
        note: dispositionForm.note || ''
      })
      if (currentEvent.value?.id && selectedEventIds.value.includes(Number(currentEvent.value.id))) {
        currentEvent.value = await getEvent(currentEvent.value.id)
      }
    }

    ElMessage.success('处置状态更新成功')
    dispositionDialogVisible.value = false
    resetDispositionForm()
    await loadEvents()
  } catch (error) {
    console.error('更新处置状态失败:', error)
    ElMessage.error('更新处置状态失败')
  } finally {
    dispositionSaving.value = false
  }
}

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

onMounted(async () => {
  try {
    if (authStore.token && !authStore.user) {
      await authStore.fetchUser()
    }
    await loadDevices()
    applyRouteQueryFilters()
    await loadEvents()
    await openDetailFromRouteIfNeeded()
  } catch (error) {
    console.error('初始化历史事件页面失败:', error)
  }
})

watch(
  () => route.query,
  async () => {
    try {
      applyRouteQueryFilters()
      pagination.page = 1
      await loadEvents()
      await openDetailFromRouteIfNeeded()
    } catch (error) {
      console.error('路由筛选同步失败:', error)
    }
  }
)

watch(
  () => detailVisible.value,
  (visible) => {
    if (!visible) {
      const video = clipVideoRef.value
      if (video && !video.paused) {
        video.pause()
      }
      resetVideoState()
    }
  }
)

watch(
  () => dispositionDialogVisible.value,
  (visible) => {
    if (!visible) {
      dispositionSaving.value = false
      resetDispositionForm()
    }
  }
)
</script>

<style scoped>
.events {
  padding: 20px;
}

.events-card {
  border-radius: 14px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.filter-form {
  margin-bottom: 16px;
}

.batch-toolbar {
  margin-bottom: 12px;
}

.pagination-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

.drawer-actions {
  margin-top: 12px;
}

.json-title {
  margin-top: 16px;
  font-weight: 600;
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

.json-block {
  margin-top: 8px;
  background: #111827;
  color: #f9fafb;
  padding: 12px;
  border-radius: 8px;
  max-height: 320px;
  overflow: auto;
}
</style>
