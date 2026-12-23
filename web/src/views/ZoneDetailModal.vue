<script setup>
import { computed } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const props = defineProps({ zone: { type: Object, default: null } })
const emit = defineEmits(['close', 'fight'])

const s = computed(() => store.state)
const level = computed(() => s.value.level)
const attrs = computed(() => s.value.attrs || {})
const energy = computed(() => s.value.current_energy)
const cost = computed(() => props.zone?.energy_cost || 20)
const canFight = computed(() => props.zone && energy.value >= cost.value)

// 五维 → 战斗属性（与后端 game.combat_stats 一致）
const atk = computed(() => {
  const a = attrs.value, w = 5 // 弹框用默认武器估算，实战以装备为准
  return Math.max(10, Math.round(w + (a.profession || 0) * 1.2 + level.value * 2))
})
const def = computed(() => Math.round((attrs.value.stamina || 0) * 0.4 + (attrs.value.energy || 0) * 0.2))
const hpMax = computed(() => 100 + (attrs.value.stamina || 0) * 10 + level.value * 5)
const critRate = computed(() => Math.min(50, 5 + (attrs.value.luck || 0) * 0.8).toFixed(0))
const dodgeRate = computed(() => Math.min(35, 2 + (attrs.value.energy || 0) * 0.6).toFixed(0))
const skillRate = computed(() => Math.min(60, 15 + (attrs.value.eloquence || 0) * 1).toFixed(0))

// 心魔属性（按场所门槛等级生成，与后端 enemy_stats 一致）
const zlvl = computed(() => props.zone?.min_level || 1)
const eBase = computed(() => 6 + Math.round(zlvl.value * 1.3))
const eAtk = computed(() => Math.max(10, Math.round(Math.round((45 / 3 + zlvl.value) * 0.7) + eBase.value * 1.2 + zlvl.value * 2)))
const eHp = computed(() => 100 + eBase.value * 10 + zlvl.value * 5)
const eDef = computed(() => Math.round(eBase.value * 0.4 + Math.max(1, eBase.value - 2) * 0.2))

// 预计修为（胜负系数 + 越级系数，战力只做软折扣，不参与定胜负）
const zoneFactor = computed(() => props.zone?.exp_factor || 45)
const winExp = computed(() => Math.round(zoneFactor.value * level.value))
const loseExp = computed(() => Math.round(zoneFactor.value * level.value * 0.6))

// 五维对战斗的贡献
const attrRows = computed(() => [
  { key: '体力', v: attrs.value.stamina, effect: `HP ${hpMax.value} · 防御 ${def.value}`, color: '#e5484d' },
  { key: '精力', v: attrs.value.energy, effect: `闪避 ${dodgeRate.value}%`, color: '#3fae7a' },
  { key: '口才', v: attrs.value.eloquence, effect: `技能触发 ${skillRate.value}%`, color: '#7c5cff' },
  { key: '专业', v: attrs.value.profession, effect: `攻击 ${atk.value}`, color: '#f5a623' },
  { key: '运气', v: attrs.value.luck, effect: `暴击 ${critRate.value}%`, color: '#ff7a45' },
])

function onFight() { emit('fight', props.zone) }
</script>

<template>
  <Transition name="modal">
    <div v-if="zone" class="modal-mask" @click.self="emit('close')">
      <div class="modal-card">
        <button class="modal-close" @click="emit('close')" aria-label="关闭">×</button>

        <div class="modal-hero">
          <div class="modal-hero-icon">⚔️</div>
          <div>
            <h2 class="modal-title">{{ zone.name }}</h2>
            <div class="modal-sub">Lv.{{ zone.min_level }}–{{ zone.max_level }} · 镇守【{{ zone.guardian_name }}】</div>
          </div>
        </div>

        <div class="modal-body">
          <!-- 怎么打 -->
          <div class="modal-sec">
            <div class="sec-h">🗡️ 这一架怎么打？</div>
            <ol class="rule-list">
              <li><b>回合制真打</b>：你和心魔各有血条，轮流出手，<b>谁先把对方血打空谁赢</b>——不是比战力数字大小。</li>
              <li>每回合伤害 = <b>你的攻击 − 对方防御</b>。武器攻击、专业加成直接决定打多疼；体力/精力决定你能扛几下。</li>
              <li>运气决定<b>暴击</b>（×1.6）、精力决定<b>闪避</b>、口才决定<b>技能触发</b>（考下的功法按概率放招，伤害 ×1.5）。</li>
              <li>战斗逐回合播报，你能看到每一刀、每次暴击和技能——像看一场 Q 宠对战。</li>
            </ol>
          </div>

          <!-- 五维参与战斗 -->
          <div class="modal-sec">
            <div class="sec-h">📈 你的五维怎么影响这场架</div>
            <div class="attr-combat-grid">
              <div v-for="row in attrRows" :key="row.key" class="attr-combat">
                <span class="ac-key" :style="{ color: row.color }">{{ row.key }} <b>{{ row.v }}</b></span>
                <span class="ac-effect">→ {{ row.effect }}</span>
              </div>
            </div>
          </div>

          <!-- 双方属性对比 -->
          <div class="modal-sec">
            <div class="sec-h">📊 双方属性对比</div>
            <div class="vs-table">
              <div class="vs-head"><span>属性</span><span>你</span><span>{{ zone.guardian_name }}</span></div>
              <div class="vs-row"><span>血量</span><b>{{ hpMax }}</b><b>{{ eHp }}</b></div>
              <div class="vs-row"><span>攻击</span><b class="good">{{ atk }}</b><b>{{ eAtk }}</b></div>
              <div class="vs-row"><span>防御</span><b>{{ def }}</b><b>{{ eDef }}</b></div>
              <div class="vs-note">心魔按本场所门槛 Lv.{{ zone.min_level }} 生成；同级养成稳赢，装备/技能越好打得越快</div>
            </div>
          </div>

          <!-- 修为结算 -->
          <div class="modal-sec">
            <div class="sec-h">✨ 修为怎么算？<span class="tag purple">唯一升级来源</span></div>
            <div class="formula">修为 = 场所系数 {{ zone.exp_factor }} × 等级 {{ level }} × 胜负系数</div>
            <div class="reward-grid">
              <div class="reward-box win">
                <div class="rk">打赢了</div>
                <div class="rv">+{{ winExp }} <small>修为</small></div>
                <div class="rd">100% 结算 · 必掉 {{ zone.drop_material_code }}</div>
              </div>
              <div class="reward-box lose">
                <div class="rk">打输了</div>
                <div class="rv">+{{ loseExp }} <small>修为</small></div>
                <div class="rd">60% 结算 · 50% 概率掉材料</div>
              </div>
            </div>
          </div>

          <!-- 消耗与提醒 -->
          <div class="modal-sec cost-sec">
            <div class="sec-h">🎒 进场代价</div>
            <div class="cost-row">
              <span>精力消耗 <b>{{ cost }}</b> 点（{{ s.is_test_account ? '测试号无限精力，随便打' : `当前 ${energy} / 每日 5:00 回满` }}）</span>
            </div>
            <div class="hint">想挣声望去「交手实录」PvP，那里同样是真实打斗、但严格 0 修为。</div>
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn ghost" @click="emit('close')">再想想</button>
          <button class="btn primary" :disabled="!canFight" @click="onFight">
            {{ canFight ? (s.is_test_account ? '⚔️ 开打 · 无限精力随便打' : `⚔️ 开打 · 耗 ${cost} 精力`) : '精力不足，明日 5:00 回满' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>
