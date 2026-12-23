<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game'

const router = useRouter()
const store = useGameStore()
function back() { store.disguise = false; router.replace('/') }

const headers = ['区域', '项目名称', '状态', '金额(CNY)', '环比', '截止']
// 看着合理但实际无意义的数字（伪装用，不来自游戏数据）
const allRows = [
  ['华南区域', 'Q3渠道复盘', '已归档', 128400, '4.2%', '9/18', 'Q3'],
  ['华东区域', '客户满意度追踪', '进行中', 96720, '-1.8%', '9/22', 'Q3'],
  ['华北区域', '供应商名录更新', '待复核', 53180, '0.6%', '9/25', 'Q3'],
  ['西南区域', '库存周转分析', '已归档', 77950, '2.1%', '9/12', 'Q3'],
  ['西北区域', '费用报销汇总', '进行中', 41260, '-0.4%', '9/28', 'Q3'],
  ['华中区域', '季度目标拆解', '待复核', 112033, '3.7%', '9/30', 'Q3'],
  ['华南区域', '门店陈列费用核销', '进行中', 68420, '1.3%', '8/16', 'Q3'],
  ['华东区域', '物流对账单整理', '已归档', 84310, '-0.9%', '8/29', 'Q3'],
  ['华北区域', 'Q2渠道返利结算', '已归档', 143200, '2.8%', '6/27', 'Q2'],
  ['西南区域', '二季度差旅汇总', '已归档', 58960, '-2.3%', '6/19', 'Q2'],
  ['华中区域', '经销商资质复核', '待复核', 73440, '0.9%', '6/30', 'Q2'],
  ['西北区域', 'Q2差异项核对', '已归档', 46880, '1.1%', '6/14', 'Q2'],
]
const detailRows = [
  ['华南区域', '广州办·渠道复盘物料', '已归档', 28400, '3.1%', '9/18'],
  ['华南区域', '深圳办·门店走访费用', '已归档', 42100, '5.4%', '9/15'],
  ['华南区域', '华南仓·陈列补贴', '已归档', 57900, '4.0%', '9/10'],
  ['华东区域', '上海办·客户回访', '进行中', 34600, '-1.2%', '9/22'],
  ['华东区域', '杭州办·满意度问卷', '进行中', 29800, '-0.8%', '9/20'],
  ['华东区域', '南京办·渠道协同会', '进行中', 32320, '-2.9%', '9/25'],
  ['华北区域', '北京办·供应商年审', '待复核', 26180, '0.4%', '9/25'],
  ['华北区域', '天津办·名录校对', '待复核', 27000, '0.9%', '9/26'],
]

const tabs = ['开始', '插入', '公式', '数据', '审阅']
const activeTab = ref('开始')
const activeTool = ref('')
const sheets = ['汇总', '明细', '口径说明']
const activeSheet = ref('汇总')
const keyword = ref('')
const statusFilter = ref('全部')
const quarterFilter = ref('Q3')
const sortBy = ref(null)
const sortAsc = ref(true)
const zoom = ref(100)
const selected = ref({ r: 0, c: 0 })

const filtered = computed(() => {
  let list = allRows.filter(r =>
    (quarterFilter.value === '全部' || r[6] === quarterFilter.value) &&
    (statusFilter.value === '全部' || r[2] === statusFilter.value) &&
    (!keyword.value.trim() || (r[0] + r[1]).includes(keyword.value.trim()))
  )
  if (sortBy.value !== null) {
    const k = sortBy.value
    list = [...list].sort((a, b) => {
      const va = k === 3 ? a[k] : (k === 4 ? parseFloat(a[k]) : a[k])
      const vb = k === 3 ? b[k] : (k === 4 ? parseFloat(b[k]) : b[k])
      return (va > vb ? 1 : va < vb ? -1 : 0) * (sortAsc.value ? 1 : -1)
    })
  }
  return list
})

const shownRows = computed(() => activeSheet.value === '明细' ? detailRows : filtered.value)
const rowCount = computed(() => shownRows.value.length)
const amountSum = computed(() => shownRows.value.reduce((s, r) => s + Number(r[3] || 0), 0))
const amountAvg = computed(() => rowCount.value ? Math.round(amountSum.value / rowCount.value) : 0)
const cellRef = computed(() => {
  const col = String.fromCharCode(65 + Math.min(25, selected.value.c))
  return `${col}${selected.value.r + 1}`
})
const cellVal = computed(() => {
  const row = shownRows.value[selected.value.r]
  if (!row) return ''
  return headers[selected.value.c] + '：' + row[selected.value.c]
})

function selectCell(r, c) { selected.value = { r, c } }
function sortCol(c) {
  if (sortBy.value === c) sortAsc.value = !sortAsc.value
  else { sortBy.value = c; sortAsc.value = true }
}
function resetFilter() {
  keyword.value = ''
  statusFilter.value = '全部'
  quarterFilter.value = 'Q3'
  sortBy.value = null
  selected.value = { r: 0, c: 0 }
}
function fmt(n) { return Number(n || 0).toLocaleString('en-US') }
</script>

<template>
  <div class="sheet" :style="{ fontSize: (12 * zoom / 100) + 'px' }">
    <!-- 顶部标题栏 + 明确的返回按钮 -->
    <div class="titlebar">
      <div class="title-left">
        <span class="xl-icon">X</span>
        <span>区域销售费用汇总_2026Q3_最终版_v7.xlsx - Excel</span>
      </div>
      <div class="title-right">
        <span class="shortcut">空格 / 双击表格也可返回</span>
      </div>
    </div>

    <!-- 功能区 -->
    <div class="excel-bar">
      <div v-for="t in tabs" :key="t" class="excel-tab" :class="{ active: activeTab === t }" @click="activeTab = t">
        {{ t }}
      </div>
    </div>
    <div class="ribbon">
      <template v-if="activeTab === '开始'">
        <button v-for="tool in ['加粗','斜体','下划线','填充色','边框','自动换行']" :key="tool"
                class="ribbon-btn" :class="{ on: activeTool === tool }" @click="activeTool = activeTool === tool ? '' : tool">{{ tool }}</button>
        <span class="ribbon-sep"></span>
        <button class="ribbon-btn" :class="{ on: activeTool === '筛选' }" @click="activeTool = activeTool === '筛选' ? '' : '筛选'">筛选</button>
        <button class="ribbon-btn" @click="sortCol(3)">按金额排序 {{ sortBy === 3 ? (sortAsc ? '▲' : '▼') : '' }}</button>
      </template>
      <template v-else-if="activeTab === '数据'">
        <button class="ribbon-btn" @click="resetFilter">清除筛选</button>
        <button class="ribbon-btn" :class="{ on: activeTool === '合并计算' }" @click="activeTool = activeTool === '合并计算' ? '' : '合并计算'">合并计算</button>
        <button class="ribbon-btn" @click="quarterFilter = quarterFilter === 'Q3' ? 'Q2' : 'Q3'">切换季度（{{ quarterFilter }}）</button>
      </template>
      <template v-else-if="activeTab === '公式'">
        <button class="ribbon-btn" @click="activeTool = '自动求和'">自动求和</button>
        <button class="ribbon-btn" @click="activeTool = '插入函数'">插入函数</button>
        <span class="ribbon-note">当前合计：{{ fmt(amountSum) }}</span>
      </template>
      <template v-else>
        <button v-for="tool in (activeTab === '插入' ? ['插入行','插入列','数据透视表','图表'] : ['拼写检查','批注','保护工作表'])"
                :key="tool" class="ribbon-btn" :class="{ on: activeTool === tool }" @click="activeTool = activeTool === tool ? '' : tool">{{ tool }}</button>
      </template>
    </div>

    <!-- 筛选栏（输入框 + 下拉框） -->
    <div class="filter-bar">
      <label>项目/区域 <input v-model="keyword" placeholder="输入关键字筛选" /></label>
      <label>状态
        <select v-model="statusFilter">
          <option value="全部">全部</option>
          <option value="已归档">已归档</option>
          <option value="进行中">进行中</option>
          <option value="待复核">待复核</option>
        </select>
      </label>
      <label>期间
        <select v-model="quarterFilter">
          <option value="Q3">2026 Q3</option>
          <option value="Q2">2026 Q2</option>
          <option value="全部">全部</option>
        </select>
      </label>
      <button class="reset-btn" @click="resetFilter">重置</button>
    </div>

    <!-- 公式栏 -->
    <div class="formula">
      <span class="cellref">{{ cellRef }}</span>
      <span class="fx">fx</span>
      <span class="fval">{{ cellVal }}</span>
    </div>

    <!-- 明细/汇总表格 -->
    <div v-if="activeSheet !== '口径说明'" class="grid" @dblclick="back" title="双击表格返回">
      <div class="row head">
        <div class="col idx"></div>
        <div v-for="(h, j) in headers" :key="h" class="col" :class="{ sortable: activeSheet === '汇总' }"
             @click="activeSheet === '汇总' && sortCol(j)">
          {{ h }}<span v-if="activeSheet === '汇总' && sortBy === j" class="sort-mark">{{ sortAsc ? '▲' : '▼' }}</span>
        </div>
      </div>
      <div v-for="(r, i) in shownRows" :key="i" class="row">
        <div class="col idx">{{ i + 1 }}</div>
        <div v-for="(cell, j) in r.slice(0, 6)" :key="j"
             class="col" :class="{ num: j >= 3, selected: selected.r === i && selected.c === j }"
             @click="selectCell(i, j)">
          {{ j === 3 ? fmt(cell) : cell }}
        </div>
      </div>
      <div v-for="i in Math.max(0, 9 - shownRows.length)" :key="'e' + i" class="row">
        <div class="col idx">{{ shownRows.length + i + 1 }}</div>
        <div v-for="j in 6" :key="j" class="col" :class="{ selected: selected.r === shownRows.length + i && selected.c === j }"
             @click="selectCell(shownRows.length + i, j)">&nbsp;</div>
      </div>
    </div>

    <!-- 口径说明工作表 -->
    <div v-else class="notes" @dblclick="back" title="双击返回">
      <h3>区域销售费用汇总 · 填报口径说明</h3>
      <p>1. 统计范围：各区域 2026 年 Q2–Q3 销售费用及渠道复盘项目，金额单位为人民币元（CNY）。</p>
      <p>2. 状态口径：「已归档」指已完成复核并归档；「进行中」指仍在收集凭证；「待复核」指已提交待区域负责人确认。</p>
      <p>3. 环比口径：与上一同口径期间对比，保留一位小数；负值表示费用同比下降。</p>
      <p>4. 明细页按项目拆分到办事处，汇总页不重复计入跨区协作费用。</p>
      <p>5. 本表仅供内部复盘使用，如需调整请先在「明细」页核对原始单据。</p>
    </div>

    <!-- 状态栏 -->
    <div class="statusbar">
      <span>就绪{{ activeTool ? ' · ' + activeTool : '' }}</span>
      <span style="margin-left:auto">计数: {{ rowCount }}　求和: {{ fmt(amountSum) }}　平均值: {{ fmt(amountAvg) }}</span>
      <button class="zoom-btn" @click="zoom = zoom === 100 ? 90 : zoom === 90 ? 80 : 100">{{ zoom }}%</button>
    </div>

    <!-- 工作表标签 -->
    <div class="sheet-name">
      <button v-for="s in sheets" :key="s" class="sheet-tab" :class="{ active: activeSheet === s }" @click="activeSheet = s; selected = { r: 0, c: 0 }">
        {{ s }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.sheet { min-height: 100vh; background: #fff; font-family: "Microsoft YaHei", Arial, sans-serif; font-size: 12px; color: #222; }
.titlebar { display: flex; align-items: center; justify-content: space-between; background: #217346; color: #fff; padding: 6px 12px; }
.title-left { display: flex; align-items: center; gap: 8px; font-weight: 600; }
.xl-icon { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; background: #fff; color: #217346; border-radius: 3px; font-weight: 900; }
.title-right { display: flex; align-items: center; gap: 10px; }
.shortcut { font-size: 10px; opacity: .8; }
.excel-bar { display: flex; gap: 0; background: #f3f3f3; border-bottom: 1px solid #d8d8d8; padding-left: 8px; }
.excel-tab { padding: 8px 16px; color: #555; border-bottom: 2px solid transparent; cursor: pointer; }
.excel-tab:hover { background: #e8e8e8; }
.excel-tab.active { border-bottom-color: #217346; color: #217346; font-weight: 600; }
.ribbon { display: flex; align-items: center; gap: 6px; padding: 6px 12px; background: #fafafa; border-bottom: 1px solid #d8d8d8; flex-wrap: wrap; }
.ribbon-btn { border: 1px solid #d8d8d8; background: #fff; border-radius: 3px; padding: 4px 10px; font-size: 11px; color: #333; }
.ribbon-btn:hover { background: #eef3ef; border-color: #217346; }
.ribbon-btn.on { background: #e2f0e8; border-color: #217346; color: #217346; font-weight: 600; }
.ribbon-sep { width: 1px; height: 18px; background: #d8d8d8; margin: 0 4px; }
.ribbon-note { font-size: 11px; color: #666; margin-left: 8px; }
.filter-bar { display: flex; align-items: center; gap: 14px; padding: 6px 12px; background: #f7f7f7; border-bottom: 1px solid #d8d8d8; flex-wrap: wrap; }
.filter-bar label { display: flex; align-items: center; gap: 6px; color: #555; font-size: 11px; }
.filter-bar input, .filter-bar select { border: 1px solid #cfcfcf; border-radius: 3px; padding: 3px 8px; font-size: 11px; background: #fff; color: #222; outline: none; }
.filter-bar input:focus, .filter-bar select:focus { border-color: #217346; }
.reset-btn { border: 1px solid #cfcfcf; background: #fff; border-radius: 3px; padding: 3px 10px; font-size: 11px; color: #555; }
.reset-btn:hover { border-color: #217346; color: #217346; }
.formula { display: flex; align-items: center; border-bottom: 1px solid #d8d8d8; height: 28px; }
.cellref { width: 70px; text-align: center; border-right: 1px solid #d8d8d8; font-weight: 600; padding: 6px; }
.fx { width: 30px; text-align: center; color: #666; font-style: italic; }
.fval { flex: 1; padding: 6px; }
.grid { padding: 0; user-select: none; }
.row { display: flex; }
.col { flex: 1; border-right: 1px solid #e5e5e5; border-bottom: 1px solid #e5e5e5; padding: 5px 8px; min-height: 24px; overflow: hidden; white-space: nowrap; }
.col.idx { flex: 0 0 44px; text-align: center; background: #f7f7f7; color: #888; }
.row.head .col { background: #eef3ef; font-weight: 600; }
.row.head .col.sortable { cursor: pointer; }
.row.head .col.sortable:hover { background: #e2eee7; }
.sort-mark { font-size: 9px; color: #217346; margin-left: 4px; }
.col.num { text-align: right; font-variant-numeric: tabular-nums; }
.col.selected { outline: 2px solid #217346; outline-offset: -2px; background: #eef7f1; }
.notes { padding: 20px 28px; line-height: 2; max-width: 900px; user-select: none; }
.notes h3 { color: #217346; font-size: 15px; }
.notes p { margin: 6px 0; color: #333; }
.statusbar { display: flex; align-items: center; margin-top: 6px; padding: 6px 12px; border-top: 1px solid #d8d8d8; color: #555; background: #fafafa; }
.zoom-btn { border: none; background: transparent; color: #555; font-size: 11px; margin-left: 20px; }
.zoom-btn:hover { color: #217346; }
.sheet-name { display: flex; gap: 4px; padding: 6px 12px; border-top: 1px solid #d8d8d8; }
.sheet-tab { border: 1px solid transparent; background: transparent; color: #217346; padding: 4px 14px; font-size: 12px; }
.sheet-tab.active { border: 1px solid #d8d8d8; border-bottom: 2px solid #217346; background: #fff; font-weight: 600; }
.sheet-tab:hover { background: #eef3ef; }
</style>
