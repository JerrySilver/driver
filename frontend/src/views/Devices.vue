<template>
  <div class="devices">
    <el-card class="devices-card">
      <template #header>
        <div class="card-header">
          <span>设备管理</span>
          <div class="actions">
            <el-button :icon="Refresh" @click="loadDevices">刷新</el-button>
            <el-button
              v-if="isAdmin"
              type="primary"
              :icon="Plus"
              @click="openCreateDialog"
            >
              新建设备
            </el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="!isAdmin"
        title="当前账号为非管理员，只能查看设备信息"
        type="warning"
        :closable="false"
        show-icon
        class="role-alert"
      />

      <el-table :data="devices" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="name" label="设备名称" min-width="160" />
        <el-table-column prop="device_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.device_type === 'rtsp' ? 'success' : 'info'">
              {{ row.device_type || '-' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="source_url" label="视频源" min-width="260" show-overflow-tooltip />
        <el-table-column prop="location" label="位置" min-width="140" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">
              {{ row.status || 'offline' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="启用" width="100" align="center">
          <template #default="{ row }">
            <el-switch
              v-if="isAdmin"
              v-model="row.is_active"
              :active-value="1"
              :inactive-value="0"
              @change="toggleActive(row)"
            />
            <el-tag v-else :type="row.is_active ? 'success' : 'info'">
              {{ row.is_active ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="isAdmin" label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEditDialog(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑设备' : '新建设备'"
      width="560px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="设备名称" prop="name">
          <el-input v-model="form.name" placeholder="如：主驾驶摄像头-01" />
        </el-form-item>
        <el-form-item label="设备类型" prop="device_type">
          <el-select v-model="form.device_type" style="width: 100%">
            <el-option label="RTSP" value="rtsp" />
            <el-option label="USB" value="usb" />
          </el-select>
        </el-form-item>
        <el-form-item label="视频源" prop="source_url">
          <el-input v-model="form.source_url" placeholder="RTSP URL 或 USB 设备路径" />
        </el-form-item>
        <el-form-item label="位置">
          <el-input v-model="form.location" placeholder="可选" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="可选" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { createDevice, deleteDevice, getDevices, updateDevice } from '@/api/devices'

const authStore = useAuthStore()
const isAdmin = computed(() => authStore.user?.role === 'admin')

const loading = ref(false)
const submitting = ref(false)
const devices = ref([])

const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref(null)
const formRef = ref(null)

const form = reactive({
  name: '',
  device_type: 'rtsp',
  source_url: '',
  location: '',
  description: ''
})

const rules = {
  name: [{ required: true, message: '请输入设备名称', trigger: 'blur' }],
  device_type: [{ required: true, message: '请选择设备类型', trigger: 'change' }],
  source_url: [{ required: true, message: '请输入视频源', trigger: 'blur' }]
}

const statusTagType = (status) => {
  if (status === 'online') return 'success'
  if (status === 'error') return 'danger'
  return 'info'
}

const resetForm = () => {
  form.name = ''
  form.device_type = 'rtsp'
  form.source_url = ''
  form.location = ''
  form.description = ''
  editingId.value = null
}

const loadDevices = async () => {
  loading.value = true
  try {
    devices.value = await getDevices()
  } catch (error) {
    devices.value = []
    console.error('加载设备失败:', error)
    ElMessage.error('加载设备失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

const openCreateDialog = () => {
  isEdit.value = false
  resetForm()
  dialogVisible.value = true
}

const openEditDialog = (row) => {
  isEdit.value = true
  editingId.value = row.id
  form.name = row.name
  form.device_type = row.device_type || 'rtsp'
  form.source_url = row.source_url || ''
  form.location = row.location || ''
  form.description = row.description || ''
  dialogVisible.value = true
}

const submitForm = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return

    submitting.value = true
    try {
      const payload = {
        name: form.name,
        device_type: form.device_type,
        source_url: form.source_url,
        location: form.location,
        description: form.description
      }

      if (isEdit.value && editingId.value) {
        await updateDevice(editingId.value, payload)
        ElMessage.success('设备已更新')
      } else {
        await createDevice(payload)
        ElMessage.success('设备已创建')
      }

      dialogVisible.value = false
      await loadDevices()
    } catch (error) {
      console.error('保存设备失败:', error)
      ElMessage.error('保存设备失败')
    } finally {
      submitting.value = false
    }
  })
}

const toggleActive = async (row) => {
  try {
    await updateDevice(row.id, { is_active: row.is_active })
    ElMessage.success('启用状态已更新')
  } catch (error) {
    row.is_active = row.is_active ? 0 : 1
    console.error('更新启用状态失败:', error)
  }
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确定删除设备「${row.name}」吗？`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await deleteDevice(row.id)
    ElMessage.success('设备已删除')
    await loadDevices()
  } catch (error) {
    // 用户取消删除不提示报错
    if (error === 'cancel' || error === 'close') return
    console.error('删除设备失败:', error)
    ElMessage.error('删除设备失败')
  }
}

onMounted(async () => {
  try {
    if (authStore.token && !authStore.user) {
      await authStore.fetchUser()
    }
    await loadDevices()
  } catch (error) {
    console.error('初始化设备页面失败:', error)
  }
})
</script>

<style scoped>
.devices {
  padding: 20px;
}

.devices-card {
  border-radius: 14px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.actions {
  display: flex;
  gap: 10px;
}

.role-alert {
  margin-bottom: 16px;
}
</style>
