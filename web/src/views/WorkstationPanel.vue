<template>
  <div>
    <!-- 财富等级总览 -->
    <div class="panel">
      <h2>🏢 工位摸鱼 · 挂机赚绩效</h2>
      <div class="wealth-bar">
        <div class="wealth-badge">
          <span class="w-code">{{ w.code }}</span>
          <span class="w-name">{{ w.name }}</span>
        </div>
        <div class="wealth-info">
          <div class="hint">
            累计绩效 <b>{{ fmt(w.total) }}</b>
            <template v-if="w.next">
              · 距 {{ w.next.code }} {{ w.next.name }} 还差 <b>{{ fmt(w.next.remain) }}</b>
            </template>
            <template v-else>· 已是最高等级 👑</template>
          </div>
          <div class="bar" v-if="w.next">
            <div class="bar-fill" :style="{ width: wealthPct + '%' }"></div>
          </div>
          <div class="hint">
            工位 <b>{{ slots.length }}/{{ w.slot_count }}</b> 个（每升 1 级财富多 1 个）
            · 收益倍率 ×{{ w.mult.toFixed(2) }}
            · ☕ 咖啡豆 <b>{{ coffeeQty }}</b> 颗
          </div>
        </div>
      </div>
      <div class="batch-bar">
        <div class="batch-row">
          <select v-model="batchWork" class="batch-select">
            <option v-for="wk in works" :key="wk.code" :value="wk.code"
                    :disabled="wealthSort < wk.min_wealth">
              {{ wk.icon }} {{ wk.name }}（{{ wk.duration_minutes >= 60 ? (wk.duration_minutes/60)+'h' : wk.duration_minutes+'min' }} · +{{ rewardOf(wk) }}）
            </option>
          </select>
          <button class="btn primary" @click="startAll">📋 一键接活</button>
        </div>
        <div class="batch-row">
          <button class="btn" @click="collectAll">💰 一键发奖金</button>
          <button class="btn" @click="coffeeAll">☕ 一键喝咖啡</button>
          <button class="btn" @click="whipAll">🪢 一键鞭打</button>
          <button class="btn fire-all" @click="fireAll">🪓 一键炒鱿鱼</button>
        </div>
      </div>
      <div class="hint" style="margin-top:8px">
        每个工位接一单活，到点发奖金 · 时间越长收益越高 ·
        <b>☕ 咖啡豆增益：收获 ×2</b>（茶水间练级掉落）·
        <b>🪢 鞭打：进度提前 10 分钟，耗 2 精力</b> · 下线也在干活，回来照收
      </div>
    </div>

    <!-- 工位格子 -->
    <div class="slot-grid">
      <div v-for="s in slots" :key="s.id" class="panel slot-card" :class="'slot-' + s.status">
        <div class="slot-head">
          <span class="slot-no">工位 {{ s.slot_no }}</span>
          <span v-if="s.status === 'idle'" class="tag">空闲</span>
          <span v-else-if="s.status === 'working'" class="tag purple">干活中</span>
          <span v-else class="tag gold">待发奖金 ✨</span>
        </div>

        <!-- 空闲：选活 -->
        <template v-if="s.status === 'idle'">
          <div class="work-list">
            <button v-for="wk in works" :key="wk.code" class="work-chip"
                    :class="{ locked: wealthSort < wk.min_wealth }"
                    :disabled="wealthSort < wk.min_wealth"
                    @click="start(s, wk)">
              <span class="wi">{{ wk.icon }} {{ wk.name }}</span>
              <small>{{ wk.duration_minutes >= 60 ? (wk.duration_minutes / 60) + 'h' : wk.duration_minutes + 'min' }}
                · +{{ rewardOf(wk) }}</small>
              <small v-if="wealthSort < wk.min_wealth" class="lock-hint">需 A{{ wk.min_wealth }}</small>
            </button>
          </div>
        </template>

        <!-- 干活中 -->
        <template v-else-if="s.status === 'working'">
          <div class="work-now">
            <div class="wn-title">{{ s.work.icon }} {{ s.work.name }} <span v-if="s.coffee_used" class="tag gold">☕×2</span></div>
            <div class="bar"><div class="bar-fill" :style="{ width: s.progress + '%' }"></div></div>
            <div class="hint">
              还剩 <b>{{ clock(s.remain_seconds) }}</b> · 预计绩效 +{{ s.reward_est }}
              <template v-if="s.whip_count"> · 已鞭 {{ s.whip_count }} 次</template>
            </div>
            <div class="slot-actions">
              <button class="btn" :disabled="s.coffee_used || coffeeQty < 1" @click="coffee(s)">
                {{ s.coffee_used ? '☕ 已增益' : `☕ 咖啡×2（${coffeeQty}）` }}
              </button>
              <button class="btn" :disabled="energy < 2" @click="whip(s)">
                🪢 鞭打 -10min（耗2精力）
              </button>
            </div>
            <button class="btn fire-btn" @click="fire(s)">🪓 炒鱿鱼（铲掉这单，不结算）</button>
          </div>
        </template>

        <!-- 待收获 -->
        <template v-else>
          <div class="work-done">
            <div class="wd-title">{{ s.work.icon }} {{ s.work.name}} 完工！</div>
            <div class="wd-reward">奖金 +{{ s.reward_est }} <small v-if="s.coffee_used">（☕ 已翻倍）</small></div>
            <button class="btn primary" @click="collect(s)">💰 发奖金</button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
import { api } from '../api'

const store = useGameStore()
const data = ref(null)
const s = computed(() => store.state)

const w = computed(() => data.value?.wealth || { code: 'A1', name: '', total: 0, slot_count: 2, mult: 1 })
const slots = computed(() => data.value?.slots || [])
const works = computed(() => data.value?.works || [])
const coffeeQty = computed(() => data.value?.coffee_qty || 0)
const wealthSort = computed(() => data.value?.wealth?.sort || 1)
const energy = computed(() => s.value?.current_energy ?? 0)
const multStep = computed(() => data.value?.mult_step ?? 0.15)

const wealthPct = computed(() => {
  const info = w.value
  if (!info.next) return 100
  const prev = info.next.min_performance - info.next.remain
  const span = info.next.min_performance - prev || 1
  return Math.min(100, Math.round((info.total - prev) / span * 100))
})

let timer = null
onMounted(async () => {
  await load()
  timer = setInterval(tick, 1000)
})
onUnmounted(() => clearInterval(timer))

async function load() { data.value = await api.workstation() }

function fmt(n) {
  n = Number(n) || 0
  return n >= 10000 ? (n / 10000).toFixed(n >= 1000000 ? 0 : 1) + '万' : n
}
function rewardOf(wk) { return Math.round(wk.base_reward * w.value.mult) }
function clock(sec) {
  sec = Math.max(0, sec)
  const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), ss = sec % 60
  return (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(ss).padStart(2, '0')
}

// 本地秒级倒计时：归零就地变「待收获」，不频繁打接口
function tick() {
  let changed = false
  for (const sl of slots.value) {
    if (sl.status === 'working') {
      sl.remain_seconds -= 1
      if (sl.remain_seconds <= 0) { sl.status = 'done'; changed = true }
    }
  }
  if (changed) load()
}

async function act(name, args) {
  const r = await store.act(name, args)
  await load()
  return r
}
const batchWork = ref('report')
function startAll() { act('workStartAll', [batchWork.value]) }
function collectAll() { act('workCollectAll') }
function coffeeAll() { act('workCoffeeAll') }
function whipAll() { act('workWhipAll') }
function fireAll() {
  const n = slots.value.filter(x => x.status === 'working').length
  if (!n) { store.notify('没有干到一半的活可炒'); return }
  if (confirm(`确定把 ${n} 个干到一半的工位全部炒掉吗？绩效不结算。`)) act('workFireAll')
}
function start(sl, wk) { act('workStart', [sl.id, wk.code]) }
function collect(sl) { act('workCollect', [sl.id]) }
function coffee(sl) { act('workCoffee', [sl.id]) }
function whip(sl) { act('workWhip', [sl.id]) }
function fire(sl) {
  if (confirm(`确定把工位 ${sl.slot_no} 的【${sl.work.name}】炒掉吗？本单不结算${sl.coffee_used ? '，咖啡也白灌了' : ''}。`)) {
    act('workFire', [sl.id])
  }
}
</script>

<style scoped>
.wealth-bar { display: flex; gap: 14px; align-items: center; margin-top: 6px; }
.wealth-badge {
  display: flex; flex-direction: column; align-items: center; padding: 10px 16px;
  border-radius: 12px; background: linear-gradient(135deg, var(--gold, #d4a017), #f5d67b);
  color: #4a3200; min-width: 86px;
}
.wealth-badge .w-code { font-size: 22px; font-weight: 800; }
.wealth-badge .w-name { font-size: 12px; }
.wealth-info { flex: 1; display: flex; flex-direction: column; gap: 4px; }
.bar { height: 8px; border-radius: 4px; background: rgba(127,127,127,.18); overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; background: linear-gradient(90deg, var(--green, #43a047), #8bc34a); transition: width .4s; }

.slot-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; margin-top: 12px; }
.slot-card { margin: 0; }
.slot-done { box-shadow: 0 0 0 2px var(--gold, #d4a017) inset; }
.slot-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.slot-no { font-weight: 700; }

.work-list { display: flex; flex-direction: column; gap: 6px; }
.work-chip {
  display: flex; flex-direction: column; align-items: flex-start; gap: 2px;
  padding: 7px 10px; border-radius: 10px; border: 1px solid rgba(127,127,127,.3);
  background: transparent; cursor: pointer; text-align: left; font-size: 13px;
}
.work-chip:hover:not(:disabled) { border-color: var(--gold, #d4a017); background: rgba(212,160,23,.08); }
.work-chip.locked { opacity: .45; cursor: not-allowed; }
.work-chip .wi { font-weight: 600; }
.lock-hint { color: var(--red, #c62828); }

.work-now { display: flex; flex-direction: column; gap: 8px; }
.wn-title { font-weight: 700; display: flex; align-items: center; gap: 6px; }
.slot-actions { display: flex; gap: 6px; }
.slot-actions .btn { font-size: 12px; padding: 6px 8px; flex: 1; }
.fire-btn { width: 100%; margin-top: 8px; font-size: 12px; color: var(--red, #c62828); border-color: rgba(198,40,40,.4); }

.batch-bar { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.batch-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.batch-row .btn {
  width: auto; padding: 7px 14px; font-size: 13px; font-weight: 600; border-radius: 999px;
}
.batch-select {
  flex: 1; min-width: 220px; padding: 7px 10px; border-radius: 999px;
  border: 1px solid rgba(127,127,127,.35); background: transparent; font-size: 13px;
}
.fire-all { color: var(--red, #c62828); background: rgba(198,40,40,.08); }

.work-done { display: flex; flex-direction: column; gap: 8px; align-items: center; padding: 6px 0; }
.wd-title { font-weight: 700; }
.wd-reward { font-size: 20px; font-weight: 800; color: var(--gold, #d4a017); }
</style>
