<script setup>
import { computed, onMounted } from 'vue'
import { useGameStore } from '../stores/game'
const store = useGameStore()
onMounted(() => { store.refresh('ledger'); store.refresh('certs') })

const attrs = computed(() => store.state?.attrs || {})
const attrNames = { stamina: '体力', energy: '精力', eloquence: '口才', profession: '专业', luck: '运气' }
const tierName = { 1: '初级', 2: '中级', 3: '高级', 4: '专家' }
const rarity = { 1: '地摊货', 2: '正品', 3: '定制', 4: '传说' }
const forgePer = { 1: 4, 2: 6, 3: 10, 4: 15 }

// 当前出战武器（与后端一致：is_equipped=1）
const weapon = computed(() => (store.state?.equips || []).find(e => e.is_equipped) || null)
function perLv(r) { return forgePer[r] || 4 }
function effAtk(e) { return e.base_attack + perLv(e.rarity) * (e.forge_level || 0) }
function wname(e) { return e ? `${e.name}${e.forge_level ? `+${e.forge_level}` : ''}` : '巴掌（徒手）' }

// 已拥有法宝
const ownedEquips = computed(() => store.state?.equips || [])

// 已考功法（带技能描述）
function passed(code) { return !!store.state?.certs?.find(x => x.cert_code === code && x.status === 1) }
const learnedCerts = computed(() => store.certs.filter(c => passed(c.code)))
</script>

<template>
  <div class="panel">
    <h2>🧾 我的家当（装备与功法总览）</h2>
    <div class="hint">你拿到了什么、装备了什么、学了什么功法——都在这一页</div>

    <div v-if="store.logged" class="have-grid">
      <!-- 五维 -->
      <div class="have-sec">
        <div class="have-title">🌟 我的五维</div>
        <div class="attr-chips">
          <span v-for="(cn, key) in attrNames" :key="key" class="attr-chip">{{ cn }} <b>{{ attrs[key] ?? '-' }}</b></span>
        </div>
      </div>

      <!-- 当前出战武器 -->
      <div class="have-sec">
        <div class="have-title">⚔️ 当前出战武器</div>
        <div v-if="weapon" class="weapon-card">
          <div class="wc-name">{{ wname(weapon) }} <span class="tag gold">{{ rarity[weapon.rarity] }}</span></div>
          <div class="wc-atk">实际攻击 <b>{{ effAtk(weapon) }}</b> <small>（基础 {{ weapon.base_attack }}<template v-if="weapon.forge_level"> + 锻造+{{ weapon.forge_level }} 加 {{ perLv(weapon.rarity) * weapon.forge_level }}</template>）</small></div>
        </div>
        <div v-else class="hint">还没装备武器，徒手（攻击 5）——去「法宝仓库」装备一把。</div>
      </div>

      <!-- 已拥有法宝 -->
      <div class="have-sec">
        <div class="have-title">🎒 已拥有法宝（{{ ownedEquips.length }} 件）</div>
        <div class="own-list">
          <div v-for="e in ownedEquips" :key="e.id" class="own-row">
            <span class="own-name">{{ e.name }}<template v-if="e.forge_level">+{{ e.forge_level }}</template></span>
            <span class="tag" :class="{ gold: e.rarity >= 3 }">{{ rarity[e.rarity] }}</span>
            <span class="own-atk">攻击 {{ effAtk(e) }}</span>
            <span v-if="e.is_equipped" class="tag green">装备中</span>
          </div>
          <div v-if="!ownedEquips.length" class="hint">空空如也，一件法宝都没有。</div>
        </div>
      </div>

      <!-- 已考功法 -->
      <div class="have-sec">
        <div class="have-title">📖 已考功法（{{ learnedCerts.length }} 本）</div>
        <div class="cert-list">
          <div v-for="c in learnedCerts" :key="c.code" class="cert-row">
            <span class="cert-name">{{ c.name }}</span>
            <span class="tag gold">{{ tierName[c.tier] }}</span>
            <span class="cert-desc">{{ c.skill_desc || c.skill_unlock }}</span>
          </div>
          <div v-if="!learnedCerts.length" class="hint">一本证都没有——去「功法秘籍」花绩效考一本。</div>
        </div>
      </div>
    </div>
    <div v-else class="empty">登录后查看你的家当</div>
  </div>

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
        <div class="item-title">{{ p.name }} <span class="tag">{{ p.destiny_name || p.destiny_code }}</span></div>
        <div class="item-desc">Lv.{{ p.level }} · 声望 {{ p.reputation }}</div>
      </div>
      <div style="font-weight:800;color:var(--red)">{{ p.power_score }} 战力</div>
    </div>
  </div>
</template>

<style scoped>
.have-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.have-sec { background: #fffdf9; border: 1px dashed var(--line); border-radius: 12px; padding: 10px 12px; }
.have-title { font-weight: 800; font-size: 13px; margin-bottom: 8px; }
.attr-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.attr-chip { font-size: 12px; background: #f6f2ee; border: 1px solid var(--line); border-radius: 14px; padding: 3px 10px; color: var(--ink-soft); }
.attr-chip b { color: var(--ink); }
.weapon-card { background: #f9f1e7; border: 1px solid var(--line); border-radius: 10px; padding: 8px 12px; }
.wc-name { font-weight: 800; font-size: 14px; }
.wc-atk { font-size: 12px; color: var(--ink-soft); margin-top: 4px; }
.wc-atk b { color: var(--red); font-size: 16px; }
.own-list, .cert-list { display: flex; flex-direction: column; gap: 6px; max-height: 200px; overflow-y: auto; }
.own-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 12px; }
.own-name { font-weight: 700; }
.own-atk { color: var(--ink-soft); }
.cert-row { display: flex; align-items: baseline; gap: 6px; flex-wrap: wrap; font-size: 12px; }
.cert-name { font-weight: 700; }
.cert-desc { color: var(--ink-soft); flex: 1; min-width: 160px; }
@media (max-width: 640px) { .have-grid { grid-template-columns: 1fr; } }
</style>
