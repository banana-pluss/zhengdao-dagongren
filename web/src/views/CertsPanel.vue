<script setup>
import { computed, onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const all = ref([])
const unlocked = ref(null)
onMounted(async () => {
  await Promise.all([store.refresh('certs'), store.refresh('titles')])
  all.value = store.certs
})
const tierName = { 1: '初级', 2: '中级', 3: '高级', 4: '专家' }
function passed(code) { return store.state.certs.find(c => c.cert_code === code && c.status === 1) }
// 功法属性搭配：按技能吃的属性分组（专业/体力/精力/口才/运气）
const scaleGroups = computed(() => {
  const order = ['专业', '体力', '精力', '口才', '运气']
  const g = {}
  for (const c of all.value) {
    if (c.scale) {
      const k = c.scale.attr_cn
      ;(g[k] = g[k] || []).push({ cert: c.name, skill: (c.skill_unlock || '').split('/')[0].replace('主动：', ''), factor: c.scale.factor, heal: c.scale.heal, got: !!passed(c.code) })
    }
  }
  return order.filter(k => g[k]).map(k => ({ attr: k, list: g[k] }))
})
const scaleTips = { 专业: '攻击手：专业堆得越高，报表/键盘/架构三连越疼', 体力: '血牛流：又能扛又能打，回血处方还能奶自己', 精力: '速攻流：闪避高、出手快，规则/闪电追着打', 口才: '嘴炮流：触发率高还自带加成，念到你服', 运气: '欧皇流：K线预判吃运气，暴击时双倍快乐' }
async function exam(code) {
  const r = await store.act('exam', [code])
  await store.refresh('certs')
  all.value = store.certs
  if (r) {
    const cert = all.value.find(c => c.code === code)
    unlocked.value = {
      name: cert?.name || '',
      skill: r.skill,
      skill_desc: r.skill_desc || cert?.skill_desc || '',
      job: r.job,
    }
  }
}
</script>

<template>
  <div class="panel">
    <h2>📖 功法秘籍（证书路线）</h2>
    <div class="hint">花绩效点一键考证，自动通过、无挂科 · 钱从每日签到攒 · 考下入门证自然长成职业方向</div>

    <!-- 功法属性搭配图例 -->
    <div v-if="scaleGroups.length" class="scale-box">
      <div class="scale-title">⚔ 功法属性搭配 · 谁吃哪一维</div>
      <div class="hint" style="margin-bottom:8px">主动技触发率统一由口才决定；触发时伤害 ×1.5，再追加「属性×系数」的属性伤害（暴击时属性伤害同样 ×1.6）——不同功法吃的属性不一样：</div>
      <div v-for="g in scaleGroups" :key="g.attr" class="scale-row">
        <span class="scale-attr">{{ g.attr }}系</span>
        <span class="scale-certs">
          <span v-for="it in g.list" :key="it.skill" class="scale-chip" :class="{ got: it.got }">
            {{ it.skill }}<small>{{ it.heal ? `奶 体力×${it.factor}` : `+${g.attr}×${it.factor}` }}</small>
          </span>
        </span>
        <span class="scale-tip">{{ scaleTips[g.attr] }}</span>
      </div>
    </div>

    <div v-if="!all.length" class="empty">加载中…</div>
    <div v-for="c in all" :key="c.code" class="item-row">
      <div class="item-emoji">{{ passed(c.code) ? '✅' : '📕' }}</div>
      <div class="item-main">
        <div class="item-title">{{ c.name }} <span class="tag gold">{{ tierName[c.tier] }}</span> <span v-if="c.is_entry" class="tag green">入门</span></div>
        <div class="item-desc"><b>{{ c.skill_unlock }}</b> · {{ c.skill_desc }} · 花费 {{ c.exam_cost }} 绩效</div>
      </div>
      <button v-if="!passed(c.code)" class="btn small" :disabled="store.state.performance_points < c.exam_cost" @click="exam(c.code)">
        {{ store.state.performance_points >= c.exam_cost ? `花${c.exam_cost}考` : `差${c.exam_cost - store.state.performance_points}` }}
      </button>
      <span v-else class="tag green">已拿下</span>
    </div>
  </div>

  <div class="panel">
    <h2>🏅 称号（长线收集）</h2>
    <div class="hint">微小加成，都是"值得投入时间"的小钩子</div>
    <div v-for="t in store.titles" :key="t.code" class="item-row">
      <div class="item-emoji">{{ t.unlocked_at ? '🏆' : '🔒' }}</div>
      <div class="item-main">
        <div class="item-title">{{ t.name }}</div>
        <div class="item-desc">{{ t.condition_desc }} · {{ t.buff_desc }}</div>
      </div>
      <span :class="['tag', t.unlocked_at ? 'green' : '']">{{ t.unlocked_at ? '已解锁' : '未达成' }}</span>
    </div>
  </div>

  <!-- 考证成功：技能解锁详情 -->
  <Transition name="modal">
    <div v-if="unlocked" class="modal-mask" @click.self="unlocked = null">
      <div class="modal-card">
        <button class="modal-close" @click="unlocked = null" aria-label="关闭">×</button>
        <div class="modal-hero">
          <div class="modal-hero-icon">📜</div>
          <div>
            <h2 class="modal-title">技能解锁！</h2>
            <div class="modal-sub">考下【{{ unlocked.name }}】· {{ unlocked.skill }}</div>
          </div>
        </div>
        <div class="modal-body">
          <div class="modal-sec">
            <div class="sec-h">✨ 技能描述</div>
            <div class="formula" style="font-size:13px;line-height:1.8;color:var(--ink)">{{ unlocked.skill_desc }}</div>
            <div class="hint">主动技在战斗中按「口才」决定的概率触发，伤害 ×1.5 并追加该功法对应属性的加成伤害（见上方搭配图例）；被动技常驻生效、计入战力分。</div>
          </div>
          <div v-if="unlocked.job" class="modal-sec">
            <div class="sec-h">🧭 职业方向</div>
            <div class="hint">入门证到手，职业方向已顺势长成：<b>{{ unlocked.job }}</b></div>
          </div>
        </div>
        <div class="modal-actions">
          <button class="btn primary" @click="unlocked = null">收下功法</button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.scale-box { background: #fffdf9; border: 1px dashed var(--line); border-radius: 12px; padding: 10px 12px; margin-bottom: 12px; }
.scale-title { font-weight: 800; font-size: 13px; margin-bottom: 4px; }
.scale-row { display: flex; align-items: flex-start; gap: 8px; padding: 5px 0; border-top: 1px dashed var(--line); }
.scale-row:first-of-type { border-top: none; }
.scale-attr { flex: none; font-weight: 800; font-size: 12px; color: var(--accent); min-width: 44px; margin-top: 3px; }
.scale-certs { display: flex; flex-wrap: wrap; gap: 5px; flex: 1; }
.scale-chip { font-size: 11px; background: #f6f2ee; border: 1px solid var(--line); border-radius: 14px; padding: 2px 8px; color: var(--ink-soft); }
.scale-chip.got { background: #eef7ef; border-color: var(--green); color: var(--green); font-weight: 600; }
.scale-chip small { margin-left: 3px; opacity: .75; }
.scale-tip { flex: none; font-size: 10px; color: var(--ink-soft); max-width: 170px; text-align: right; margin-top: 3px; }
@media (max-width: 560px) { .scale-tip { display: none; } }
</style>
