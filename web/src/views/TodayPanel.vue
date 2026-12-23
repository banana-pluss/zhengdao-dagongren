<script setup>
import { computed, ref } from 'vue'
import { useGameStore } from '../stores/game'
import ZoneDetailModal from './ZoneDetailModal.vue'
import BattleResultModal from './BattleResultModal.vue'
const store = useGameStore()
const s = computed(() => store.state)
const showZone = ref(false)
const battleResult = ref(null)
const diff = ref('normal') // 当前选中难度：easy / normal / hard

const expPct = computed(() => Math.min(100, Math.round(s.value.exp / s.value.exp_next * 100)))
const energyMax = computed(() => s.value.max_energy || s.value.derived.energy_max)
const energyPct = computed(() => Math.min(100, Math.round(s.value.current_energy / energyMax.value * 100)))
const zones = computed(() => s.value.zones || [])
const curZone = computed(() => s.value.current_zone)
const canFight = computed(() => curZone.value && s.value.current_energy >= curZone.value.energy_cost)

const DIFFS = [
  { key: 'easy', cn: '简单', desc: '敌人弱 · 修为×0.7' },
  { key: 'normal', cn: '普通', desc: '标准强度 · 修为×1.0' },
  { key: 'hard', cn: '困难', desc: '敌人强 · 修为×1.6 · 赢了双倍掉落' },
]
const diffExpMul = { easy: 0.7, normal: 1.0, hard: 1.6 }

// 7天签到进度格子
const signinDots = computed(() => {
  const cur = s.value.signed_today ? s.value.signin_days : (s.value.signin_days % 7) + 1
  return Array.from({ length: 7 }, (_, i) => i + 1).map(d => ({
    d, done: d < cur, active: d === cur, gift: d === 7,
  }))
})

function doSignin() { store.act('signin') }
function openZone() { showZone.value = true }
async function doBattle(z, d) {
  showZone.value = false
  const r = await store.act('battle', [z?.code, d || diff.value])
  // 打完弹框展示本场战斗详情（逐回合战报与结算）
  if (r) battleResult.value = r
}
function zoneExp(z, d) { return Math.round((z.exp_factor || 45) * s.value.level * (diffExpMul[d] || 1)) }
</script>

<template>
  <div>
    <!-- 命格：开局就露出，人人不同 -->
    <div class="destiny-card">
      <div class="destiny-badge">命</div>
      <div>
        <div class="destiny-name">你的命格是【{{ s.destiny.name }}】✦</div>
        <div class="destiny-intro">{{ s.destiny.intro }} · 加成：{{ s.destiny.bonus || '无' }}</div>
      </div>
      <button v-if="s.reroll_tickets > 0" class="btn small ghost" style="margin-left:auto" @click="store.act('reroll')">
        🎴 改命符 ×{{ s.reroll_tickets }}
      </button>
    </div>

    <!-- 状态概览 -->
    <div class="panel">
      <h2>今日修行台账 ✨</h2>
      <div class="hint">钱从签到拿 · 级从打斗升 · 名声从切磋挣，三条路各走各的</div>
      <div class="grid3">
        <div class="stat-box">
          <div class="k">修为 Lv.{{ s.level }} · {{ s.realm }}</div>
          <div class="v">{{ s.exp }}<span style="font-size:12px;color:#aaa">/{{ s.exp_next }}</span></div>
          <div class="bar purple"><i :style="{ width: expPct + '%' }"></i></div>
        </div>
        <div class="stat-box">
          <div class="k">当前精力</div>
          <div class="v">{{ s.is_test_account ? '∞' : s.current_energy }}<span v-if="!s.is_test_account" style="font-size:12px;color:#aaa">/{{ energyMax }}</span><span v-else style="font-size:13px;color:#3fae7a"> 测试号无限</span></div>
          <div class="bar green"><i :style="{ width: energyPct + '%' }"></i></div>
        </div>
        <div class="stat-box">
          <div class="k">绩效点（硬通货）</div>
          <div class="v">{{ s.performance_points }}</div>
          <div class="hint" style="margin-top:6px">签到攒钱 · 考证锻造花</div>
        </div>
      </div>
    </div>

    <!-- 每日签到 -->
    <div class="panel">
      <div class="signin-head">
        <div>
          <h2 style="margin:0">📅 每日打卡</h2>
          <div class="hint">每天一次，只发绩效点（不给修为）· 连签 7 天有额外奖励</div>
        </div>
        <button class="btn primary" :disabled="s.signed_today" @click="doSignin">
          {{ s.signed_today ? '今日已签 ✓' : '一键签到领钱' }}
        </button>
      </div>
      <div class="signin-track">
        <div v-for="x in signinDots" :key="x.d" class="signin-dot"
             :class="{ done: x.done, active: x.active, gift: x.gift }">
          {{ x.gift ? '🎁' : x.d }}
        </div>
      </div>
      <div class="hint">已连签 {{ s.signin_days }} 天 · 第 7 天额外送稀有材料</div>
    </div>

    <!-- 练级场所：唯一修为来源（每 10 级一个场所，难度可选） -->
    <div class="panel" v-if="zones.length">
      <h2>⚔️ 练级场所 · 修为唯一来源</h2>
      <div class="hint">每 10 级解锁一个新场所，到级自动解锁 · 先选难度再点「攻打」，打完弹框看战报 · 点已解锁的场所卡片可先看战斗方式</div>

      <!-- 难度说明 -->
      <div class="diff-bar">
        <span class="diff-label">难度：</span>
        <button v-for="d in DIFFS" :key="d.key" class="diff-chip" :class="{ sel: diff === d.key }" @click="diff = d.key">
          {{ d.cn }} <small>{{ d.desc }}</small>
        </button>
      </div>

      <div v-for="z in zones" :key="z.code" class="zone-card" :class="{ clickable: z.unlocked, locked: !z.unlocked }"
           @click="z.unlocked && openZone()">
        <div class="zone-badge">{{ z.unlocked ? '⚔' : '🔒' }}</div>
        <div class="zone-body">
          <div class="zone-name">{{ z.name }} <span class="lvtag">Lv.{{ z.min_level }}-{{ z.max_level }}</span>
            <span v-if="z.unlocked" class="tag green">已解锁</span>
          </div>
          <template v-if="z.unlocked">
            <div class="hint">镇守：{{ z.guardian_name }} · {{ diff }}难度胜 +{{ zoneExp(z, diff) }} 修为 · 掉 {{ z.drop_material_name || z.drop_material_code }}</div>
          </template>
          <template v-else>
            <div class="hint lock-hint">🔒 解锁条件：等级达到 <b>Lv.{{ z.min_level }}</b>（你还差 {{ z.min_level - s.level }} 级）· 达到后自动解锁，无需手动操作</div>
          </template>
        </div>
        <template v-if="z.unlocked">
          <button class="btn primary" :disabled="!canFight" @click.stop="doBattle(z)">
            {{ canFight ? `⚔️ 攻打 · 耗 ${z.energy_cost} 精力` : '精力不足' }}
          </button>
        </template>
        <span v-else class="tag">未解锁</span>
      </div>

      <div class="hint" style="margin-top:10px">
        不可越级挑战，可回头刷低级场所 · 高级材料只在高场所掉落，钱买不到 · 想挣声望去「交手实录」PvP（不长修为）
      </div>
    </div>

    <!-- 战斗规则说明弹框 -->
    <ZoneDetailModal :zone="showZone ? curZone : null" :difficulty="diff" @close="showZone = false" @fight="doBattle" />
    <!-- 攻打后的战斗详情弹框 -->
    <BattleResultModal :result="battleResult" @close="battleResult = null" />

    <!-- 五维属性 -->
    <div class="panel">
      <h2>五维根基</h2>
      <div class="hint">开局随机 + 每级按命格自动分配，同职业也会长成不同流派</div>
      <div class="grid3">
        <div v-for="(v, k) in s.attrs" :key="k" class="stat-box">
          <div class="k">{{ { stamina:'体力', energy:'精力', eloquence:'口才', profession:'专业', luck:'运气' }[k] }}</div>
          <div class="v">{{ v }}</div>
        </div>
      </div>
      <div class="hint" style="margin-top:14px">
        HP上限 {{ s.derived.hp_max }} · 攻击 {{ s.derived.attack }} · 暴击 {{ (s.derived.crit_rate*100).toFixed(1) }}% · 战力 {{ s.power_score }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.diff-bar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }
.diff-label { font-size: 12px; font-weight: 700; color: var(--ink-soft); }
.diff-chip { border: 1px solid var(--line); background: #fffdf9; border-radius: 16px; padding: 4px 12px; font-size: 12px; cursor: pointer; color: var(--ink-soft); }
.diff-chip.sel { border-color: var(--accent); color: var(--accent); font-weight: 700; background: #fdf3e7; }
.diff-chip small { margin-left: 3px; opacity: .75; }
.zone-card.locked { opacity: .65; }
.zone-card.locked .zone-name { color: var(--ink-soft); }
.lock-hint b { color: var(--accent); }
</style>
