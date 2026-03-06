import request from './request'

export function getSettings() {
  return request({
    url: '/system/settings',
    method: 'get'
  })
}

export function getSetting(key) {
  return request({
    url: `/system/settings/${key}`,
    method: 'get'
  })
}

export function updateSetting(data) {
  return request({
    url: '/system/settings',
    method: 'post',
    data
  })
}
