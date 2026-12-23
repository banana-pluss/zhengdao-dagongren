<script setup>
import { computed } from 'vue'
const props = defineProps({ result: { type: Object, default: null } })
const emit = defineEmits(['close'])

const r = computed(() => props.result)
const battle = computed(() => r.value?.result || null)
const hpMePct = computed(() => battle.value ? Math.max(0, Math.min(100, battle.value.hp_me / battle.value.hp_me_max * 100)) : 0)
const hpFoePct = computed(() => battle.value ? Math.max(0, Math.min(100, battle.value.hp_foe / battle.value.hp_foe_max * 100)) : 0)

// 逐回合统计：普攻 / 技能 / 暴击 / 闪避
const stat = computed(() => {
  const rounds = battle.value?.rounds || []
  const c = { me: { hit: 0, skill: 0, crit: 0, dodge: 0, dmg: 0 }, foe: { hit: 0, skill: 0, crit: 0, dodge: 0, dmg: 0 } }
  for (const h of rounds) {
    const box = c[h.side]
    box[h.type]++
    box.dmg += h.dmg || 0
  }
  return c
})
</script>

<template>
  <Transition name="modal">
    <div v-if="r" class="modal-mask" @click.self="emit('close')">
      <div class="modal-card">
        <button class="modal-close" @click="emit('close')" aria-label="关闭">×</button>

        <div class="modal-hero">
          <div class="modal-hero-icon">{{ r.win ? '🏆' : '🛡️' }}</div>
          <div>
            <h2 class="modal-title">{{ r.win ? '打赢了！' : '不敌对手' }} <span :class="r.win ? 'tag green' : 'tag'">{{ r.win ? '胜' : '负' }}</span></h2>
            <div class="modal-sub">{{ r.zone }} · 镇守【{{ r.guardian }}】<span v-if="r.difficulty" class="tag gold">{{ r.difficulty }}难度</span> · {{ battle?.rounds_count || 0 }} 回合</div>
          </div>
        </div>

        <div class="modal-body">
          <div class="modal-sec">
            <div class="sec-h">✨ 本场结算</div>
            <div class="reward-grid">
              <div class="reward-box win">
                <div class="rk">修为</div>
                <div class="rv">+{{ r.exp }} <small>修为</small></div>
                <div class="rd">消耗精力 {{ r.energy_cost }}</div>
              </div>
              <div class="reward-box lose">
                <div class="rk">材料掉落</div>
                <div class="rv" style="font-size:18px;margin:8px 0">{{ r.drop || '无' }}</div>
                <div class="rd">{{ r.drop ? '已收入行囊' : '本场没掉' }}</div>
              </div>
            </div>
          </div>

          <div v-if="battle" class="modal-sec">
            <div class="sec-h">📜 战斗详情 · 逐回合战报</div>
            <div class="replay-hp">
              <div class="rhp-line"><span>我·血量</span><div class="rhp-bar"><i :style="{width: hpMePct + '%'}"></i></div><b>{{ battle.hp_me }}/{{ battle.hp_me_max }}</b></div>
              <div class="rhp-line foe"><span>敌·血量</span><div class="rhp-bar"><i :style="{width: hpFoePct + '%'}"></i></div><b>{{ battle.hp_foe }}/{{ battle.hp_foe_max }}</b></div>
            </div>
            <div class="hp-note">
              血量（HP）就是血条：血量 = 100 + 体力×10 + 等级×5，<b>谁的血先被打空谁就输</b>。这一刀伤害 = （武器攻击 + 专业×1.2 + 等级×2）× 随机0.9~1.1，技能再 ×1.5 并追加功法属性伤害（各证吃专业/体力/精力/口才/运气，暴击时同样 ×1.6），最后减去对方防御，保底 1 点。
            </div>
            <div class="dmg-legend">
              <span class="lg lg-hit">⚔ 普攻</span>
              <span class="lg lg-skill">✨ 技能 ×1.5+属性加成（口才触发）</span>
              <span class="lg lg-crit">💥 暴击 ×1.6（运气触发）</span>
              <span class="lg lg-dodge">💨 闪避 0 伤害（精力）</span>
            </div>
            <div class="replay-timeline">
              <div v-for="(h, i) in battle.rounds" :key="i" class="replay-row" :class="h.side">
                <span class="replay-round">R{{ h.round }}</span>
                <span class="replay-who">{{ h.side === 'me' ? '我' : '敌' }}</span>
                <span class="replay-text" :class="'rt-' + h.type">{{ h.text }}</span>
                <span class="replay-dmg" :class="h.dmg > 0 ? 'dmg' : ''">{{ h.dmg > 0 ? '-'+h.dmg : '闪避' }}</span>
              </div>
            </div>
            <div class="battle-tally">
              <span>我方出手 {{ stat.me.hit + stat.me.skill + stat.me.crit + stat.me.dodge }} 次：技能 {{ stat.me.skill }} · 暴击 {{ stat.me.crit }} · 被闪 {{ stat.me.dodge }} · 总输出 {{ stat.me.dmg }}</span>
              <span>敌方出手 {{ stat.foe.hit + stat.foe.skill + stat.foe.crit + stat.foe.dodge }} 次：总输出 {{ stat.foe.dmg }}</span>
            </div>
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn primary" @click="emit('close')">收下战报</button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.hp-note { font-size: 11px; line-height: 1.8; color: var(--ink-soft); background: #fffdf9; border: 1px dashed var(--line); border-radius: 10px; padding: 8px 12px; margin: 4px 0 10px; }
.hp-note b { color: var(--red); }
.dmg-legend { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
.lg { font-size: 11px; padding: 3px 9px; border-radius: 20px; background: #fffdf9; border: 1px solid var(--line); color: var(--ink-soft); }
.lg-skill { color: var(--accent-2); font-weight: 700; }
.lg-crit { color: var(--red); font-weight: 700; }
.lg-dodge { color: var(--green); }
.battle-tally { display: flex; flex-direction: column; gap: 3px; border-top: 1px dashed var(--line); margin-top: 8px; padding-top: 8px; font-size: 11px; color: var(--ink-soft); }
</style>
