/** LazyChart - ECharts 懒初始化容器（DS-DEV-076，spec §3.1 决策3）
 *
 * 以 dataKey（'模块:子页:实例'）为唯一键，首次进入视口才 echarts.init，再次进入只 resize/setOption；
 * 避免 16 子页一次性初始化致首屏卡顿。间距走密度变量、配色走 getComputedStyle token 注入（057/058/073 口径）。
 * option 为 null 或数据空时显如实空态卡片（spec §4.2），禁 mock。
 */
import React, { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { Empty } from 'antd';

// 已初始化实例登记表（模块级，跨挂载保持；key=dataKey）
const initialized = new Set<string>();

export const tokenColor = (t: string, fallback: string): string => {
  const v = getComputedStyle(document.documentElement).getPropertyValue(t).trim();
  return v || fallback;
};

type Props = {
  dataKey: string;
  height?: number;
  // buildOption 返回 null = 无数据 → 空态；返回 option = 渲染
  buildOption: () => Record<string, unknown> | null;
  emptyText?: string;
  // DS-DEV-087：图表交互（如热力图点格）——实例就绪/复用时回调，调用方可绑定 chart.on
  onChartReady?: (chart: echarts.ECharts) => void;
};

export const LazyChart: React.FC<Props> = ({ dataKey, height = 260, buildOption, emptyText, onChartReady }) => {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const option = buildOption();
    if (!option) {
      // 无数据：若已 init 过则清空，未 init 则不建实例（空态卡片占位）
      if (chartRef.current) { chartRef.current.dispose(); chartRef.current = null; initialized.delete(dataKey); }
      return;
    }
    // 首次进入才 init，否则复用
    if (!chartRef.current || !initialized.has(dataKey)) {
      chartRef.current = echarts.init(ref.current);
      initialized.add(dataKey);
    }
    chartRef.current.setOption(option, true);
    onChartReady?.(chartRef.current);
    const onResize = () => chartRef.current?.resize();
    window.addEventListener('resize', onResize);
    return () => { window.removeEventListener('resize', onResize); };
  }, [dataKey, buildOption]);

  // 卸载时释放实例（子页切走），允许下次重新 init（懒加载语义）
  useEffect(() => () => {
    if (chartRef.current) { chartRef.current.dispose(); chartRef.current = null; initialized.delete(dataKey); }
  }, [dataKey]);

  const option = (() => { try { return buildOption(); } catch { return null; } })();
  // 空态也保留图表容器与实例标识（DS-DEV-086 §一.3：容器必须存在，缺数据只显空态，不减实例）
  if (!option) return (
    <div data-key={dataKey} data-empty="1" style={{ height, width: '100%' }}>
      <Empty description={emptyText ?? '暂无数据（如实空态，禁 mock）'} style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center' }} />
    </div>
  );
  return <div ref={ref} data-key={dataKey} style={{ height, width: '100%' }} />;
};

export default LazyChart;
