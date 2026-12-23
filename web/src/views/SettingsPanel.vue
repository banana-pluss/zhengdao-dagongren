<script setup>
import { computed, ref } from 'vue'
import { useGameStore } from '../stores/game'
import { clearToken } from '../api'
import { useRouter } from 'vue-router'
const store = useGameStore()
const router = useRouter()
const gender = ref(store.state.gender)
async function saveGender() { await store.act('setGender', [gender.value]) }
function logout() { store.logout(); router.push('/') }
const seed = computed(() => store.state.seed)
</script>

<template>
  <div class="panel">
    <h2>⚙️ 设置</h2>
    <div class="hint">性别纯外观、零数值差异；想改才改，不构成开局门槛</div>
    <div class="field">
      <label>称谓（仅文案）</label>
      <select v-model.number="gender" style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--line)" @change="saveGender">
        <option :value="0">随机</option>
        <option :value="1">男</option>
        <option :value="2">女</option>
      </select>
    </div>
    <div class="hint" style="margin-top:16px">随机种子（可复现、可分享给道友对比命格）：</div>
    <div style="font-family:monospace;font-size:12px;background:#faf3ec;padding:10px;border-radius:8px;word-break:break-all">{{ seed }}</div>
    <button class="btn ghost" style="margin-top:20px" @click="logout">退出登录</button>
  </div>
  <div class="panel">
    <h2>🙈 伪装模式</h2>
    <div class="hint">按空格键一键切换到伪装界面（0.2秒），再按一次返回。只换界面，不影响游戏进度。</div>
    <button class="btn ghost" @click="store.disguise = true; router.push('/disguise')">切到伪装模式 ›</button>
  </div>
</template>
