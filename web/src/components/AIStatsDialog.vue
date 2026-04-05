<template>
  <el-dialog
    :model-value="visible"
    title="使用统计"
    width="700px"
    @close="handleClose"
    destroy-on-close
  >
    <!-- 今日统计 -->
    <div class="today-stats">
      <div class="stat-card">
        <div class="stat-value">{{ todayStats?.total_calls || 0 }}</div>
        <div class="stat-label">调用次数</div>
        <div class="stat-change" :class="{ up: (todayStats?.calls_change || 0) > 0, down: (todayStats?.calls_change || 0) < 0 }">
          {{ formatChange(todayStats?.calls_change) }}
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ formatNumber(todayStats?.total_tokens || 0) }}</div>
        <div class="stat-label">Token消耗</div>
        <div class="stat-change" :class="{ up: (todayStats?.tokens_change || 0) > 0, down: (todayStats?.tokens_change || 0) < 0 }">
          {{ formatChange(todayStats?.tokens_change) }}
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ todayStats?.avg_response_time || 0 }}ms</div>
        <div class="stat-label">平均响应</div>
        <div class="stat-change" :class="{ up: (todayStats?.response_time_change || 0) > 0, down: (todayStats?.response_time_change || 0) < 0 }">
          {{ formatChange(todayStats?.response_time_change, 'ms') }}
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ todayStats?.success_rate || 0 }}%</div>
        <div class="stat-label">成功率</div>
        <div class="stat-change" :class="{ up: (todayStats?.success_rate_change || 0) > 0, down: (todayStats?.success_rate_change || 0) < 0 }">
          {{ formatChange(todayStats?.success_rate_change, '%') }}
        </div>
      </div>
    </div>

    <!-- 趋势图表 -->
    <div class="trend-section">
      <div class="section-header">
        <span>调用趋势</span>
        <el-radio-group v-model="trendRange" size="small" @change="loadTrend">
          <el-radio-button value="7days">近7天</el-radio-button>
          <el-radio-button value="30days">近30天</el-radio-button>
        </el-radio-group>
      </div>
      <div class="chart-container" ref="chartRef"></div>
    </div>

    <!-- 功能使用分布 -->
    <div class="distribution-section">
      <div class="section-header">
        <span>功能使用分布</span>
      </div>
      <div class="distribution-list">
        <div v-for="item in distribution" :key="item.type" class="distribution-item">
          <div class="dist-label">
            <span class="dist-type">{{ getTypeLabel(item.type) }}</span>
            <span class="dist-count">{{ item.count }}次</span>
          </div>
          <div class="dist-bar">
            <div class="dist-bar-fill" :style="{ width: item.percent + '%' }"></div>
          </div>
          <span class="dist-percent">{{ item.percent }}%</span>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="handleClose">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import * as aiConfigApi from '@/api/aiConfig'

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
}>()

const todayStats = ref<aiConfigApi.AIUsageStats | null>(null)
const trendRange = ref('7days')
const trendData = ref<aiConfigApi.AITrendItem[]>([])
const distribution = ref<aiConfigApi.AIUsageDistribution[]>([])
const chartRef = ref<HTMLElement | null>(null)
let chartInstance: echarts.ECharts | null = null

const typeLabels: Record<string, string> = {
  recommendation: 'AI推荐回复',
  compression: '上下文压缩',
  test: '连接测试'
}

function getTypeLabel(type: string): string {
  return typeLabels[type] || type
}

function formatNumber(num: number): string {
  if (num >= 10000) {
    return (num / 10000).toFixed(1) + 'w'
  }
  return num.toString()
}

function formatChange(value: number | undefined, unit: string = '%'): string {
  if (value === undefined || value === 0) return '-'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value}${unit}`
}

async function loadTodayStats() {
  try {
    todayStats.value = await aiConfigApi.getAITodayStats()
  } catch (error) {
    console.error('Load today stats error:', error)
  }
}

async function loadTrend() {
  try {
    const res = await aiConfigApi.getAITrend(trendRange.value)
    trendData.value = res.data || []
    await nextTick()
    renderChart()
  } catch (error) {
    console.error('Load trend error:', error)
  }
}

async function loadDistribution() {
  try {
    const res = await aiConfigApi.getAIUsageDistribution()
    distribution.value = res.items || []
  } catch (error) {
    console.error('Load distribution error:', error)
  }
}

function renderChart() {
  if (!chartRef.value) return

  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const dates = trendData.value.map(d => d.date.slice(5)) // MM-DD
  const calls = trendData.value.map(d => d.calls)
  const tokens = trendData.value.map(d => d.tokens)

  const option: echarts.EChartsOption = {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      }
    },
    legend: {
      data: ['调用次数', 'Token消耗'],
      bottom: 0
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: false
    },
    yAxis: [
      {
        type: 'value',
        name: '调用次数',
        position: 'left'
      },
      {
        type: 'value',
        name: 'Token消耗',
        position: 'right'
      }
    ],
    series: [
      {
        name: '调用次数',
        type: 'line',
        data: calls,
        smooth: true,
        itemStyle: { color: '#409eff' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(64, 158, 255, 0.3)' },
            { offset: 1, color: 'rgba(64, 158, 255, 0.05)' }
          ])
        }
      },
      {
        name: 'Token消耗',
        type: 'line',
        yAxisIndex: 1,
        data: tokens,
        smooth: true,
        itemStyle: { color: '#67c23a' }
      }
    ]
  }

  chartInstance.setOption(option)
}

function handleClose() {
  emit('update:visible', false)
}

watch(() => props.visible, (val) => {
  if (val) {
    loadTodayStats()
    loadTrend()
    loadDistribution()
  }
})

onMounted(() => {
  if (props.visible) {
    loadTodayStats()
    loadTrend()
    loadDistribution()
  }
})
</script>

<style scoped>
.today-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.stat-card {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #303133;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.stat-change {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.stat-change.up {
  color: #67c23a;
}

.stat-change.down {
  color: #f56c6c;
}

.trend-section,
.distribution-section {
  margin-bottom: 24px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-weight: 600;
}

.chart-container {
  height: 200px;
  background: #fafafa;
  border-radius: 8px;
}

.distribution-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.distribution-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.dist-label {
  width: 160px;
  display: flex;
  justify-content: space-between;
}

.dist-type {
  color: #606266;
}

.dist-count {
  color: #909399;
  font-size: 12px;
}

.dist-bar {
  flex: 1;
  height: 8px;
  background: #ebeef5;
  border-radius: 4px;
  overflow: hidden;
}

.dist-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #409eff, #67c23a);
  border-radius: 4px;
}

.dist-percent {
  width: 40px;
  text-align: right;
  font-size: 12px;
  color: #909399;
}
</style>
