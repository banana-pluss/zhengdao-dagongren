import { defineStore } from 'pinia'
import { api, setToken, clearToken } from '../api'

export const useGameStore = defineStore('game', {
  state: () => ({
    state: null,          // 角色完整状态
    tab: 'today',         // 当前面板（全局，供战斗后自动跳转）
    lastBattleResult: null, // 最近一场逐回合战报（全局，任何面板开打都能看到）
    disguise: false,      // 伪装模式开关
    toast: '',            // 轻提示
    toastTimer: null,
    battles: [],
    certs: [],
    equipment: [],
    story: [],
    titles: [],
    leaderboard: [],
    market: [],
    ledger: null,
  }),
  getters: {
    logged: (s) => !!s.state,
  },
  actions: {
    notify(msg) {
      this.toast = msg
      clearTimeout(this.toastTimer)
      this.toastTimer = setTimeout(() => (this.toast = ''), 2600)
    },
    async register(u, p, n) {
      const r = await api.register(u, p, n)
      setToken(r.token)
      await this.loadMe()
    },
    async login(u, p) {
      const r = await api.login(u, p)
      setToken(r.token)
      await this.loadMe()
    },
    logout() {
      clearToken()
      clearTimeout(this.toastTimer)
      this.$reset()
    },
    async loadMe() {
      try {
        this.state = await api.me()
      } catch (e) {
        if (e.status === 401) this.logout()
        throw e
      }
    },
    async act(name, params) {
      try {
        const r = await api[name](...(params || []))
        this.notify(r.msg || '又行了 ✨')
        // 战斗结果提升为全局状态：任何面板开打都能在「交手实录」看到逐回合战报
        if (name === 'battle' || name === 'pvp') {
          this.lastBattleResult = r.result || null
          await this.refresh('battles')
        }
        await this.loadMe()
        return r
      } catch (e) {
        this.notify(e.message)
        return null
      }
    },
    toggleDisguise() {
      this.disguise = !this.disguise
    },
    async refresh(which) {
      const map = {
        battles: ['battles', 'battles'], certs: ['certs', 'certs'],
        equipment: ['equipment', 'equipment'], story: ['story', 'story'],
        titles: ['titles', 'titles'], leaderboard: ['leaderboard', 'leaderboard'],
        market: ['market', 'market'], ledger: ['ledger', 'ledger'],
      }
      if (map[which]) this[map[which][0]] = await api[map[which][1]]()
    },
  },
})
