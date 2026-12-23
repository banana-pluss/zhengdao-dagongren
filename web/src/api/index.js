// API 封装：自动携带 token，统一错误处理
const TOKEN_KEY = 'zdao_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(t) {
  localStorage.setItem(TOKEN_KEY, t)
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

async function request(path, options = {}) {
  const token = getToken()
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) }
  if (token) headers.Authorization = `Bearer ${token}`
  let url = `/api${path}`
  if (options.params) {
    const qs = new URLSearchParams(options.params).toString()
    if (qs) url += `?${qs}`
  }
  const res = await fetch(url, {
    ...options,
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = new Error(data.detail || '请求失败')
    err.status = res.status
    throw err
  }
  return data
}

export const api = {
  register: (username, password, nickname) => request('/register', { method: 'POST', body: { username, password, nickname } }),
  login: (username, password) => request('/login', { method: 'POST', body: { username, password } }),
  me: () => request('/me'),
  setGender: (gender) => request('/gender', { method: 'POST', body: { gender } }),
  reroll: () => request('/reroll', { method: 'POST' }),

  signin: () => request('/signin', { method: 'POST' }),
  zones: () => request('/zones'),
  energyPill: () => request('/energy/pill', { method: 'POST' }),

  certs: () => request('/certs'),
  exam: (code) => request(`/exam/${code}`, { method: 'POST' }),
  changeJob: (code) => request(`/change-job/${code}`, { method: 'POST' }),

  battle: (zoneCode, difficulty) => request('/battle', { method: 'POST', params: { zone_code: zoneCode || undefined, difficulty: difficulty || 'normal' } }),
  battles: () => request('/battles'),
  pvp: () => request('/pvp', { method: 'POST' }),

  equipment: () => request('/equipment'),
  forge: (id) => request('/forge', { method: 'POST', body: { equipment_id: id } }),
  equip: (ceId) => request(`/equip/${ceId}`, { method: 'POST' }),

  story: () => request('/story'),
  advanceStory: (code) => request(`/story/advance/${code}`, { method: 'POST' }),
  titles: () => request('/titles'),
  leaderboard: () => request('/leaderboard'),
  ledger: () => request('/ledger'),

  workstation: () => request('/workstation'),
  workStart: (slotId, workCode) => request(`/work/start/${slotId}`, { method: 'POST', body: { work_code: workCode } }),
  workCollect: (slotId) => request(`/work/collect/${slotId}`, { method: 'POST' }),
  workCoffee: (slotId) => request(`/work/coffee/${slotId}`, { method: 'POST' }),
  workWhip: (slotId) => request(`/work/whip/${slotId}`, { method: 'POST' }),
  workFire: (slotId) => request(`/work/fire/${slotId}`, { method: 'POST' }),
  workCollectAll: () => request('/work/collect_all', { method: 'POST' }),
  workCoffeeAll: () => request('/work/coffee_all', { method: 'POST' }),
  workWhipAll: () => request('/work/whip_all', { method: 'POST' }),
  workFireAll: () => request('/work/fire_all', { method: 'POST' }),
  workStartAll: (workCode) => request('/work/start_all', { method: 'POST', body: { work_code: workCode } }),

  market: () => request('/market'),
  warehouse: () => request('/warehouse'),
  marketList: (data) => request('/market/list', { method: 'POST', body: data }),
  marketBuy: (listing_id) => request('/market/buy', { method: 'POST', body: { listing_id } }),
  marketCancel: (id) => request(`/market/cancel/${id}`, { method: 'POST' }),
}
