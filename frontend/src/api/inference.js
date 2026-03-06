import request from './request'

export function startInference(deviceId) {
  return request({
    url: '/inference/start',
    method: 'post',
    data: { device_id: deviceId }
  })
}

export function stopInference(deviceId) {
  return request({
    url: '/inference/stop',
    method: 'post',
    data: { device_id: deviceId }
  })
}

export function getInferenceStatus(deviceId) {
  return request({
    url: `/inference/status/${deviceId}`,
    method: 'get'
  })
}

export function listInferenceTasks() {
  return request({
    url: '/inference/tasks',
    method: 'get'
  })
}
