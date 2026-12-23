<script setup>
import { onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
onMounted(() => store.refresh('ledger'))
</script>

<template>
  <div class="panel">
    <h2>📜 修为台账</h2>
    <div class="hint">你每一次上线，这里都在悄悄变长——这就是成长可视化</div>
    <div v-if="store.ledger" class="grid3">
      <div class="stat-box"><div class="k">角色</div><div class="v" style="font-size:15px">{{ store.ledger.角色名 }}</div></div>
      <div class="stat-box"><div class="k">命格</div><div class="v" style="font-size:15px">{{ store.ledger.命格 }}</div></div>
      <div class="stat-box"><div class="k">修为等级</div><div class="v">Lv.{{ store.ledger.修为等级 }}</div></div>
      <div class="stat-box"><div class="k">当前境界</div><div class="v" style="font-size:15px">{{ store.ledger.境界 }}</div></div>
      <div class="stat-box"><div class="k">职业方向</div><div class="v" style="font-size:15px">{{ store.ledger.职业方向 || '实习打工人' }}</div></div>
      <div class="stat-box"><div class="k">战力</div><div class="v">{{ store.ledger.战力 }}</div></div>
      <div class="stat-box"><div class="k">功法（证书）</div><div class="v">{{ store.ledger.证书数 }}</div></div>
      <div class="stat-box"><div class="k">天赋</div><div class="v">{{ store.ledger.天赋数 }}</div></div>
      <div class="stat-box"><div class="k">总熟练度</div><div class="v">{{ store.ledger.总熟练度 }}</div></div>
      <div class="stat-box"><div class="k">绩效</div><div class="v">{{ store.ledger.绩效 }}</div></div>
      <div class="stat-box"><div class="k">声望</div><div class="v">{{ store.ledger.声望 }}</div></div>
      <div class="stat-box"><div class="k">累计登录</div><div class="v">{{ store.ledger.累计登录天数 }}天</div></div>
    </div>

    <h2 style="margin-top:24px">🏆 战力榜（养得更快的在那儿）</h2>
    <div class="hint">点开看看，别人的号跟你长得不一样——这就是命格与培养的差异</div>
    <div v-if="!store.leaderboard.length" class="empty">加载中…</div>
    <div v-for="(p, i) in store.leaderboard" :key="p.name" class="item-row">
      <div class="item-emoji">{{ i < 3 ? ['🥇','🥈','🥉'][i] : '·' }}</div>
      <div class="item-main">
        <div class="item-title">{{ p.name }} <span class="tag">{{ p.destiny_code }}</span></div>
        <div class="item-desc">Lv.{{ p.level }} · 声望 {{ p.reputation }}</div>
      </div>
      <div style="font-weight:800;color:var(--red)">{{ p.power_score }} 战力</div>
    </div>
  </div>
</template>
