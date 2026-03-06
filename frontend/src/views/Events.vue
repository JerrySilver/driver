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

      <el-table :data="events" v-loading="loading" stripe>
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
        <el-table-column label="元数据" min-width="280">
          <template #default="{ row }">
            <el-text truncated>
              {{ stringifyMeta(row.extra_data) }}
            </el-text>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">详情</el-button>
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
      </el-descriptions>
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
          <video class="clip-video" controls preload="metadata" :src="resolveMediaUrl(currentEvent.video_url)" />
        </div>
      </div>
      <div class="json-title">extra_data</div>
      <pre class="json-block">{{ prettyMeta(currentEvent?.extra_data) }}</pre>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { getDevices } from '@/api/devices'
import { getEvent, getEvents } from '@/api/events'

const route = useRoute()

const ALLOWED_EVENT_TYPES = new Set(['fatigue', 'phone_use', 'no_seatbelt', 'smoking'])

const loading = ref(false)
const devices = ref([])
const events = ref([])

const filters = reactive({
  device_id: null,
  event_type: '',
  time_range: []
})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

const detailVisible = ref(false)
const currentEvent = ref(null)

const eventTagType = (eventType) => {
  if (eventType === 'fatigue') return 'warning'
  if (eventType === 'phone_use') return 'danger'
  if (eventType === 'no_seatbelt') return 'info'
  if (eventType === 'smoking') return 'success'
  return 'info'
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

  const startTime = normalizeDateTime(route.query.start_time)
  const endTime = normalizeDateTime(route.query.end_time)
  filters.time_range = startTime && endTime ? [startTime, endTime] : []
}

const openDetailFromRouteIfNeeded = async () => {
  const eventId = parsePositiveInt(route.query.event_id)
  if (!eventId) return

  try {
    currentEvent.value = await getEvent(eventId)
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
  } catch (error) {
    events.value = []
    pagination.total = 0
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
  filters.time_range = []
  pagination.page = 1
  await loadEvents()
}

const showDetail = async (row) => {
  try {
    currentEvent.value = await getEvent(row.id)
    detailVisible.value = true
  } catch (error) {
    console.error('加载事件详情失败:', error)
    ElMessage.error('加载事件详情失败')
  }
}

onMounted(async () => {
  try {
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

.pagination-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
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
