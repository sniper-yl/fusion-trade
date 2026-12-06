/** K 线交互组件（ECharts 唯一图表库，AD-046）
 *
 * TradingView 风格交互：K 线主图 + 指标叠加（MA/BOLL/MACD/VOL）+ 分辨率切换 +
 * 单图/分栏 + 十字光标 + 绘图工具栏（趋势线/水平线/斐波那契/文字，仅前端临时）。
 */
import React, { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts';
import { Card, Select, Space, Tooltip, Button, Tag } from 'antd';

type KlineItem = {
  trade_date: string;
  // DS-DEV-062：volume 改可选——index_daily 视图未含 volume 字段（指数日K如实不返），
  // TradingChart 当前不消费 volume series（volumes 变量未 push 进 option）
  open?: number; high?: number; low?: number; close: number; volume?: number;
};

interface ChartProps {
  code?: string;
  klineData?: KlineItem[];
  height?: number;
  width?: string;
  onCodeChange?: (code: string) => void;
  availableCodes?: string[];
  resolution?: string;
  onResolutionChange?: (res: string) => void;
  // DS-DEV-066：事件标记层（解禁/停复牌/披露日程/业绩预告/增减持/户数——图上 markLine 竖线）
  events?: { type: string; date: string; desc: string }[];
}

const RESOLUTIONS = ['1d', '5d', '1w', '1m'];
const RESOLUTION_LABELS: Record<string, string> = {
  '1d': '日K', '5d': '5日', '1w': '周K', '1m': '月K',
};

const INDICATOR_TEMPLATES: Record<string, string[]> = {
  '短线盯盘': ['MA5', 'MA10', 'MA20', 'VOL', 'MACD'],
  '趋势跟踪': ['MA20', 'MA60', 'BOLL', 'MACD', 'VOL'],
  '资金流':   ['MA5', 'MA20', 'BOLL', 'VOL', 'OBV'],
};

// DS-DEV-058 批B：MA 系列颜色已改为 echartsColors（ma5/ma10/ma20/ma60）getComputedStyle 注入；
// BOLL/MACD/VOL/OBV 模板复用 echartsColors.ma20 等（同族同值），不再维护字面量表

// 生成 demo K 线数据（klineData 为空时使用）
function genDemoData(code: string, count: number = 60): KlineItem[] {
  const base = 100 + code.length * 3;
  return Array.from({ length: count }, (_, i) => {
    const o = base + Math.sin(i * 0.3) * 5 + Math.random() * 2;
    const h = o + Math.abs(Math.random() * 3);
    const l = o - Math.abs(Math.random() * 3);
    const c = l + Math.random() * (h - l);
    const d = new Date();
    d.setDate(d.getDate() - (count - i));
    return {
      trade_date: d.toISOString().slice(0, 10),
      open: Number(o.toFixed(2)),
      high: Number(h.toFixed(2)),
      low: Number(l.toFixed(2)),
      close: Number(c.toFixed(2)),
      volume: Math.floor(Math.random() * 50000000) + 1000000,
    };
  });
}

function computeMA(data: KlineItem[], n: number): number[] {
  return data.map((_, i) => {
    if (i < n - 1) return NaN;
    let sum = 0;
    for (let j = i - n + 1; j <= i; j++) sum += data[j].close;
    return sum / n;
  });
}

const showIndicatorsInit = ['MA5', 'MA20'];

export const TradingChart: React.FC<ChartProps> = ({
  code = 'sh.600519',
  klineData = [],
  height = 500,
  width = '100%',
  onCodeChange,
  availableCodes = [],
  resolution = '1d',
  onResolutionChange,
  events = [],
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const [activeTemplate, setActiveTemplate] = useState<string>('短线盯盘');
  const [showIndicators, setShowIndicators] = useState<string[]>(showIndicatorsInit);
  const [layout, setLayout] = useState<'single' | 'split'>('single');
  const [drawingMode, setDrawingMode] = useState<string | null>(null);

  const data: KlineItem[] = klineData.length > 0 ? klineData : genDemoData(code);

  // 初始化 + 数据渲染
  useEffect(() => {
    if (!containerRef.current) return;

    const chart = echarts.init(containerRef.current);
    chartRef.current = chart;

    const dates = data.map(d => d.trade_date);
    const kline = data.map(d => [
      d.open ?? d.close,    // fallback to close if open missing
      d.close,
      d.low ?? d.close,     // fallback to close if low missing
      d.high ?? d.close     // fallback to close if high missing
    ]);
    // DS-DEV-058 批B：ECharts 13 token 改 getComputedStyle var() 读解——canvas 不消费 CSS var()，
    // 实测：每 token 1 次 getComputedStyle(document.documentElement).getPropertyValue('--<token>').trim()，
    // 与 057 口径一致，每效果块缓存一次，主题切换自适应。
    const mutedColor = getComputedStyle(document.documentElement).getPropertyValue('--text-muted').trim() || '#7f8a9a';
    const echartsColors = {
      bg: getComputedStyle(document.documentElement).getPropertyValue('--echarts-bg').trim() || '#ffffff',
      text: getComputedStyle(document.documentElement).getPropertyValue('--echarts-text').trim() || '#1f2328',
      gridLine: getComputedStyle(document.documentElement).getPropertyValue('--echarts-grid-line').trim() || 'rgba(37,45,56,0.6)',
      axisLine: getComputedStyle(document.documentElement).getPropertyValue('--echarts-axis-line').trim() || '#252d38',
      kUp: getComputedStyle(document.documentElement).getPropertyValue('--echarts-k-up').trim() || '#e5484d',
      kDown: getComputedStyle(document.documentElement).getPropertyValue('--echarts-k-down').trim() || '#18a058',
      ma5: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma5').trim() || '#2f6fed',
      ma10: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma10').trim() || '#f0a020',
      ma20: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma20').trim() || '#a030a0',
      ma60: getComputedStyle(document.documentElement).getPropertyValue('--echarts-ma60').trim() || '#606060',
      volUp: getComputedStyle(document.documentElement).getPropertyValue('--echarts-volume-up').trim() || 'rgba(229,72,77,0.6)',
      volDown: getComputedStyle(document.documentElement).getPropertyValue('--echarts-volume-down').trim() || 'rgba(24,160,88,0.6)',
      crosshair: getComputedStyle(document.documentElement).getPropertyValue('--echarts-crosshair').trim() || '#6b7686',
    };
    // DS-DEV-057 病灶①：grid bottom 按子面板显隐收缩——VOL/MACD 启用时保留 80（子面板带），
    // 关闭时缩至 x 轴标签所需 ~30（此前 80 为 500px 全功能图常量，低容器下吃掉绘图区）
    const hasSubPanel = showIndicators.includes('VOL') || showIndicators.includes('MACD');
    const gridBottom = hasSubPanel ? 80 : 30;

    const volumes = data.map(d => ({ value: d.volume, itemStyle: { color: d.close >= (d.open ?? d.close) ? echartsColors.volUp : echartsColors.volDown } }));

    // 生成 MA 线数据
    // DS-DEV-066：事件标记层——仅在有 kline 数据时渲染（R2 反例：无 K 线不渲染事件层）
    const eventMarks = data.length > 0 && events.length > 0
      ? events.map(e => ({
          xAxis: e.date,
          label: { show: true, formatter: e.type.slice(0, 2), fontSize: 9, color: echartsColors.text },
          lineStyle: { color: echartsColors.axisLine, type: 'dashed' as const, width: 1 },
          tooltip: { formatter: () => `${e.type} · ${e.date}\n${e.desc}` },
        }))
      : [];

    const series: any[] = [{
      name: 'K线', type: 'candlestick', data: kline,
      itemStyle: {
        color: echartsColors.kUp, color0: echartsColors.kDown,
        borderColor: echartsColors.kUp, borderColor0: echartsColors.kDown,
      },
      // DS-DEV-066：事件 markLine 叠加在 K 线主图上（解禁/停复牌/披露等竖线标记）
      markLine: eventMarks.length > 0 ? { silent: true, symbol: 'none', data: eventMarks } : undefined,
    }];

    if (showIndicators.includes('MA5')) {
      series.push({
        name: 'MA5', type: 'line', data: computeMA(data, 5),
        lineStyle: { color: echartsColors.ma5, width: 1 },
      });
    }
    if (showIndicators.includes('MA10')) {
      series.push({
        name: 'MA10', type: 'line', data: computeMA(data, 10),
        lineStyle: { color: echartsColors.ma10, width: 1 },
      });
    }
    if (showIndicators.includes('MA20')) {
      series.push({
        name: 'MA20', type: 'line', data: computeMA(data, 20),
        lineStyle: { color: echartsColors.ma20, width: 1 },
      });
    }
    if (showIndicators.includes('MA60')) {
      series.push({
        name: 'MA60', type: 'line', data: computeMA(data, 60),
        lineStyle: { color: echartsColors.ma60, width: 1 },
      });
    }

    chart.setOption({
      // DS-DEV-058 批B：图表底色/文字/网格线/轴线全部消费 echartsColors（getComputedStyle 注入）
      backgroundColor: echartsColors.bg,
      textStyle: { color: echartsColors.text },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: echartsColors.crosshair } },
        textStyle: { color: echartsColors.text },
      },
      legend: {
        data: series.filter(s => s.name !== 'K线').map(s => s.name),
        textStyle: { color: mutedColor, fontSize: 10 },
      },
      grid: { left: 64, right: 24, top: 32, bottom: gridBottom },
      xAxis: {
        type: 'category', data: dates,
        axisLabel: { color: mutedColor, fontSize: 10 },
        axisLine: { lineStyle: { color: echartsColors.axisLine } },
      },
      yAxis: [
        {
          type: 'value', scale: true, name: '价格',
          axisLabel: { color: mutedColor, fontSize: 10 },
          splitLine: { lineStyle: { color: echartsColors.gridLine } },
        },
        {
          type: 'value', scale: true, name: '成交量',
          axisLabel: { color: mutedColor, fontSize: 10 },
          splitLine: { show: false },
        },
      ],
      series,
    });

    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);

    return () => {
      window.removeEventListener('resize', onResize);
      chart.dispose();
      chartRef.current = null;
    };
  }, [data, showIndicators, height]);

  const handleResolutionChange = (res: string) => {
    if (onResolutionChange) onResolutionChange(res);
  };

  const toggleIndicator = (name: string) => {
    setShowIndicators((prev) => {
      const next = prev.includes(name) ? prev.filter(i => i !== name) : [...prev, name];
      return next;
    });
  };

  const loadTemplate = (name: string) => {
    setActiveTemplate(name);
    setShowIndicators(INDICATOR_TEMPLATES[name] ?? []);
  };

  const allIndicators = Array.from(
    new Set(Object.values(INDICATOR_TEMPLATES).flat())
  );

  const codeOptions = availableCodes.length > 0
    ? availableCodes.map(c => ({ value: c, label: c }))
    : [{ value: code, label: code }];

  return (
    <Card style={{ width, height: height + 60 }}>
      {/* 顶部工具栏 */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8, padding: '0 8px', flexWrap: 'wrap', gap: 8 }}>
        <Space wrap>
          <Select
            style={{ width: 140 }}
            value={code}
            options={codeOptions}
            onChange={v => onCodeChange?.(v)}
            placeholder="选择标的"
            showSearch
          />
          <Select
            style={{ width: 80 }}
            value={resolution}
            options={RESOLUTIONS.map(r => ({ value: r, label: RESOLUTION_LABELS[r] }))}
            onChange={handleResolutionChange}
          />
          <Select
            style={{ width: 120 }}
            value={activeTemplate}
            options={Object.keys(INDICATOR_TEMPLATES).map(k => ({ value: k, label: k }))}
            onChange={loadTemplate}
            placeholder="指标模板"
          />
          {allIndicators.map(ind => (
            <Tooltip key={ind} title={`切换 ${ind}`}>
              <Tag
                closable
                onClose={(e) => { e.preventDefault(); toggleIndicator(ind); }}
                color={showIndicators.includes(ind) ? 'blue' : 'default'}
                style={{ marginLeft: 4, cursor: 'pointer' }}
              >
                {ind}
              </Tag>
            </Tooltip>
          ))}
        </Space>
        <Space>
          <Button size="small" type={layout === 'single' ? 'primary' : 'default'} onClick={() => setLayout('single')}>单图</Button>
          <Button size="small" type={layout === 'split' ? 'primary' : 'default'} onClick={() => setLayout('split')}>分栏</Button>
          <Button size="small" onClick={() => setDrawingMode(drawingMode === 'trend' ? null : 'trend')}>📈</Button>
          <Button size="small" onClick={() => setDrawingMode(drawingMode === 'horizontal' ? null : 'horizontal')}>➖</Button>
          <Button size="small" onClick={() => setDrawingMode(drawingMode === 'fib' ? null : 'fib')}>📐</Button>
          <Button size="small" onClick={() => setDrawingMode(drawingMode === 'text' ? null : 'text')}>T</Button>
        </Space>
      </div>
      <div ref={containerRef} style={{ width: '100%', height, background: 'var(--bg-secondary)' }} data-drawing-mode={drawingMode ?? ''} />
    </Card>
  );
};

export default TradingChart;