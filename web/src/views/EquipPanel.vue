<script setup>
import { onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const all = ref([])
onMounted(async () => {
  await Promise.all([store.refresh('equipment'), store.loadMe()])
  all.value = store.equipment
})
const rarity = { 1: '地摊货', 2: '正品', 3: '定制', 4: '传说' }
const slotName = { 1: '主武器', 2: '防具', 3: '副武器', 4: '饰品', 5: '座驾' }
// 与后端 game.FORGE_ATK_PER_LEVEL 一致：锻造每级按稀有度固定加攻击
const forgePer = { 1: 4, 2: 6, 3: 10, 4: 15 }
function perLv(e) { return forgePer[e.rarity] || 4 }
function owned(eid) { return store.state.equips.find(e => e.equipment_id === eid) }
function effAtk(e) {
  const o = owned(e.id)
  return e.base_attack + (o ? perLv(e) * o.forge_level : 0)
}
function forgeBonus(e) {
  const o = owned(e.id)
  return o ? perLv(e) * o.forge_level : 0
}
async function forge(e) { await store.act('forge', [e.id]); await store.loadMe() }
async function equip(ceId) { await store.act('equip', [ceId]); await store.loadMe() }
</script>

<template>
  <div class="panel">
    <h2>🎒 法宝仓库</h2>
    <div class="hint">确定性锻造（材料+绩效，稳稳升级不赌脸）· 每锻一级，按稀有度固定加攻击：地摊货 +4 / 正品 +6 / 定制 +10 / 传说 +15</div>
    <div v-if="!all.length" class="empty">加载中…</div>
    <div v-for="e in all" :key="e.id" class="item-row">
      <div class="item-emoji">{{ e.slot === 1 ? '⌨️' : e.slot === 2 ? '🪖' : '🎁' }}</div>
      <div class="item-main">
        <div class="item-title">
          {{ e.name }}
          <span class="tag" :class="{ gold: e.rarity >= 3 }">{{ rarity[e.rarity] }}</span>
          <span class="tag">{{ slotName[e.slot] }}</span>
          <span v-if="owned(e.id)?.is_equipped" class="tag green">装备中</span>
        </div>
        <div class="item-desc">
          攻击 <b>{{ effAtk(e) }}</b>
          <template v-if="owned(e.id)">
            <small>（基础 {{ e.base_attack }} + 锻造+{{ owned(e.id).forge_level }} 加 {{ forgeBonus(e) }}）</small>
          </template>
          <template v-else-if="e.forge_material">
            <small>（基础 {{ e.base_attack }} · 锻造每级 +{{ perLv(e) }}）</small>
          </template>
          · {{ e.lore_text }}
        </div>
        <div v-if="owned(e.id)" class="item-desc">锻造 +{{ owned(e.id).forge_level }}<template v-if="e.forge_material"> · 再锻一级攻击 +{{ perLv(e) }}（攻击 {{ effAtk(e) }} → {{ effAtk(e) + perLv(e) }}）</template> · 熟练度 {{ owned(e.id).proficiency }} 场</div>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">
        <button v-if="owned(e.id)" class="btn small ghost" @click="equip(owned(e.id).id)">装备</button>
        <button v-if="owned(e.id) && e.forge_material" class="btn small" @click="forge(e)">锻造 {{ e.forge_cost }}</button>
        <span v-else-if="!owned(e.id)" class="tag">未拥有</span>
      </div>
    </div>
    <div class="hint" style="margin-top:14px">💡 顶级装备需副本材料（心魔碎片），绩效点买不到——刷钱无法通关 · 武器攻击直接加进每一刀伤害（攻击 = 武器 + 专业×1.2 + 等级×2）。</div>
  </div>
</template>
