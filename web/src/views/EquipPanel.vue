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
function owned(eid) { return store.state.equips.find(e => e.equipment_id === eid) }
async function forge(e) { await store.act('forge', [e.id]); await store.loadMe() }
async function equip(e) { await store.act('equip', [e.id]); await store.loadMe() }
</script>

<template>
  <div class="panel">
    <h2>🎒 法宝仓库</h2>
    <div class="hint">确定性锻造（材料+绩效，稳稳升级不赌脸）· 武器熟练度用得越久越强</div>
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
        <div class="item-desc">攻击 {{ e.base_attack }} · {{ e.lore_text }}</div>
        <div v-if="owned(e.id)" class="item-desc">锻造 +{{ owned(e.id).forge_level }} · 熟练度 {{ owned(e.id).proficiency }} 场</div>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">
        <button v-if="owned(e.id)" class="btn small ghost" @click="equip(owned(e.id).id)">装备</button>
        <button v-if="owned(e.id) && e.forge_material" class="btn small" @click="forge(e)">锻造 {{ e.forge_cost }}</button>
        <span v-else-if="!owned(e.id)" class="tag">未拥有</span>
      </div>
    </div>
    <div class="hint" style="margin-top:14px">💡 顶级装备需副本材料（心魔碎片），绩效点买不到——刷钱无法通关。</div>
  </div>
</template>
