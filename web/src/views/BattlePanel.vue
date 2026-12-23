<script setup>
import { computed, onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
import ZoneDetailModal from './ZoneDetailModal.vue'
import BattleResultModal from './BattleResultModal.vue'
const store = useGameStore()
const selectedZone = ref('')
const showDetail = ref(false)
const battleResult = ref(null)
const diff = ref('normal')
const DIFFS = [
  { key: 'easy', cn: '简单', desc: '敌人弱 · 修为×0.7' },
  { key: 'normal', cn: '普通', desc: '标准 · 修为×1.0' },
  { key: 'hard', cn: '困难', desc: '敌人强 · 修为×1.6 · 双倍掉落' },
]
const lastResult = computed(() => store.lastBattleResult) // 最近一场逐回合战报（全局共享）
const expanded = ref(null)     // 展开查看的记录 id
onMounted(() => store.refresh('battles'))

const zones = computed(() => store.state?.zones || [])
const lockedZones = computed(() => zones.value.filter(z => !z.unlocked))
const activeZone = computed(() => zones.value.find(x => x.code === selectedZone.value) || null)
const energyOk = computed(() => {
  const z = activeZone.value
  return z && store.state.current_energy >= z.energy_cost
})

// 解析 reward_json（可能是字符串或对象）
function parseReward(b) {
  if (!b) return null
  let r = b.reward_json
  if (typeof r === 'string') { try { r = JSON.parse(r) } catch { return null } }
  return r
}

function pickZone(z) {
  if (!z.unlocked) return
  selectedZone.value = z.code
  showDetail.value = true
}
async function confirmBattle(z, d) {
  showDetail.value = false
  const code = z?.code || selectedZone.value || undefined
  const r = await store.act('battle', [code, d || diff.value])
  if (r) battleResult.value = r
}
async function pvp() {
  await store.act('pvp')
}
function toggleExpand(id) { expanded.value = expanded.value === id ? null : id }
</script>

<template>
  <div class="panel">
    <h2>⚔️ 交手实录</h2>
    <div class="hint">真实回合制打斗：武器/技能/五维逐回合互殴，血空者负 · PvP 只挣声望、严格 0 修为</div>

    <div class="battle-split">
      <div class="battle-block">
        <div class="battle-block-title">🗡️ 场所闯关 <span class="tag gold">+修为</span></div>
        <div class="hint">点「攻打」直接开打，打完弹框看战报 · 点场所可先看战斗方式（不可越级，可回头刷低级）· 每场耗 20 精力</div>
        <div class="zone-pills">
          <button v-for="z in zones" :key="z.code" class="zone-pill"
                  :class="{ sel: selectedZone === z.code, locked: !z.unlocked }"
                  :disabled="!z.unlocked" @click="pickZone(z)">
            {{ z.unlocked ? '' : '🔒' }}{{ z.name }}<small>Lv{{ z.min_level }}-{{ z.max_level }}</small>
          </button>
        </div>
        <div v-if="lockedZones.length" class="hint" style="margin:6px 0">
          🔒 {{ lockedZones.map(z => `${z.name}（需 Lv.${z.min_level}，还差 ${z.min_level - store.state.level} 级）`).join(' · ') }} · 到级自动解锁
        </div>
        <div class="diff-bar">
          <span class="diff-label">难度：</span>
          <button v-for="d in DIFFS" :key="d.key" class="diff-chip" :class="{ sel: diff === d.key }" @click="diff = d.key">
            {{ d.cn }} <small>{{ d.desc }}</small>
          </button>
        </div>
        <button class="btn primary" :disabled="!energyOk || !activeZone" @click="confirmBattle(activeZone)">
          {{ activeZone ? (energyOk ? `⚔️ 攻打【${activeZone.name}】（${DIFFS.find(x => x.key === diff)?.cn}）` : '精力不足，明日5:00回满') : '先选一个场所' }}
        </button>
      </div>
      <div class="battle-block">
        <div class="battle-block-title">🥊 道友切磋 <span class="tag">0修为</span></div>
        <div class="hint">真实回合制对战，只给声望和排名 · 不耗精力、打多少次都不升级</div>
        <button class="btn ghost" @click="pvp">发起切磋（挣声望）</button>
      </div>
    </div>

    <!-- 最近一场：逐回合战报 -->
    <div v-if="lastResult && lastResult.rounds" class="battle-replay">
      <div class="replay-head">
        <b>📜 本场战报</b>
        <span :class="lastResult.win ? 'tag green' : 'tag'">{{ lastResult.win ? '胜' : '负' }}</span>
        <span class="replay-meta">{{ lastResult.rounds_count }} 回合 ·
          我方 {{ lastResult.hp_me }}/{{ lastResult.hp_me_max }} 血 ·
          对手 {{ lastResult.hp_foe }}/{{ lastResult.hp_foe_max }} 血</span>
      </div>
      <!-- 血条对照 -->
      <div class="replay-hp">
        <div class="rhp-line"><span>我</span><div class="rhp-bar"><i :style="{width: (lastResult.hp_me/lastResult.hp_me_max*100)+'%'}"></i></div><b>{{ lastResult.hp_me }}</b></div>
        <div class="rhp-line foe"><span>敌</span><div class="rhp-bar"><i :style="{width: (lastResult.hp_foe/lastResult.hp_foe_max*100)+'%'}"></i></div><b>{{ lastResult.hp_foe }}</b></div>
      </div>
      <!-- 逐回合时间线 -->
      <div class="replay-timeline">
        <div v-for="(h, i) in lastResult.rounds" :key="i" class="replay-row" :class="h.side">
          <span class="replay-round">R{{ h.round }}</span>
          <span class="replay-who">{{ h.side === 'me' ? '我' : '敌' }}</span>
          <span class="replay-text" :class="'rt-' + h.type">{{ h.text }}</span>
          <span class="replay-dmg" :class="h.dmg > 0 ? 'dmg' : ''">{{ h.dmg > 0 ? '-'+h.dmg : '闪避' }}</span>
        </div>
      </div>
    </div>

    <h2 style="font-size:15px;margin-top:16px">交手记录 <span class="hint" style="font-weight:400">（点开看逐回合）</span></h2>
    <div v-if="!store.battles.length" class="empty">还没有交手记录，先去场所打一场试试 ✨</div>
    <div v-for="b in store.battles" :key="b.id" class="battle-record">
      <div class="item-row" @click="toggleExpand(b.id)" style="cursor:pointer">
        <div class="item-emoji">{{ b.battle_type === 2 ? '🥊' : '🗡️' }}</div>
        <div class="item-main">
          <div class="item-title">对 {{ b.opponent }} <span :class="b.is_win ? 'tag green' : 'tag'">{{ b.is_win ? '胜' : '负' }}</span></div>
          <div class="item-desc">{{ b.report_text }}</div>
        </div>
        <div style="font-size:12px;color:var(--ink-soft)">{{ b.battle_type === 2 ? '声望' : '+' }}{{ b.exp_gain }} {{ b.battle_type === 2 ? '' : '修为' }}</div>
        <span class="expand-arrow">{{ expanded === b.id ? '▴' : '▾' }}</span>
      </div>
      <div v-if="expanded === b.id && parseReward(b) && parseReward(b).rounds" class="replay-timeline mini">
        <div v-for="(h, i) in parseReward(b).rounds" :key="i" class="replay-row" :class="h.side">
          <span class="replay-round">R{{ h.round }}</span>
          <span class="replay-who">{{ h.side === 'me' ? '我' : '敌' }}</span>
          <span class="replay-text" :class="'rt-' + h.type">{{ h.text }}</span>
          <span class="replay-dmg" :class="h.dmg > 0 ? 'dmg' : ''">{{ h.dmg > 0 ? '-'+h.dmg : '闪避' }}</span>
        </div>
      </div>
    </div>

    <!-- 战斗规则说明弹框 -->
    <ZoneDetailModal :zone="showDetail ? activeZone : null" :difficulty="diff" @close="showDetail = false" @fight="confirmBattle" />
    <!-- 攻打后的战斗详情弹框 -->
    <BattleResultModal :result="battleResult" @close="battleResult = null" />
  </div>
</template>

<style scoped>
.diff-bar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 8px 0; }
.diff-label { font-size: 12px; font-weight: 700; color: var(--ink-soft); }
.diff-chip { border: 1px solid var(--line); background: #fffdf9; border-radius: 16px; padding: 4px 12px; font-size: 12px; cursor: pointer; color: var(--ink-soft); }
.diff-chip.sel { border-color: var(--accent); color: var(--accent); font-weight: 700; background: #fdf3e7; }
.diff-chip small { margin-left: 3px; opacity: .75; }
</style>
