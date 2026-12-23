<script setup>
import { onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const all = ref([])
onMounted(async () => {
  await Promise.all([store.refresh('certs'), store.refresh('titles')])
  all.value = store.certs
})
const tierName = { 1: '初级', 2: '中级', 3: '高级', 4: '专家' }
function passed(code) { return store.state.certs.find(c => c.cert_code === code && c.status === 1) }
function exam(code) { store.act('exam', [code]).then(() => store.refresh('certs')) }
</script>

<template>
  <div class="panel">
    <h2>📖 功法秘籍（证书路线）</h2>
    <div class="hint">花绩效点一键考证，自动通过、无挂科 · 钱从每日签到攒 · 考下入门证自然长成职业方向</div>
    <div v-if="!all.length" class="empty">加载中…</div>
    <div v-for="c in all" :key="c.code" class="item-row">
      <div class="item-emoji">{{ passed(c.code) ? '✅' : '📕' }}</div>
      <div class="item-main">
        <div class="item-title">{{ c.name }} <span class="tag gold">{{ tierName[c.tier] }}</span> <span v-if="c.is_entry" class="tag green">入门</span></div>
        <div class="item-desc">{{ c.skill_unlock }} · 花费 {{ c.exam_cost }} 绩效</div>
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
</template>
