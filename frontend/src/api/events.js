import request from './request'

export function getEvents(params) {
  return request({
    url: '/events/',
    method: 'get',
    params
  })
}

export function getEvent(id) {
  return request({
    url: `/events/${id}`,
    method: 'get'
  })
}

export function getStatistics() {
  return request({
    url: '/events/statistics/summary',
    method: 'get'
  })
}

export function getTrendStatistics(period = 'week') {
  return request({
    url: '/events/statistics/trend',
    method: 'get',
    params: { period }
  })
}

export function updateEventDisposition(id, data) {
  return request({
    url: `/events/${id}/disposition`,
    method: 'post',
    data
  })
}

export function batchUpdateEventDisposition(data) {
  return request({
    url: '/events/disposition/batch',
    method: 'post',
    data
  })
}
