<script setup>
import { onMounted, ref } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const currentEp = ref('')
onMounted(() => store.refresh('story'))

async function advance(code) {
  const r = await store.act('advanceStory', [code])
  if (r) { currentEp.value = `第${r.ep_no}幕：${r.text}`; await store.refresh('story') }
}
</script>

<template>
  <div class="panel">
    <h2>📖 江湖轶事（剧情连载）</h2>
    <div class="hint">线性连载，按天推进，不用选分支 · 持续上线就能追完，不会错过内容</div>
    <div v-if="currentEp" class="destiny-card" style="margin-bottom:16px">{{ currentEp }}</div>
    <div v-for="a in store.story" :key="a.code" class="panel" style="box-shadow:none;background:#fffdf9">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
        <h2 style="margin:0">{{ a.title }}</h2>
        <span class="tag">已解锁 {{ a.unlocked }}/{{ a.episodes.length }} 幕</span>
        <button class="btn small" style="margin-left:auto" @click="advance(a.code)">追下一幕 ›</button>
      </div>
      <div v-for="ep in a.episodes" :key="ep.ep_no" class="item-row">
        <div class="item-emoji">{{ ep.ep_no <= a.unlocked ? '📜' : '🔒' }}</div>
        <div class="item-main">
          <div class="item-title">第{{ ep.ep_no }}幕 · 第{{ ep.day_offset }}天</div>
          <div class="item-desc">{{ ep.ep_no <= a.unlocked ? ep.text : '尚未解锁，继续上线就能追到' }}</div>
        </div>
      </div>
    </div>
  </div>
</template>
