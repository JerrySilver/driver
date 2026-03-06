<template>
  <div class="dashboard">
    <!-- 顶部欢迎区 -->
    <div class="welcome-section">
      <div class="welcome-content">
        <h1 class="welcome-title">数据看板</h1>
        <p class="welcome-subtitle">实时监控驾驶安全数据</p>
      </div>
      <div class="time-info">
        <el-icon class="time-icon"><Clock /></el-icon>
        <span>{{ currentTime }}</span>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="24" class="stats-row">
      <el-col :xs="24" :sm="12" :lg="6" v-for="(stat, index) in stats" :key="index">
        <div class="stat-card" :class="`stat-${stat.type}`">
          <div class="stat-background">
            <div class="stat-circle"></div>
            <div class="stat-circle-small"></div>
          </div>
          <div class="stat-content">
            <div class="stat-icon-wrapper">
              <el-icon class="stat-icon"><component :is="stat.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">{{ stat.label }}</div>
              <div class="stat-value">
                <span class="number">{{ stat.value }}</span>
                <span class="unit">次</span>
              </div>
              <div class="stat-trend" :class="stat.trend > 0 ? 'up' : 'down'">
                <el-icon><component :is="stat.trend > 0 ? 'Top' : 'Bottom'" /></el-icon>
                <span>{{ Math.abs(stat.trend) }}%</span>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 图表区域 -->
    <el-row :gutter="24" class="charts-row">
      <el-col :xs="24" :lg="16">
        <div class="chart-card">
          <div class="card-header">
            <h3>事件趋势分析</h3>
            <el-radio-group v-model="trendPeriod" size="small">
              <el-radio-button value="today">今日</el-radio-button>
              <el-radio-button value="week">本周</el-radio-button>
              <el-radio-button value="month">本月</el-radio-button>
            </el-radio-group>
          </div>
          <div class="chart-content">
            <div v-if="trendLoading" class="chart-placeholder">
              <el-icon :size="60" color="#dcdfe6"><TrendCharts /></el-icon>
              <p>趋势数据加载中...</p>
            </div>
            <div v-else-if="trendBars.length === 0" class="chart-placeholder">
              <el-icon :size="60" color="#dcdfe6"><TrendCharts /></el-icon>
              <p>当前时段暂无事件数据</p>
            </div>
            <div v-else class="trend-wrap">
              <div class="trend-bars">
                <div class="trend-bar-item" v-for="(item, index) in trendBars" :key="index">
                  <div class="trend-bar-track">
                    <div
                      class="trend-bar-fill"
                      :style="{ height: `${item.height}%` }"
                    ></div>
                  </div>
                  <div class="trend-bar-value">{{ item.total }}</div>
                  <div class="trend-bar-label">{{ item.label }}</div>
                </div>
              </div>
              <div class="trend-meta">
                <span>峰值：{{ trendPeak }}</span>
                <span>总计：{{ trendTotal }}</span>
              </div>
            </div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :lg="8">
        <div class="chart-card pie-card">
          <div class="card-header">
            <h3>事件类型分布</h3>
          </div>
          <div class="chart-content">
            <div class="pie-stats">
              <div class="pie-item" v-for="(item, index) in pieData" :key="index">
                <div class="pie-color" :style="{ background: item.color }"></div>
                <div class="pie-info">
                  <span class="pie-label">{{ item.label }}</span>
                  <span class="pie-value">{{ item.value }}</span>
                </div>
                <div class="pie-percent">{{ item.percent }}%</div>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="24" class="preview-row">
      <el-col :xs="24">
        <div class="chart-card preview-card">
          <div class="card-header">
            <h3>实时画面预览</h3>
            <div class="preview-actions">
              <el-select
                v-model="selectedPreviewDeviceId"
                placeholder="选择预览设备"
                style="width: 240px"
                filterable
                clearable
              >
                <el-option
                  v-for="device in devices"
                  :key="device.id"
                  :label="`${device.name} (${device.device_type || '-'})`"
                  :value="device.id"
                />
              </el-select>
              <el-button link type="primary" @click="reloadPreview">重连画面</el-button>
              <el-button type="primary" plain @click="goToMonitorPage">进入实时监控页</el-button>
            </div>
          </div>

          <div class="chart-content">
            <img
              v-if="previewStreamUrl && !previewError"
              :src="previewStreamUrl"
              class="preview-stream"
              alt="实时监控画面预览"
              @error="onPreviewError"
            />
            <div v-else class="chart-placeholder preview-placeholder">
              <el-icon :size="56" color="#c4c9d4"><VideoCamera /></el-icon>
              <p>{{ previewError || previewPlaceholderText }}</p>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 今日概览 -->
    <el-row :gutter="24" class="summary-row">
      <el-col :xs="24" :md="8">
        <div class="summary-card today-card">
          <div class="summary-icon">
            <el-icon :size="50"><Calendar /></el-icon>
          </div>
          <div class="summary-content">
            <div class="summary-label">今日检测事件</div>
            <div class="summary-value">{{ statistics.today_events }}</div>
            <div class="summary-desc">实时监控中...</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="8">
        <div class="summary-card pending-card">
          <div class="summary-icon">
            <el-icon :size="50"><Warning /></el-icon>
          </div>
          <div class="summary-content">
            <div class="summary-label">待处理事件</div>
            <div class="summary-value">{{ statistics.pending_events }}</div>
            <div class="summary-desc">已处理率 {{ handledRate }}%</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :md="8">
        <div class="summary-card total-card">
          <div class="summary-icon">
            <el-icon :size="50"><DataAnalysis /></el-icon>
          </div>
          <div class="summary-content">
            <div class="summary-label">累计检测事件</div>
            <div class="summary-value">{{ statistics.total_events }}</div>
            <div class="summary-desc">误报率 {{ falseAlarmRate }}%</div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getStatistics, getTrendStatistics } from '@/api/events'
import { getDevices } from '@/api/devices'
import { Clock, Warning, Iphone, CircleClose, Smoking, Top, Bottom, TrendCharts, Calendar, DataAnalysis, VideoCamera } from '@element-plus/icons-vue'

const router = useRouter()
const authStore = useAuthStore()
const currentTime = ref('')
const trendPeriod = ref('today')
const trendLoading = ref(false)
const trendData = ref({
  labels: [],
  series: {
    total: []
  }
})

const statistics = ref({
  total_events: 0,
  fatigue_count: 0,
  phone_use_count: 0,
  no_seatbelt_count: 0,
  smoking_count: 0,
  today_events: 0,
  pending_events: 0,
  confirmed_events: 0,
  false_alarm_events: 0,
  ignored_events: 0,
  handled_events: 0
})
const devices = ref([])
const selectedPreviewDeviceId = ref(null)
const previewReloadSeed = ref(Date.now())
const previewError = ref('')

const stats = computed(() => [
  {
    type: 'fatigue',
    icon: 'Warning',
    label: '疲劳驾驶',
    value: statistics.value.fatigue_count,
    trend: -12
  },
  {
    type: 'phone',
    icon: 'Iphone',
    label: '使用手机',
    value: statistics.value.phone_use_count,
    trend: 8
  },
  {
    type: 'seatbelt',
    icon: 'CircleClose',
    label: '未系安全带',
    value: statistics.value.no_seatbelt_count,
    trend: -5
  },
  {
    type: 'smoking',
    icon: 'Smoking',
    label: '抽烟驾驶',
    value: statistics.value.smoking_count,
    trend: 3
  }
])

const pieData = computed(() => {
  const total = statistics.value.fatigue_count + statistics.value.phone_use_count + 
                statistics.value.no_seatbelt_count + statistics.value.smoking_count || 1
  
  return [
    {
      label: '疲劳驾驶',
      value: statistics.value.fatigue_count,
      percent: Math.round((statistics.value.fatigue_count / total) * 100),
      color: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)'
    },
    {
      label: '使用手机',
      value: statistics.value.phone_use_count,
      percent: Math.round((statistics.value.phone_use_count / total) * 100),
      color: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)'
    },
    {
      label: '未系安全带',
      value: statistics.value.no_seatbelt_count,
      percent: Math.round((statistics.value.no_seatbelt_count / total) * 100),
      color: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)'
    },
    {
      label: '抽烟驾驶',
      value: statistics.value.smoking_count,
      percent: Math.round((statistics.value.smoking_count / total) * 100),
      color: 'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)'
    }
  ]
})

const previewPlaceholderText = computed(() => {
  if (devices.value.length === 0) {
    return '暂无可用设备，请先在设备管理中创建视频源设备。'
  }
  if (!selectedPreviewDeviceId.value) {
    return '请选择设备后预览画面。'
  }
  return '画面加载中...'
})

const previewStreamUrl = computed(() => {
  if (!selectedPreviewDeviceId.value) return ''
  const token = authStore.token || localStorage.getItem('token') || ''
  if (!token) return ''
  const qs = new URLSearchParams({
    token,
    ts: String(previewReloadSeed.value)
  })
  return `/api/inference/stream/${selectedPreviewDeviceId.value}?${qs.toString()}`
})

const trendTotals = computed(() => trendData.value.series?.total || [])

const trendPeak = computed(() => {
  const peak = Math.max(...trendTotals.value, 0)
  return peak
})

const trendTotal = computed(() => trendTotals.value.reduce((sum, value) => sum + value, 0))

const trendBars = computed(() => {
  const labels = trendData.value.labels || []
  const totals = trendTotals.value
  const max = trendPeak.value || 1

  return labels.map((label, index) => {
    const total = totals[index] || 0
    const height = total === 0 ? 0 : Math.max(8, Math.round((total / max) * 100))
    return { label, total, height }
  })
})

const handledRate = computed(() => {
  const total = Number(statistics.value.total_events || 0)
  if (total <= 0) return 0
  const handled = Number(statistics.value.handled_events || 0)
  return Math.round((handled / total) * 100)
})

const falseAlarmRate = computed(() => {
  const total = Number(statistics.value.total_events || 0)
  if (total <= 0) return 0
  const falseAlarm = Number(statistics.value.false_alarm_events || 0)
  return Math.round((falseAlarm / total) * 100)
})

const updateTime = () => {
  const now = new Date()
  currentTime.value = now.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

const loadStatistics = async () => {
  try {
    const data = await getStatistics()
    statistics.value = data
  } catch (error) {
    console.error('加载统计数据失败:', error)
  }
}

const loadTrendStatistics = async () => {
  trendLoading.value = true
  try {
    const data = await getTrendStatistics(trendPeriod.value)
    trendData.value = data
  } finally {
    trendLoading.value = false
  }
}

const loadDevices = async () => {
  try {
    devices.value = await getDevices()
    const preferredDevice = devices.value.find((device) => {
      return device.device_type === 'usb' && String(device.source_url || '').trim() === '0'
    })
    const hasSelectedDevice = devices.value.some((device) => Number(device.id) === Number(selectedPreviewDeviceId.value))
    if (!hasSelectedDevice && devices.value.length > 0) {
      selectedPreviewDeviceId.value = (preferredDevice || devices.value[0]).id
    }
  } catch (error) {
    console.error('加载设备失败:', error)
  }
}

const reloadPreview = () => {
  previewError.value = ''
  previewReloadSeed.value = Date.now()
}

const onPreviewError = () => {
  previewError.value = '画面加载失败：请确认设备视频源可访问（RTSP/USB）。'
}

const goToMonitorPage = () => {
  router.push('/monitor')
}

watch(trendPeriod, () => {
  loadTrendStatistics()
})

watch(selectedPreviewDeviceId, () => {
  previewError.value = ''
  previewReloadSeed.value = Date.now()
})

let timeTimer = null
let statisticsTimer = null

onMounted(() => {
  loadStatistics()
  loadTrendStatistics()
  loadDevices()
  updateTime()
  timeTimer = setInterval(updateTime, 1000)
  statisticsTimer = setInterval(() => {
    loadStatistics()
    loadTrendStatistics()
  }, 30000)
})

onUnmounted(() => {
  if (timeTimer) clearInterval(timeTimer)
  if (statisticsTimer) clearInterval(statisticsTimer)
})
</script>

<style scoped>
.dashboard {
  min-height: 100%;
}

/* 欢迎区 */
.welcome-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 30px;
  padding: 30px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 20px;
  color: white;
  box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);
}

.welcome-title {
  font-size: 32px;
  font-weight: 700;
  margin: 0 0 8px 0;
}

.welcome-subtitle {
  font-size: 16px;
  margin: 0;
  opacity: 0.9;
}

.time-info {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 18px;
  background: rgba(255, 255, 255, 0.2);
  padding: 12px 24px;
  border-radius: 12px;
  backdrop-filter: blur(10px);
}

.time-icon {
  font-size: 24px;
}

/* 统计卡片 */
.stats-row {
  margin-bottom: 24px;
}

.stat-card {
  position: relative;
  padding: 30px;
  border-radius: 20px;
  overflow: hidden;
  transition: all 0.3s ease;
  cursor: pointer;
  height: 180px;
}

.stat-card:hover {
  transform: translateY(-8px);
  box-shadow: 0 15px 40px rgba(0, 0, 0, 0.15);
}

.stat-background {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  overflow: hidden;
}

.stat-circle {
  position: absolute;
  width: 200px;
  height: 200px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  top: -50px;
  right: -50px;
}

.stat-circle-small {
  position: absolute;
  width: 100px;
  height: 100px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.05);
  bottom: -20px;
  left: -20px;
}

.stat-content {
  position: relative;
  display: flex;
  align-items: center;
  gap: 20px;
  color: white;
}

.stat-icon-wrapper {
  width: 70px;
  height: 70px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  backdrop-filter: blur(10px);
}

.stat-icon {
  font-size: 36px;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 14px;
  opacity: 0.9;
  margin-bottom: 8px;
}

.stat-value {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin-bottom: 8px;
}

.stat-value .number {
  font-size: 36px;
  font-weight: 700;
  line-height: 1;
}

.stat-value .unit {
  font-size: 14px;
  opacity: 0.8;
}

.stat-trend {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
}

.stat-trend.up {
  background: rgba(67, 233, 123, 0.2);
  color: #43e97b;
}

.stat-trend.down {
  background: rgba(245, 87, 108, 0.2);
  color: #f5576c;
}

.stat-fatigue {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.stat-phone {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.stat-seatbelt {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
}

.stat-smoking {
  background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
}

/* 图表卡片 */
.charts-row {
  margin-bottom: 24px;
}

.preview-row {
  margin-bottom: 24px;
}

.chart-card {
  background: white;
  border-radius: 20px;
  padding: 30px;
  box-shadow: 0 2px 20px rgba(0, 0, 0, 0.05);
  height: 400px;
  display: flex;
  flex-direction: column;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 30px;
}

.card-header h3 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: #2c3e50;
}

.chart-content {
  flex: 1;
  min-height: 0;
}

.preview-card {
  height: 460px;
}

.preview-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.preview-stream {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 14px;
  background: #000;
}

.preview-placeholder {
  border: 1px dashed #dbe2ec;
  border-radius: 14px;
  background: #f8fafc;
}

.chart-placeholder {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #909399;
}

.chart-placeholder p {
  margin-top: 20px;
  font-size: 14px;
}

.trend-wrap {
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.trend-bars {
  height: calc(100% - 36px);
  display: flex;
  align-items: flex-end;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 10px;
}

.trend-bar-item {
  width: 34px;
  min-width: 34px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.trend-bar-track {
  width: 100%;
  height: 180px;
  border-radius: 8px;
  background: #eef2ff;
  display: flex;
  align-items: flex-end;
  overflow: hidden;
}

.trend-bar-fill {
  width: 100%;
  background: linear-gradient(180deg, #5b8ff9 0%, #7f56d9 100%);
  border-radius: 8px;
  transition: height 0.3s ease;
}

.trend-bar-value {
  font-size: 12px;
  color: #4b5563;
  font-weight: 600;
}

.trend-bar-label {
  font-size: 11px;
  color: #6b7280;
  white-space: nowrap;
}

.trend-meta {
  display: flex;
  justify-content: space-between;
  color: #6b7280;
  font-size: 12px;
  margin-top: 6px;
}

/* 饼图统计 */
.pie-stats {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  justify-content: flex-start;
  overflow-y: auto;
  padding-right: 4px;
}

.pie-item {
  display: flex;
  align-items: center;
  gap: 15px;
  padding: 12px;
  border-radius: 12px;
  background: #f8f9fa;
  transition: all 0.3s ease;
}

.pie-item:hover {
  background: #e9ecef;
  transform: translateX(5px);
}

.pie-color {
  width: 12px;
  height: 40px;
  border-radius: 6px;
}

.pie-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.pie-label {
  font-size: 14px;
  color: #606266;
}

.pie-value {
  font-size: 20px;
  font-weight: 600;
  color: #2c3e50;
}

.pie-percent {
  font-size: 24px;
  font-weight: 700;
  color: #667eea;
}

/* 概览卡片 */
.summary-row {
  margin-bottom: 24px;
}

.summary-card {
  display: flex;
  align-items: center;
  gap: 30px;
  padding: 40px;
  border-radius: 20px;
  color: white;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
}

.summary-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 15px 40px rgba(0, 0, 0, 0.15);
}

.today-card {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.total-card {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.pending-card {
  background: linear-gradient(135deg, #ffb347 0%, #ffcc33 100%);
}

.summary-icon {
  width: 100px;
  height: 100px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  backdrop-filter: blur(10px);
}

.summary-content {
  flex: 1;
}

.summary-label {
  font-size: 16px;
  opacity: 0.9;
  margin-bottom: 10px;
}

.summary-value {
  font-size: 48px;
  font-weight: 700;
  margin-bottom: 10px;
}

.summary-desc {
  font-size: 14px;
  opacity: 0.8;
}

/* 响应式 */
@media (max-width: 768px) {
  .welcome-section {
    flex-direction: column;
    gap: 20px;
    text-align: center;
  }
  
  .stat-card {
    height: auto;
  }
  
  .chart-card {
    height: 300px;
  }

  .preview-card {
    height: 320px;
  }

  .preview-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
  }
  
  .summary-card {
    flex-direction: column;
    text-align: center;
  }
}
</style>
