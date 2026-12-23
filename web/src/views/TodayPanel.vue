<script setup>
import { computed, ref } from 'vue'
import { useGameStore } from '../stores/game'
import ZoneDetailModal from './ZoneDetailModal.vue'
const store = useGameStore()
const s = computed(() => store.state)
const showZone = ref(false)

const expPct = computed(() => Math.min(100, Math.round(s.value.exp / s.value.exp_next * 100)))
const energyMax = computed(() => s.value.max_energy || s.value.derived.energy_max)
const energyPct = computed(() => Math.min(100, Math.round(s.value.current_energy / energyMax.value * 100)))
const zone = computed(() => s.value.current_zone)
const zoneExp = computed(() => zone.value ? zone.value.exp_factor * s.value.level : 0)
const canFight = computed(() => zone.value && s.value.current_energy >= zone.value.energy_cost)

// 7天签到进度格子
const signinDots = computed(() => {
  const cur = s.value.signed_today ? s.value.signin_days : (s.value.signin_days % 7) + 1
  return Array.from({ length: 7 }, (_, i) => i + 1).map(d => ({
    d, done: d < cur, active: d === cur, gift: d === 7,
  }))
})

function doSignin() { store.act('signin') }
function openZone() { showZone.value = true }
async function confirmBattle(z) {
  showZone.value = false
  const r = await store.act('battle', [z?.code])
  // 打完自动跳到「交手实录」，直接看到逐回合战报
  if (r) store.tab = 'battle'
}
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

    <!-- 练级场所：唯一修为来源 -->
    <div class="panel" v-if="zone">
      <h2>⚔️ 练级场所 · 修为唯一来源</h2>
      <div class="hint">点击场所可查看战斗方式、修为结算和你的胜算 · 想升级只能在这里打</div>
      <div class="zone-card clickable" @click="openZone">
        <div class="zone-badge">⚔</div>
        <div class="zone-body">
          <div class="zone-name">{{ zone.name }} <span class="lvtag">Lv.{{ zone.min_level }}-{{ zone.max_level }}</span></div>
          <div class="hint">镇守：{{ zone.guardian_name }} · 胜 +{{ zoneExp }} 修为 · 掉 {{ zone.drop_material_code }}</div>
        </div>
        <button class="btn primary" :disabled="!canFight">查看战斗详情 ›</button>
      </div>
      <div class="hint" style="margin-top:10px">
        升到更高等级自动解锁新场所 · 高级材料只在高场所掉落，钱买不到 · 想挣声望去"交手实录"PvP（不长修为）
      </div>
    </div>

    <!-- 战斗详情弹框 -->
    <ZoneDetailModal :zone="showZone ? zone : null" @close="showZone = false" @fight="confirmBattle" />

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
