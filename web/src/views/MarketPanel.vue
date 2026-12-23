<script setup>
import { onMounted, ref, computed, watch } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const itemType = ref('material')
const itemRef = ref('')
const available = computed(()=>(store.state?.tradeable || []).filter(i=>i.item_type===itemType.value))
watch(available, rows=>{
  if(!rows.some(i=>i.item_ref===itemRef.value)) itemRef.value=rows[0]?.item_ref||''
},{immediate:true})
const price = ref(50)
onMounted(() => store.refresh('market'))

async function list() {
  const r = await store.act('marketList', [{ item_type: itemType.value, item_ref: itemRef.value, quantity: 1, price: Number(price.value) }])
  if (r) await store.refresh('market')
}
async function buy(id) {
  const r = await store.act('marketBuy', [id])
  if (r) { await store.refresh('market'); await store.loadMe() }
}
async function cancel(id) {
  if (await store.act('marketCancel', [id])) await store.refresh('market')
}
</script>

<template>
  <div class="panel">
    <h2>🏪 跳蚤市场（玩家间买卖）</h2>
    <div class="hint">多余装备/材料挂单换绩效，用绩效点结算，抽 5% 手续费回收货币 · 禁交易命格/资质/证书</div>
    <div class="grid3" style="align-items:end;margin-bottom:16px">
      <div class="field" style="margin:0">
        <label>物品类型</label>
        <select v-model="itemType" style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--line)">
          <option value="material">材料</option>
          <option value="equipment">装备</option>
          <option value="appearance">外观</option>
        </select>
      </div>
      <div class="field" style="margin:0">
        <label>持有物品</label>
        <select v-model="itemRef" style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--line)">
          <option v-if="!available.length" value="">暂无可交易物品</option>
          <option v-for="item in available" :key="item.item_ref" :value="item.item_ref">{{item.name}} ×{{item.qty}}</option>
        </select>
      </div>
      <div class="field" style="margin:0">
        <label>价格（绩效）</label>
        <input v-model.number="price" type="number" min="1" />
      </div>
    </div>
    <button class="btn" @click="list" :disabled="!itemRef || price < 1">挂单</button>

    <h2 style="margin-top:24px;font-size:15px">在售列表</h2>
    <div v-if="!store.market.length" class="empty">市场冷清，来挂第一单吧 🏪</div>
    <div v-for="m in store.market" :key="m.id" class="item-row">
      <div class="item-emoji">📦</div>
      <div class="item-main">
        <div class="item-title">{{ m.item_name || m.item_ref }} ×{{ m.quantity }}</div>
        <div class="item-desc">{{ m.seller_name }} 挂单 · {{ { material:'材料', equipment:'装备', appearance:'外观' }[m.item_type] || m.item_type }}</div>
      </div>
      <div style="font-weight:800;color:var(--gold);margin-right:10px">{{ m.price }} 绩效</div>
      <button v-if="m.seller_id === store.state.id" class="btn small ghost" @click="cancel(m.id)">撤单</button>
      <button v-else class="btn small" @click="buy(m.id)">买下</button>
    </div>
  </div>
</template>
