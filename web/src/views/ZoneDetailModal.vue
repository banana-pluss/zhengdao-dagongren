<script setup>
import { computed, ref, watch } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
const props = defineProps({
  zone: { type: Object, default: null },
  difficulty: { type: String, default: 'normal' },
})
const emit = defineEmits(['close', 'fight'])

const DIFFS = [
  { key: 'easy', cn: '简单', desc: '心魔弱 20% · 修为×0.7' },
  { key: 'normal', cn: '普通', desc: '标准强度 · 修为×1.0' },
  { key: 'hard', cn: '困难', desc: '心魔强 25% · 修为×1.6 · 赢了双倍掉落' },
]
const diffExpMul = { easy: 0.7, normal: 1.0, hard: 1.6 }
const selDiff = ref(props.difficulty || 'normal')
watch(() => props.difficulty, v => { selDiff.value = v || 'normal' })

const s = computed(() => store.state)
const level = computed(() => s.value.level)
const attrs = computed(() => s.value.attrs || {})
const energy = computed(() => s.value.current_energy)
const cost = computed(() => props.zone?.energy_cost || 20)
const canFight = computed(() => props.zone && energy.value >= cost.value)

// 已装备武器（与后端 battle 接口取法一致：is_equipped=1 的第一件）
// 实际攻击 = 基础攻击 + 锻造加成（稀有度 1/2/3/4 每级 +4/+6/+10/+15，与后端一致）
const FORGE_PER = { 1: 4, 2: 6, 3: 10, 4: 15 }
const equipped = computed(() => (s.value.equips || []).find(e => e.is_equipped))
const weaponAtk = computed(() => {
  if (!equipped.value) return 5
  const per = FORGE_PER[equipped.value.rarity] || 4
  return equipped.value.base_attack + per * (equipped.value.forge_level || 0)
})
const weaponName = computed(() => {
  if (!equipped.value) return '巴掌（徒手）'
  return equipped.value.name + (equipped.value.forge_level ? `+${equipped.value.forge_level}` : '')
})

// 五维 → 战斗属性（与后端 game.combat_stats 完全一致）
const atk = computed(() => Math.max(10, Math.round(weaponAtk.value + (attrs.value.profession || 0) * 1.2 + level.value * 2)))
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

// 预计修为（胜负系数 + 越级系数 + 难度系数，战力只做软折扣，不参与定胜负）
const zoneFactor = computed(() => props.zone?.exp_factor || 45)
const winExp = computed(() => Math.round(zoneFactor.value * level.value * diffExpMul[selDiff.value]))
const loseExp = computed(() => Math.round(zoneFactor.value * level.value * 0.6 * diffExpMul[selDiff.value]))

// 一刀伤害组合链路（与后端 _one_hit 完全一致，逐步代入你的真实数值）
const pr = computed(() => attrs.value.profession || 0)
const comboSteps = computed(() => [
  { t: `基础攻击 = 武器 ${weaponAtk.value} + 专业 ${pr.value}×1.2 + 等级 ${level.value}×2 = ${atk.value}`, k: 'base' },
  { t: `× 0.9~1.1 随机浮动（每次出手都略有抖动）`, k: 'roll' },
  { t: `技能触发：${skillRate}% 概率（口才决定）→ 伤害 ×1.5 + 功法属性加成（各证吃不同属性：专业/体力/精力/口才/运气，见功法秘籍）`, k: 'skill' },
  { t: `暴击触发：${critRate}% 概率（运气决定）→ 伤害 ×1.6，可与技能叠加成 ×2.4`, k: 'crit' },
  { t: `− 对方防御 ${eDef.value}（心魔），最低保底 1 点`, k: 'def' },
])

// 五维对战斗的贡献（与 combat_stats 一一对应）
const attrRows = computed(() => [
  { key: '体力', v: attrs.value.stamina, effect: `血量(HP) +10/点 → ${hpMax.value}；防御 +0.4/点`, color: '#e5484d' },
  { key: '精力', v: attrs.value.energy, effect: `闪避 +0.6%/点 → ${dodgeRate}%；防御 +0.2/点；也是进场门票`, color: '#3fae7a' },
  { key: '口才', v: attrs.value.eloquence, effect: `技能触发率 +1%/点 → ${skillRate}%（上限 60%）`, color: '#7c5cff' },
  { key: '专业', v: pr.value, effect: `攻击 +1.2/点，和武器一起决定打多疼 → 攻击 ${atk.value}`, color: '#f5a623' },
  { key: '运气', v: attrs.value.luck, effect: `暴击率 +0.8%/点 → ${critRate}%（上限 50%）`, color: '#ff7a45' },
])

function onFight() { emit('fight', props.zone, selDiff.value) }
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
              <li><b>回合制真打</b>：你和心魔各有<b>血量（HP，就是血条，谁的血先被打空谁就输）</b>，你一刀我一刀轮流出手，不是比战力数字大小。</li>
              <li><b>血量(HP) = 100 + 体力×10 + 等级×5</b>。你现在：血量 {{ hpMax }}，心魔（Lv.{{ zone.min_level }} 生成）：血量 {{ eHp }}。</li>
              <li>每一刀伤害 = <b>你的攻击 − 对方防御</b>（最低保底 1 点），由武器、专业、等级组合出来，下面有完整算式。</li>
              <li>战斗逐回合播报，每一刀、每次技能和暴击都看得见——像看一场 Q 宠对战。</li>
            </ol>
          </div>

          <!-- 一刀伤害组合链路 -->
          <div class="modal-sec">
            <div class="sec-h">🧮 一刀伤害是怎么组合出来的（按你的真实数值）</div>
            <div class="combo-chain">
              <div v-for="(st, i) in comboSteps" :key="i" class="combo-step">
                <span class="combo-idx">{{ i + 1 }}</span>
                <span class="combo-text" :class="'ck-' + st.k">{{ st.t }}</span>
              </div>
            </div>
            <div class="hint">你的攻击 {{ atk }} 由【{{ weaponName }}】({{ weaponAtk }}) + 专业 + 等级组成；技能、暴击是乘法叠加，对方防御最后做减法。想打得更快：换更高级武器、堆专业、考证解锁主动技能。</div>
          </div>

          <!-- 五维参与战斗 -->
          <div class="modal-sec">
            <div class="sec-h">📈 你的五维各管什么</div>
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
              <div class="vs-row"><span>血量(HP)</span><b>{{ hpMax }}</b><b>{{ eHp }}</b></div>
              <div class="vs-row"><span>攻击</span><b class="good">{{ atk }}</b><b>{{ eAtk }}</b></div>
              <div class="vs-row"><span>防御</span><b>{{ def }}</b><b>{{ eDef }}</b></div>
              <div class="vs-row"><span>暴击 / 闪避</span><b>{{ critRate }}% / {{ dodgeRate }}%</b><b>低 / 低</b></div>
              <div class="vs-note">心魔按本场所门槛 Lv.{{ zone.min_level }} 生成；同级养成稳赢，装备/技能越好打得越快</div>
            </div>
          </div>

          <!-- 难度选择 -->
          <div class="modal-sec">
            <div class="sec-h">🎚️ 选择难度</div>
            <div class="diff-grid">
              <button v-for="d in DIFFS" :key="d.key" class="diff-opt" :class="{ sel: selDiff === d.key }" @click="selDiff = d.key">
                <b>{{ d.cn }}</b><small>{{ d.desc }}</small>
              </button>
            </div>
          </div>

          <!-- 修为结算 -->
          <div class="modal-sec">
            <div class="sec-h">✨ 修为怎么算？<span class="tag purple">唯一升级来源</span></div>
            <div class="formula">修为 = 场所系数 {{ zoneFactor }} × 等级 {{ level }} × 胜负系数 × 难度系数（{{ DIFFS.find(d => d.key === selDiff)?.cn }} ×{{ diffExpMul[selDiff] }}）</div>
            <div class="reward-grid">
              <div class="reward-box win">
                <div class="rk">打赢了</div>
                <div class="rv">+{{ winExp }} <small>修为</small></div>
                <div class="rd">100% 结算 · 必掉 {{ zone.drop_material_name || zone.drop_material_code }}<template v-if="selDiff === 'hard'">（×2）</template></div>
              </div>
              <div class="reward-box lose">
                <div class="rk">打输了</div>
                <div class="rv">+{{ loseExp }} <small>修为</small></div>
                <div class="rd">60% 结算 · {{ selDiff === 'hard' ? '70%' : selDiff === 'easy' ? '40%' : '50%' }} 概率掉材料</div>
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
            {{ canFight ? (s.is_test_account ? `⚔️ 开打（${DIFFS.find(d => d.key === selDiff)?.cn}）· 无限精力随便打` : `⚔️ 开打（${DIFFS.find(d => d.key === selDiff)?.cn}）· 耗 ${cost} 精力`) : '精力不足，明日 5:00 回满' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.combo-chain { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.combo-step { display: flex; align-items: flex-start; gap: 8px; background: #fffdf9; border: 1px dashed var(--line); border-radius: 10px; padding: 7px 10px; }
.combo-idx { flex: none; width: 18px; height: 18px; border-radius: 50%; background: var(--accent); color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-top: 1px; }
.combo-text { font-size: 12px; line-height: 1.6; color: var(--ink-soft); }
.combo-text.ck-base { color: var(--ink); font-weight: 700; }
.combo-text.ck-skill { color: var(--accent-2); font-weight: 600; }
.combo-text.ck-crit { color: var(--red); font-weight: 600; }
.diff-grid { display: flex; gap: 8px; }
.diff-opt { flex: 1; border: 1px solid var(--line); background: #fffdf9; border-radius: 10px; padding: 8px 10px; cursor: pointer; display: flex; flex-direction: column; gap: 3px; text-align: left; }
.diff-opt b { font-size: 13px; color: var(--ink); }
.diff-opt small { font-size: 10px; color: var(--ink-soft); line-height: 1.5; }
.diff-opt.sel { border-color: var(--accent); background: #fdf3e7; }
.diff-opt.sel b { color: var(--accent); }
</style>
