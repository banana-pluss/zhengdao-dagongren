<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game'
import { getToken } from '../api'
import TodayPanel from './TodayPanel.vue'
import CertsPanel from './CertsPanel.vue'
import EquipPanel from './EquipPanel.vue'
import BattlePanel from './BattlePanel.vue'
import StoryPanel from './StoryPanel.vue'
import MarketPanel from './MarketPanel.vue'
import LedgerPanel from './LedgerPanel.vue'
import SettingsPanel from './SettingsPanel.vue'

const store = useGameStore()
const router = useRouter()
const tab = computed({
  get: () => store.tab,
  set: (v) => { store.tab = v },
})

// 登录/注册
const mode = ref('login')
const username = ref('')
const password = ref('')
const nickname = ref('')
const busy = ref(false)
const err = ref('')

async function submitAuth() {
  if (!username.value || !password.value) { err.value = '账号密码都要填哦'; return }
  busy.value = true; err.value = ''
  try {
    if (mode.value === 'register') await store.register(username.value, password.value, nickname.value)
    else await store.login(username.value, password.value)
  } catch (e) { err.value = e.message } finally { busy.value = false }
}

onMounted(async () => {
  if (store.logged || !getToken()) return
  try { await store.loadMe() } catch (e) { /* 未登录 */ }
})

const nav = [
  { key: 'today', icon: '⚡', label: '今日修行' },
  { key: 'ledger', icon: '📜', label: '修为台账' },
  { key: 'certs', icon: '📖', label: '功法秘籍' },
  { key: 'equip', icon: '🎒', label: '法宝仓库' },
  { key: 'battle', icon: '⚔️', label: '交手实录' },
  { key: 'story', icon: '📖', label: '江湖轶事' },
  { key: 'market', icon: '🏪', label: '跳蚤市场' },
  { key: 'settings', icon: '⚙️', label: '设置' },
]

const panels = { today: TodayPanel, ledger: LedgerPanel, certs: CertsPanel, equip: EquipPanel, battle: BattlePanel, story: StoryPanel, market: MarketPanel, settings: SettingsPanel }
const ActivePanel = computed(() => panels[tab.value])
</script>

<template>
  <!-- 未登录：登录/注册 -->
  <div v-if="!store.logged" class="auth-wrap">
    <div class="auth-card">
      <div class="auth-logo">🌀</div>
      <div class="auth-title">打工证道台</div>
      <div class="auth-sub">职场即江湖 · 摸鱼即修行 · 先别选什么，进来翻牌就行</div>
      <div class="field">
        <label>道号（账号）</label>
        <input v-model="username" placeholder="起个名字" @keyup.enter="submitAuth" />
      </div>
      <div class="field">
        <label>口令（密码）</label>
        <input v-model="password" type="password" placeholder="至少6位" @keyup.enter="submitAuth" />
      </div>
      <div class="field" v-if="mode === 'register'">
        <label>称呼（可选）</label>
        <input v-model="nickname" placeholder="想叫什么" />
      </div>
      <div v-if="err" style="color:var(--red);font-size:13px;margin-bottom:10px">{{ err }}</div>
      <button class="btn" @click="submitAuth" :disabled="busy">
        {{ busy ? '正在入境…' : (mode === 'register' ? '开局 · 直接进游戏' : '继续修行') }}
      </button>
      <div class="auth-switch">
        {{ mode === 'login' ? '第一次来？' : '已有道号？' }}
        <a @click="mode = mode === 'login' ? 'register' : 'login'; err = ''">
          {{ mode === 'login' ? '注册一个新号' : '直接登录' }}
        </a>
      </div>
      <div style="text-align:center;font-size:11px;color:#b5a89c;margin-top:18px">
        注：注册后系统随机给你一个命格，不用选，人人不同 ✨
      </div>
    </div>
  </div>

  <!-- 已登录：游戏主界面 -->
  <div v-else class="game-shell">
    <div class="topbar">
      <div class="logo"><span class="spin">🌀</span> 打工证道台</div>
      <div class="top-stats">
        <span class="stat-pill">修为 <b>Lv.{{ store.state.level }}</b></span>
        <span class="stat-pill">绩效 <b>{{ store.state.performance_points }}</b></span>
        <span class="stat-pill">声望 <b>{{ store.state.reputation }}</b></span>
        <span class="stat-pill">精力 <b>{{ store.state.is_test_account ? '∞ 测试号' : `${store.state.current_energy}/${store.state.max_energy || store.state.derived.energy_max}` }}</b></span>
      </div>
      <button class="icon-btn" @click="router.push('/disguise'); store.disguise = true" title="空格键也可切换">🙈 伪装</button>
    </div>

    <div class="layout">
      <aside class="sidebar">
        <div v-for="n in nav" :key="n.key" class="nav-item" :class="{ active: tab === n.key }" @click="tab = n.key">
          <span>{{ n.icon }}</span>{{ n.label }}
        </div>
      </aside>
      <main class="main-col">
        <component :is="ActivePanel" />
      </main>
    </div>
  </div>
</template>
