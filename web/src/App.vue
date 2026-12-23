<script setup>
import { onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from './stores/game'

const store = useGameStore()
const router = useRouter()

function onKey(e) {
  // 空格键（非输入时）一键切换伪装模式（文档 §10.3）
  if (e.code === 'Space' && !e.isComposing && !e.repeat && !['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) {
    e.preventDefault()
    router.replace(router.currentRoute.value.path === '/disguise' ? '/' : '/disguise')
  }
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <router-view />
  <transition name="fade">
    <div v-if="store.toast && $route.path !== '/disguise'" class="toast">{{ store.toast }}</div>
  </transition>
</template>

<style>
.fade-enter-active, .fade-leave-active { transition: opacity .2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
