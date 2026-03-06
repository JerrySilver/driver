<template>
  <div class="settings">
    <el-card class="settings-card">
      <template #header>
        <div class="card-header">
          <span>系统设置</span>
          <div class="actions">
            <el-button :icon="Refresh" @click="loadSettings">刷新</el-button>
            <el-button
              type="primary"
              :loading="saving"
              :disabled="!isAdmin"
              @click="saveSettings"
            >
              保存设置
            </el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="!isAdmin"
        type="warning"
        :closable="false"
        show-icon
        title="当前账号无管理员权限，只可查看配置"
        class="role-alert"
      />

      <el-form label-width="220px" class="settings-form" v-loading="loading">
        <el-divider content-position="left">推理基础参数</el-divider>

        <el-form-item label="推理模式 INFERENCE_MODE">
          <el-select v-model="form.INFERENCE_MODE" :disabled="!isAdmin" style="width: 320px">
            <el-option label="自动（优先 YOLO，失败回退 mock）" value="auto" />
            <el-option label="强制 YOLO（模型缺失时报错）" value="yolo" />
            <el-option label="仅 mock 演示模式" value="mock" />
          </el-select>
        </el-form-item>

        <el-form-item label="检测置信度 DETECTION_CONFIDENCE">
          <el-slider
            v-model="form.DETECTION_CONFIDENCE"
            :min="0.1"
            :max="1"
            :step="0.01"
            :disabled="!isAdmin"
            show-input
            :show-input-controls="false"
            style="max-width: 420px"
          />
        </el-form-item>

        <el-form-item label="分类置信度 CLASSIFICATION_CONFIDENCE">
          <el-slider
            v-model="form.CLASSIFICATION_CONFIDENCE"
            :min="0.1"
            :max="1"
            :step="0.01"
            :disabled="!isAdmin"
            show-input
            :show-input-controls="false"
            style="max-width: 420px"
          />
        </el-form-item>

        <el-form-item label="事件冷却秒数 INFERENCE_EVENT_COOLDOWN_SECONDS">
          <el-input-number v-model="form.INFERENCE_EVENT_COOLDOWN_SECONDS" :min="0" :max="120" :disabled="!isAdmin" />
        </el-form-item>

        <el-form-item label="模拟事件间隔 INFERENCE_SIMULATION_INTERVAL_SECONDS">
          <el-input-number v-model="form.INFERENCE_SIMULATION_INTERVAL_SECONDS" :min="1" :max="600" :disabled="!isAdmin" />
        </el-form-item>

        <el-form-item label="抽帧间隔 INFERENCE_FRAME_SAMPLE_INTERVAL">
          <el-input-number v-model="form.INFERENCE_FRAME_SAMPLE_INTERVAL" :min="1" :max="30" :disabled="!isAdmin" />
        </el-form-item>

        <el-divider content-position="left">规则判定参数</el-divider>

        <el-form-item label="疲劳连续帧 FATIGUE_CONSECUTIVE_FRAMES">
          <el-input-number v-model="form.FATIGUE_CONSECUTIVE_FRAMES" :min="1" :max="300" :disabled="!isAdmin" />
        </el-form-item>
        <el-form-item label="手机连续帧 PHONE_USE_CONSECUTIVE_FRAMES">
          <el-input-number v-model="form.PHONE_USE_CONSECUTIVE_FRAMES" :min="1" :max="300" :disabled="!isAdmin" />
        </el-form-item>
        <el-form-item label="安全带连续帧 NO_SEATBELT_CONSECUTIVE_FRAMES">
          <el-input-number v-model="form.NO_SEATBELT_CONSECUTIVE_FRAMES" :min="1" :max="300" :disabled="!isAdmin" />
        </el-form-item>
        <el-form-item label="抽烟连续帧 SMOKING_CONSECUTIVE_FRAMES">
          <el-input-number v-model="form.SMOKING_CONSECUTIVE_FRAMES" :min="1" :max="300" :disabled="!isAdmin" />
        </el-form-item>

        <el-divider content-position="left">证据管理（手动）</el-divider>

        <el-form-item label="清理数据库证据链接">
          <el-switch
            v-model="cleanupForm.clear_db_links"
            :disabled="!isAdmin"
            active-text="清理链接"
            inactive-text="仅删文件"
          />
        </el-form-item>

        <el-form-item label="证据文件清理">
          <div class="cleanup-actions">
            <el-button :disabled="!isAdmin" :loading="cleanupLoading" @click="runMediaCleanup(true)">
              预估影响
            </el-button>
            <el-button type="danger" :disabled="!isAdmin" :loading="cleanupLoading" @click="confirmMediaCleanup">
              执行手动清理
            </el-button>
          </div>
        </el-form-item>

        <div class="cleanup-tip">
          证据文件只会在你点击“执行手动清理”时删除，不会自动清理。
        </div>
        <div v-if="cleanupResult" class="cleanup-result">
          <div>模式：{{ cleanupResult.dry_run ? '预估（未删除）' : '已执行删除' }}</div>
          <div>证据文件数：{{ cleanupResult.deleted_file_count }}</div>
          <div>证据体积：{{ formatBytes(cleanupResult.deleted_total_bytes) }}</div>
          <div>清理事件链接数：{{ cleanupResult.cleared_event_count }}</div>
        </div>

        <el-divider content-position="left">运行诊断</el-divider>

        <el-form-item label="系统自检">
          <div class="diagnostics-actions">
            <el-button :disabled="!isAdmin" :loading="diagnosticsLoading" @click="runSystemDiagnostics(false)">
              执行快速诊断
            </el-button>
            <el-button type="primary" plain :disabled="!isAdmin" :loading="diagnosticsLoading" @click="runSystemDiagnostics(true)">
              含视频源探测
            </el-button>
          </div>
        </el-form-item>

        <div class="diagnostics-tip">
          快速诊断只检查服务依赖；“含视频源探测”会逐台探测启用设备视频源，耗时更长。
        </div>
        <div v-if="diagnosticsResult" class="diagnostics-result">
          <div class="diagnostics-summary">
            <el-tag :type="diagnosticsTagType(diagnosticsResult.overall_status)">
              {{ diagnosticsStatusLabel(diagnosticsResult.overall_status) }}
            </el-tag>
            <span>生成时间：{{ formatDateTime(diagnosticsResult.generated_at) }}</span>
          </div>
          <el-table :data="diagnosticsResult.checks || []" size="small" border>
            <el-table-column prop="name" label="检查项" min-width="180">
              <template #default="{ row }">
                {{ diagnosticsCheckName(row.name) }}
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="110">
              <template #default="{ row }">
                <el-tag :type="diagnosticsTagType(row.status)">
                  {{ diagnosticsStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="detail" label="说明" min-width="260" />
          </el-table>

          <div v-if="(diagnosticsResult.device_probes || []).length > 0" class="diagnostics-device-probe">
            <div class="diagnostics-subtitle">视频源探测结果</div>
            <el-table :data="diagnosticsResult.device_probes" size="small" border>
              <el-table-column prop="id" label="设备ID" width="90" />
              <el-table-column prop="name" label="设备名称" min-width="160" />
              <el-table-column prop="probe_status" label="探测状态" width="120">
                <template #default="{ row }">
                  <el-tag :type="diagnosticsTagType(row.probe_status)">
                    {{ diagnosticsStatusLabel(row.probe_status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="probe_detail" label="探测说明" min-width="220" />
            </el-table>
          </div>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { cleanupMedia, getSettings, runDiagnostics, updateSetting } from '@/api/system'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.role === 'admin')
const loading = ref(false)
const saving = ref(false)
const cleanupLoading = ref(false)
const cleanupResult = ref(null)
const diagnosticsLoading = ref(false)
const diagnosticsResult = ref(null)

const form = reactive({
  INFERENCE_MODE: 'auto',
  DETECTION_CONFIDENCE: 0.5,
  CLASSIFICATION_CONFIDENCE: 0.7,
  INFERENCE_EVENT_COOLDOWN_SECONDS: 8,
  INFERENCE_SIMULATION_INTERVAL_SECONDS: 12,
  INFERENCE_FRAME_SAMPLE_INTERVAL: 3,
  FATIGUE_CONSECUTIVE_FRAMES: 30,
  PHONE_USE_CONSECUTIVE_FRAMES: 15,
  NO_SEATBELT_CONSECUTIVE_FRAMES: 20,
  SMOKING_CONSECUTIVE_FRAMES: 15
})

const cleanupForm = reactive({
  clear_db_links: true
})

const numericKeys = new Set([
  'DETECTION_CONFIDENCE',
  'CLASSIFICATION_CONFIDENCE',
  'INFERENCE_EVENT_COOLDOWN_SECONDS',
  'INFERENCE_SIMULATION_INTERVAL_SECONDS',
  'INFERENCE_FRAME_SAMPLE_INTERVAL',
  'FATIGUE_CONSECUTIVE_FRAMES',
  'PHONE_USE_CONSECUTIVE_FRAMES',
  'NO_SEATBELT_CONSECUTIVE_FRAMES',
  'SMOKING_CONSECUTIVE_FRAMES'
])

const parseSettingValue = (key, value) => {
  if (!numericKeys.has(key)) return value
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : form[key]
}

const loadSettings = async () => {
  loading.value = true
  try {
    const data = await getSettings()
    const settings = data.settings || {}
    Object.keys(form).forEach((key) => {
      if (Object.prototype.hasOwnProperty.call(settings, key)) {
        form[key] = parseSettingValue(key, settings[key])
      }
    })
  } catch (error) {
    console.error('加载系统设置失败:', error)
  } finally {
    loading.value = false
  }
}

const saveSettings = async () => {
  if (!isAdmin.value) return
  saving.value = true
  try {
    for (const [key, value] of Object.entries(form)) {
      await updateSetting({
        key,
        value: String(value),
        description: '通过前端系统设置页面更新'
      })
    }
    ElMessage.success('系统设置已保存')
  } catch (error) {
    console.error('保存系统设置失败:', error)
    ElMessage.error('保存系统设置失败')
  } finally {
    saving.value = false
  }
}

const formatBytes = (bytesValue) => {
  const bytes = Number(bytesValue || 0)
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'

  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let size = bytes
  let unitIndex = 0

  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex += 1
  }

  return `${size.toFixed(unitIndex === 0 ? 0 : 2)} ${units[unitIndex]}`
}

const formatDateTime = (value) => {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN')
}

const diagnosticsTagType = (status) => {
  if (status === 'ok') return 'success'
  if (status === 'degraded') return 'warning'
  return 'danger'
}

const diagnosticsStatusLabel = (status) => {
  if (status === 'ok') return '正常'
  if (status === 'degraded') return '降级'
  return '异常'
}

const diagnosticsCheckName = (name) => {
  const mapping = {
    database: '数据库连接',
    models: '模型文件',
    media_storage: '本地证据目录',
    inference_manager: '推理任务管理器',
    ws_manager: 'WebSocket 管理器',
    device_sources: '设备视频源'
  }
  return mapping[name] || name
}

const runMediaCleanup = async (dryRun) => {
  if (!isAdmin.value) return
  cleanupLoading.value = true
  try {
    const result = await cleanupMedia({
      clear_db_links: cleanupForm.clear_db_links,
      dry_run: Boolean(dryRun)
    })
    cleanupResult.value = result
    ElMessage.success(dryRun ? '预估完成（未删除文件）' : '手动清理完成')
  } catch (error) {
    console.error('执行证据清理失败:', error)
    ElMessage.error('执行证据清理失败')
  } finally {
    cleanupLoading.value = false
  }
}

const confirmMediaCleanup = async () => {
  if (!isAdmin.value) return
  try {
    await ElMessageBox.confirm(
      '将删除本地证据文件。该操作仅在当前点击时执行，不会自动触发，是否继续？',
      '确认手动清理',
      {
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    await runMediaCleanup(false)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      console.error('确认清理流程失败:', error)
    }
  }
}

const runSystemDiagnostics = async (includeDeviceProbe) => {
  if (!isAdmin.value) return
  diagnosticsLoading.value = true
  try {
    diagnosticsResult.value = await runDiagnostics({
      include_device_probe: Boolean(includeDeviceProbe),
      probe_limit: includeDeviceProbe ? 8 : 5
    })
    ElMessage.success(includeDeviceProbe ? '诊断完成（含视频源探测）' : '快速诊断完成')
  } catch (error) {
    console.error('运行系统诊断失败:', error)
    ElMessage.error('运行系统诊断失败')
  } finally {
    diagnosticsLoading.value = false
  }
}

onMounted(async () => {
  try {
    if (authStore.token && !authStore.user) {
      await authStore.fetchUser()
    }
    if (isAdmin.value) {
      await loadSettings()
    }
  } catch (error) {
    console.error('初始化系统设置页面失败:', error)
  }
})
</script>

<style scoped>
.settings {
  padding: 20px;
}

.settings-card {
  border-radius: 14px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.actions {
  display: flex;
  gap: 10px;
}

.role-alert {
  margin-bottom: 16px;
}

.settings-form {
  padding: 8px 6px;
}

.cleanup-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.cleanup-tip {
  margin: 6px 0 10px 220px;
  color: #6b7280;
  font-size: 13px;
}

.cleanup-result {
  margin-left: 220px;
  padding: 10px 12px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #f9fafb;
  color: #374151;
  line-height: 1.8;
}

.diagnostics-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.diagnostics-tip {
  margin: 6px 0 10px 220px;
  color: #6b7280;
  font-size: 13px;
}

.diagnostics-result {
  margin-left: 220px;
  margin-top: 8px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 12px;
  background: #f9fafb;
}

.diagnostics-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
  color: #374151;
  font-size: 13px;
}

.diagnostics-device-probe {
  margin-top: 10px;
}

.diagnostics-subtitle {
  margin-bottom: 8px;
  font-weight: 600;
  color: #111827;
}
</style>
