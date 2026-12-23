import { createRouter, createWebHistory } from 'vue-router'
import GameView from '../views/GameView.vue'
import DisguiseView from '../views/DisguiseView.vue'

const routes = [
  { path: '/', component: GameView },
  { path: '/disguise', component: DisguiseView },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})
router.afterEach(to => {
  document.title = to.path === '/disguise' ? '区域销售费用汇总' : '打工证道台'
})
export default router
