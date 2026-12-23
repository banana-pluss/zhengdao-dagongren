<script setup>
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game'
const router = useRouter()
const store = useGameStore()
function back() { store.disguise = false; router.push('/') }

// 看着合理但实际无意义的数字（伪装用，不来自游戏数据）
const rows = [
  ['华南区域', 'Q3渠道复盘', '已归档', '128,400', '4.2%', '9/18'],
  ['华东区域', '客户满意度追踪', '进行中', '96,720', '-1.8%', '9/22'],
  ['华北区域', '供应商名录更新', '待复核', '53,180', '0.6%', '9/25'],
  ['西南区域', '库存周转分析', '已归档', '77,950', '2.1%', '9/12'],
  ['西北区域', '费用报销汇总', '进行中', '41,260', '-0.4%', '9/28'],
  ['华中区域', '季度目标拆解', '待复核', '112,033', '3.7%', '9/30'],
]
</script>

<template>
  <div class="sheet" @dblclick="back" title="双击返回">
    <div class="excel-bar">
      <div class="excel-tab">开始</div><div class="excel-tab">插入</div><div class="excel-tab">公式</div><div class="excel-tab">数据</div><div class="excel-tab">审阅</div>
    </div>
    <div class="formula">
      <span class="cellref">A1</span>
      <span class="fx">fx</span>
      <span class="fval">区域销售费用汇总_2026Q3_最终版_v7.xlsx</span>
    </div>
    <div class="grid">
      <div class="row head">
        <div class="col idx"></div>
        <div v-for="h in ['区域','项目名称','状态','金额(CNY)','环比','截止']" :key="h" class="col">{{ h }}</div>
      </div>
      <div v-for="(r, i) in rows" :key="i" class="row">
        <div class="col idx">{{ i + 1 }}</div>
        <div v-for="(cell, j) in r" :key="j" class="col" :class="{ num: j >= 3 }">{{ cell }}</div>
      </div>
      <div v-for="i in 9" :key="'e'+i" class="row">
        <div class="col idx">{{ i + 6 }}</div>
        <div v-for="j in 6" :key="j" class="col">&nbsp;</div>
      </div>
    </div>
    <div class="statusbar">
      <span>就绪</span>
      <span style="margin-left:auto">平均值: 84,924.00　计数: 6　求和: 509,543</span>
      <span style="margin-left:24px">100%</span>
    </div>
    <div class="sheet-name">汇总 | 明细 | 口径说明</div>
    <div style="position:fixed;bottom:8px;right:12px;font-size:10px;color:#bbb;opacity:.5" @click="back">按空格返回</div>
  </div>
</template>

<style scoped>
.sheet { min-height: 100vh; background: #fff; font-family: "Microsoft YaHei", Arial, sans-serif; font-size: 12px; color: #222; user-select: none; }
.excel-bar { display: flex; gap: 0; background: #f3f3f3; border-bottom: 1px solid #d8d8d8; padding-left: 8px; }
.excel-tab { padding: 8px 16px; color: #555; border-bottom: 2px solid transparent; }
.excel-tab:first-child { border-bottom-color: #217346; color: #217346; font-weight: 600; }
.formula { display: flex; align-items: center; border-bottom: 1px solid #d8d8d8; height: 28px; }
.cellref { width: 70px; text-align: center; border-right: 1px solid #d8d8d8; font-weight: 600; padding: 6px; }
.fx { width: 30px; text-align: center; color: #666; font-style: italic; }
.fval { flex: 1; padding: 6px; }
.grid { padding: 0; }
.row { display: flex; }
.col { flex: 1; border-right: 1px solid #e5e5e5; border-bottom: 1px solid #e5e5e5; padding: 5px 8px; min-height: 24px; overflow: hidden; white-space: nowrap; }
.col.idx { flex: 0 0 44px; text-align: center; background: #f7f7f7; color: #888; }
.row.head .col { background: #eef3ef; font-weight: 600; }
.col.num { text-align: right; font-variant-numeric: tabular-nums; }
.statusbar { display: flex; margin-top: 6px; padding: 6px 12px; border-top: 1px solid #d8d8d8; color: #555; background: #fafafa; }
.sheet-name { padding: 6px 12px; color: #217346; }
</style>
