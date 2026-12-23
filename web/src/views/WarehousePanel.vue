<script setup>
import { ref, onMounted } from 'vue'
import { useGameStore } from '../stores/game'
import { api } from '../api'

const store = useGameStore()
const data = ref({ materials: [], items: [], equips: [], listings: [] })
const msg = ref('')
const err = ref('')
// 挂单表单状态：key 为 item_type:item_ref
const formKey = ref('')
const formQty = ref(1)
const formPrice = ref(50)
const busy = ref(false)

const RARITY = { 1: '地摊货', 2: '正品', 3: '定制款', 4: '传说' }
const TYPE_CN = { material: '材料', equipment: '法宝', appearance: '外观' }
const EMOJI = { material: '🧾', equipment: '🗡️', appearance: '🎩' }

async function load() {
  try { data.value = await api.warehouse() } catch (e) { err.value = e.message }
}
onMounted(() => { load(); store.refresh('market') })

function openForm(type, ref_, maxQty) {
  formKey.value = `${type}:${ref_}`
  formQty.value = 1
  formPrice.value = 50
  formMax.value = maxQty
}
const formMax = ref(1)

function closeForm() { formKey.value = '' }

async function submitList(type, ref_) {
  if (busy.value) return
  busy.value = true; err.value = ''; msg.value = ''
  try {
    const r = await api.marketList({ item_type: type, item_ref: ref_, quantity: Number(formQty.value), price: Number(formPrice.value) })
    msg.value = r.msg || '已挂单'
    formKey.value = ''
    await load()
    await store.refresh('market')
  } catch (e) { err.value = e.message } finally { busy.value = false }
}

async function cancel(id) {
  if (busy.value) return
  busy.value = true; err.value = ''; msg.value = ''
  try {
    const r = await api.marketCancel(id)
    msg.value = r.msg || '已撤单'
    await load()
    await store.refresh('market')
  } catch (e) { err.value = e.message } finally { busy.value = false }
}

function flash() {
  setTimeout(() => { msg.value = ''; err.value = '' }, 3000)
}
</script>

<template>
  <div class="panel">
    <h2>📦 材料仓库</h2>
    <div class="hint">全部家当都在这里 · 上跳蚤市场拍卖请在此统一挂单，成交收 5% 手续费 · 禁交易的东西会标出来</div>

    <div v-if="msg" class="flash-ok">{{ msg }}</div>
    <div v-if="err" class="flash-err">{{ err }}</div>

    <!-- 我的在售挂单 -->
    <h3 class="sec">🏷️ 在售中（{{ data.listings.length }} 单）</h3>
    <div v-if="!data.listings.length" class="empty">还没有挂单，挑点存货卖了吧</div>
    <div v-for="l in data.listings" :key="l.id" class="wh-row">
      <div class="wh-emoji">{{ EMOJI[l.item_type] || '📦' }}</div>
      <div class="wh-main">
        <div class="wh-title">{{ l.item_name || l.item_ref }} ×{{ l.quantity }}</div>
        <div class="wh-desc">{{ TYPE_CN[l.item_type] }} · 挂单价 {{ l.price }} 绩效</div>
      </div>
      <button class="btn small ghost" @click="cancel(l.id)">撤单</button>
    </div>

    <!-- 材料 -->
    <h3 class="sec">🧾 材料（{{ data.materials.length }} 种）</h3>
    <div v-if="!data.materials.length" class="empty">仓库空空，去场所打一场就有掉落</div>
    <template v-for="m in data.materials" :key="'m' + m.code">
      <div class="wh-row">
        <div class="wh-emoji">🧾</div>
        <div class="wh-main">
          <div class="wh-title">{{ m.name }} <span class="wh-qty">×{{ m.qty }}</span></div>
          <div class="wh-desc">{{ m.desc_text }}</div>
        </div>
        <span v-if="!m.is_tradeable" class="wh-tag no">禁交易</span>
        <button v-else class="btn small" @click="formKey === `material:${m.code}` ? closeForm() : openForm('material', m.code, m.qty)">
          {{ formKey === `material:${m.code}` ? '收起' : '挂单' }}
        </button>
      </div>
      <div v-if="formKey === `material:${m.code}`" class="list-form">
        <label>数量 <input v-model.number="formQty" type="number" min="1" :max="formMax" /></label>
        <label>单价（绩效）<input v-model.number="formPrice" type="number" min="1" /></label>
        <button class="btn small" :disabled="busy || formQty < 1 || formQty > formMax || formPrice < 1" @click="submitList('material', m.code)">确认挂单</button>
        <span class="lf-note">库存 {{ formMax }}，最多可挂 {{ formMax }} 件</span>
      </div>
    </template>

    <!-- 外观 -->
    <h3 class="sec">🎩 外观（{{ data.items.length }} 种）</h3>
    <div v-if="!data.items.length" class="empty">还没有收藏外观</div>
    <template v-for="i in data.items" :key="'i' + i.code">
      <div class="wh-row">
        <div class="wh-emoji">🎩</div>
        <div class="wh-main">
          <div class="wh-title">{{ i.name }} <span class="wh-qty">×{{ i.qty }}</span></div>
          <div class="wh-desc">{{ i.desc_text }}</div>
        </div>
        <span v-if="!i.is_tradeable" class="wh-tag no">禁交易</span>
        <button v-else class="btn small" @click="formKey === `appearance:${i.code}` ? closeForm() : openForm('appearance', i.code, i.qty)">
          {{ formKey === `appearance:${i.code}` ? '收起' : '挂单' }}
        </button>
      </div>
      <div v-if="formKey === `appearance:${i.code}`" class="list-form">
        <label>数量 <input v-model.number="formQty" type="number" min="1" :max="formMax" /></label>
        <label>单价（绩效）<input v-model.number="formPrice" type="number" min="1" /></label>
        <button class="btn small" :disabled="busy || formQty < 1 || formQty > formMax || formPrice < 1" @click="submitList('appearance', i.code)">确认挂单</button>
        <span class="lf-note">库存 {{ formMax }}，最多可挂 {{ formMax }} 件</span>
      </div>
    </template>

    <!-- 未装备法宝 -->
    <h3 class="sec">🗡️ 未装备法宝（{{ data.equips.length }} 件）</h3>
    <div v-if="!data.equips.length" class="empty">没有闲置法宝（穿戴中的不在此列，也不可交易）</div>
    <div v-for="e in data.equips" :key="'e' + e.id" class="wh-row">
      <div class="wh-emoji">🗡️</div>
      <div class="wh-main">
        <div class="wh-title">{{ e.name }}{{ e.forge_level ? ` +${e.forge_level}` : '' }}</div>
        <div class="wh-desc">{{ RARITY[e.rarity] }} · 攻击 {{ e.base_attack }}{{ e.forge_level ? `（锻造后实际更高）` : '' }}</div>
      </div>
      <button class="btn small" @click="formKey === `equipment:${e.id}` ? closeForm() : openForm('equipment', String(e.id), 1)">
        {{ formKey === `equipment:${e.id}` ? '收起' : '挂单' }}
      </button>
      <div v-if="formKey === `equipment:${e.id}`" class="list-form" style="flex-basis:100%">
        <label>单价（绩效）<input v-model.number="formPrice" type="number" min="1" /></label>
        <button class="btn small" :disabled="busy || formPrice < 1" @click="submitList('equipment', String(e.id))">确认挂单</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sec { margin: 20px 0 10px; font-size: 14px; }
.flash-ok { background: #f2faf6; color: var(--green); border: 1px solid var(--green); border-radius: 10px; padding: 8px 12px; font-size: 13px; margin-bottom: 10px; }
.flash-err { background: #fdf2f0; color: var(--red); border: 1px solid var(--red); border-radius: 10px; padding: 8px 12px; font-size: 13px; margin-bottom: 10px; }
.wh-row { display: flex; align-items: center; gap: 12px; padding: 10px 12px; background: #fff; border: 1px solid var(--line); border-radius: 12px; margin-bottom: 8px; flex-wrap: wrap; }
.wh-emoji { font-size: 22px; }
.wh-main { flex: 1; min-width: 0; }
.wh-title { font-weight: 700; font-size: 14px; }
.wh-qty { color: var(--gold); margin-left: 4px; }
.wh-desc { font-size: 12px; color: #a8998a; margin-top: 2px; }
.wh-tag { font-size: 11px; border-radius: 8px; padding: 3px 8px; white-space: nowrap; }
.wh-tag.no { background: #fdf2f0; color: var(--red); }
.list-form { flex-basis: 100%; display: flex; align-items: center; gap: 14px; background: #faf3ec; border-radius: 10px; padding: 8px 12px; font-size: 13px; }
.list-form label { display: flex; align-items: center; gap: 6px; }
.list-form input { width: 90px; padding: 6px 8px; border: 1px solid var(--line); border-radius: 8px; }
.lf-note { color: #b5a89c; font-size: 12px; }
</style>
