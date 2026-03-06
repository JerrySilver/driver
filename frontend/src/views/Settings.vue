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
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { getSettings, updateSetting } from '@/api/system'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.role === 'admin')
const loading = ref(false)
const saving = ref(false)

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
</style>
