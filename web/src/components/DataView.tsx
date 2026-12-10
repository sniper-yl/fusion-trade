/** 数据全景（data：ov/qc）——DS-DEV-086 UI 全量返工：完全按 v8 原型结构实现
 *
 * - ov：mhead pill + dsum(5格) + srcgrid(4 数据源) + 定时任务调度 6 列（任务/调度/最后运行/下次/结果/7日成功率）
 * - qc：质检与对拍 4 列（核对项/结果/口径/时间） + 数据集新鲜度矩阵 8 列（数据集/覆盖行数/最后更新/距今/阈值/近7日运行/新鲜度/主源）
 * 口径：缺数据一律「—」（DSH），禁 0/示意值；任务/新鲜度全取 /api/monitor/* 实值。
 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Tag, Typography, Drawer } from 'antd';
import { api, type MonitorTasksResp, type MonitorFreshnessResp } from '../api';
import { UNVERIFIED } from '../copy';
import { useApp } from '../context/AppContext';
import { DSH, ProtoTag, ProtoPill, chgColor } from './common/Proto';
import { taskLabel, datasetLabel } from '../labels';
import { useRuntimeParams } from '../runtime-config';

const { Text } = Typography;

export const DataView: React.FC = () => {
  const { state } = useApp();
  const sub = state.activeSub;
  const rt = useRuntimeParams();

  const [monitorTasks, setMonitorTasks] = useState<MonitorTasksResp | null>(null);
  const [monitorFreshness, setMonitorFreshness] = useState<MonitorFreshnessResp | null>(null);
  const [loading, setLoading] = useState(false);
  // DS-DEV-087：B 类行点击 → 明细弹窗（实值，缺项 —）
  const [detail, setDetail] = useState<null | { kind: 'task' | 'qc' | 'fresh'; title: string; row: any }>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [mt, mf] = await Promise.all([
          api.monitorTasks().catch(() => null),
          api.monitorDataFreshness().catch(() => null),
        ]);
        setMonitorTasks(mt); setMonitorFreshness(mf);
      } finally { setLoading(false); }
    };
    void load();
  }, []);

  // ============ ov：总览与调度 ============
  const renderOv = () => {
    const freshItems: any[] = monitorFreshness?.items ?? [];
    const nPass = freshItems.filter((it) => it.passed === true).length;
    const nWarn = freshItems.filter((it) => it.passed === false && it.level === 'warning').length;
    const nCrit = freshItems.filter((it) => it.passed === false && it.level !== 'warning').length;
    const dsumCells = [
      { k: '数据集', v: freshItems.length ? String(freshItems.length) : DSH },
      { k: '新鲜度达标', v: freshItems.length ? String(nPass) : DSH, c: 'var(--color-green)' },
      { k: '警告', v: freshItems.length ? String(nWarn) : DSH, c: nWarn ? 'var(--warn-orange, #f0a020)' : undefined },
      { k: '超阈值', v: freshItems.length ? String(nCrit) : DSH, c: nCrit ? 'var(--color-red)' : undefined },
      { k: '最后刷新', v: monitorFreshness?.latest_timestamp ? monitorFreshness.latest_timestamp.replace('T', ' ').slice(0, 16) : DSH },
    ];
    // 4 数据源卡（结构位固定；源状态无查询端点——meta/状态如实 —，禁 mock 绿灯）
    const srcs = [
      { n: '东财 datacenter', tag: '主源' as const },
      { n: '新浪', tag: '备胎' as const },
      { n: 'THS iFinD', tag: '质检' as const },
      { n: '通达信 pytdx', tag: '已结案' as const },
    ];
    return (
      <>
        {/* mhead pill 行（源状态无端点如实 —；最后同步=monitor 实值） */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'calc(8px * var(--density))', flexWrap: 'wrap', marginBottom: 'calc(8px * var(--density))' }}>
          {srcs.map((s) => <ProtoPill key={s.n}>{s.n} {DSH}</ProtoPill>)}
          <span style={{ flex: 1 }} />
          <ProtoPill>最后刷新 {monitorTasks?.latest_timestamp ? monitorTasks.latest_timestamp.replace('T', ' ').slice(0, 16) : DSH}</ProtoPill>
        </div>

        {/* dsum 5 格（monitor 实算） */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {dsumCells.map((c) => (
            <div key={c.k} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-light)', borderRadius: 6, padding: 'calc(8px * var(--density)) calc(10px * var(--density))' }}>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{c.k}</div>
              <div style={{ fontSize: 18, fontWeight: 700, fontVariantNumeric: 'tabular-nums', color: c.c ?? 'var(--text-primary)' }}>{c.v}</div>
            </div>
          ))}
        </div>

        {/* srcgrid 4 源（状态无端点如实 —） */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 'calc(8px * var(--density))', marginBottom: 'calc(8px * var(--density))' }}>
          {srcs.map((s) => (
            <div key={s.n} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-light)', borderRadius: 6, padding: 'calc(10px * var(--density))' }}>
              <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4 }}>
                {s.n} <ProtoTag tone={s.tag === '主源' ? 'red' : s.tag === '备胎' ? 'amber' : s.tag === '质检' ? 'blue' : 'gray'}>{s.tag}</ProtoTag>
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{DSH}</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{DSH}</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>● {DSH}（源状态无查询端点——如实 —，禁 mock）</div>
            </div>
          ))}
        </div>

        {/* 定时任务调度 6 列（列序：任务/调度/最后运行/下次/结果/7日成功率；monitor tasks 实值） */}
        <Card size="small" title="定时任务调度" extra={
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            {monitorTasks?.checkers ? `${monitorTasks.checkers.length} 条 · ${monitorTasks.date ?? DSH} · 点击行看执行历史` : DSH}
          </span>
        }>
          <Table
            rowKey="task_name" size="small" bordered pagination={false}
            scroll={{ x: 'max-content', y: 360 }}
            dataSource={monitorTasks?.checkers ?? []}
            onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'task', title: `任务执行历史 · ${taskLabel(r.task_name)}`, row: r }), style: { cursor: 'pointer' } })}
            loading={loading}
            locale={{ emptyText: monitorTasks?.reason || '暂无定时任务监控记录（如实空态）' }}
            columns={[
              { title: '任务', dataIndex: 'task_name', ellipsis: true, render: (v: string | null) => (
                <span title={v ?? ''}>{taskLabel(v)}<span style={{ color: 'var(--text-muted)', fontSize: 11, marginLeft: 6 }}>{v ?? DSH}</span></span>
              ) },
              { title: '调度', key: 'sched', width: 90, render: () => DSH },
              { title: '最后运行', dataIndex: 'latest_timestamp', width: 150, render: (v: string | null) => v ? v.replace('T', ' ') : DSH },
              { title: '下次', key: 'next', width: 90, render: () => DSH },
              { title: '结果', dataIndex: 'latest_status', width: 80, render: (v: boolean | null) => v === null ? <Tag>无数据</Tag> : v ? <Tag color="green">正常</Tag> : <Tag color="red">异常</Tag> },
              { title: '7日成功率', key: 'rate', width: 110, render: (_: any, r: any) => {
                const p = Number(r.passed_count ?? 0), f = Number(r.failed_count ?? 0);
                if (p + f === 0) return DSH;
                const rate = p / (p + f);
                return <span style={{ color: rate >= 0.99 ? 'var(--color-green)' : rate >= 0.95 ? 'var(--warn-orange, #f0a020)' : 'var(--color-red)' }}>{(rate * 100).toFixed(1)}%</span>;
              } },
            ]}
          />
        </Card>
      </>
    );
  };

  // ============ qc：质检与新鲜度 ============
  const renderQc = () => {
    const freshItems: any[] = monitorFreshness?.items ?? [];
    // 质检与对拍（核对项/结果/口径/时间）：monitor 实算行 + 前端硬口径常量行
    const qcRows: { k: string; item: string; result: React.ReactNode; caliber: string; time: string }[] = [
      {
        k: 'fresh', item: '数据集新鲜度核对',
        result: freshItems.length ? `${freshItems.filter((it) => it.passed === true).length}/${freshItems.length} 达标` : DSH,
        caliber: 'monitor data-freshness 逐表核对', time: monitorFreshness?.latest_timestamp ? monitorFreshness.latest_timestamp.replace('T', ' ').slice(0, 16) : DSH,
      },
      {
        k: 'task', item: '定时任务成功率核对',
        result: monitorTasks?.checkers ? `${monitorTasks.checkers.length} 检查项` : DSH,
        caliber: 'monitor tasks passed/failed 实算', time: monitorTasks?.latest_timestamp ? monitorTasks.latest_timestamp.replace('T', ' ').slice(0, 16) : DSH,
      },
      { k: 'miss', item: '缺失值口径', result: <ProtoTag tone="gray">不填 0，显示 —</ProtoTag>, caliber: '前端 fmtPct/fmtNum 硬口径', time: '常量' },
      { k: 'stale', item: '新鲜度阈值', result: `≤ ${rt.freshnessWarnDays} 天`, caliber: '新鲜度预警天数（设置页运行时阈值 · 本地暂存）', time: '运行时' },
    ];
    return (
      <>
        {/* 质检与对拍 4 列 */}
        <Card size="small" title="质检与对拍" extra={<span style={{ fontSize: 11, color: 'var(--text-muted)' }}>点击行看样本</span>} style={{ marginBottom: 'calc(8px * var(--density))' }}>
          <Table
            rowKey="k" size="small" bordered pagination={false}
            dataSource={qcRows}
            onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'qc', title: `质检明细 · ${r.item}`, row: r }), style: { cursor: 'pointer' } })}
            columns={[
              { title: '核对项', dataIndex: 'item', width: 180 },
              { title: '结果', dataIndex: 'result', width: 160 },
              { title: '口径', dataIndex: 'caliber' },
              { title: '时间', dataIndex: 'time', width: 140, render: (v: string) => <span style={{ fontVariantNumeric: 'tabular-nums' }}>{v}</span> },
            ]}
          />
          {freshItems.some((it) => it.passed === false) ? (
            <div style={{ marginTop: 'calc(8px * var(--density))', padding: 'calc(6px * var(--density)) calc(10px * var(--density))', background: 'rgba(240,160,32,0.1)', borderRadius: 6, fontSize: 12, color: 'var(--warn-orange, #f0a020)' }}>
              ⚠ {freshItems.filter((it) => it.passed === false).length} 张表新鲜度超阈值——明细见下方矩阵
            </div>
          ) : null}
        </Card>

        {/* 数据集新鲜度矩阵 8 列（列序：数据集/覆盖行数/最后更新/距今/阈值/近7日运行/新鲜度/主源） */}
        <Card size="small" title="数据集新鲜度矩阵" extra={
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            {freshItems.length ? `${freshItems.length} 个数据集 · 距上次更新 vs 阈值 · 点击行看明细` : DSH}
          </span>
        }>
          <Table
            rowKey={(r: any) => r.key} size="small" bordered pagination={false}
            scroll={{ x: 'max-content', y: 360 }}
            dataSource={freshItems.map((it: any) => ({ ...it, key: it.table || it.metric || 'unknown' }))}
            onRow={(r: any) => ({ onClick: () => setDetail({ kind: 'fresh', title: `数据集明细 · ${datasetLabel(r.table ?? r.metric)}`, row: r }), style: { cursor: 'pointer' } })}
            loading={loading}
            locale={{ emptyText: monitorFreshness?.reason || '暂无数据新鲜度记录（如实空态）' }}
            columns={[
              { title: '数据集', dataIndex: 'table', render: (v: string | null, r: any) => {
                const raw = v ?? r?.metric ?? null;
                return <span title={raw ?? ''}>{datasetLabel(raw)}<span style={{ color: 'var(--text-muted)', fontSize: 11, marginLeft: 6 }}>{raw ?? DSH}</span></span>;
              } },
              { title: '覆盖 / 行数', key: 'cov', width: 100, render: () => DSH },
              { title: '最后更新', dataIndex: 'latest', width: 110, render: (v: string | null) => v ?? DSH },
              { title: '距今', dataIndex: 'workday_lag', width: 80, render: (v: number | null) => v != null ? `${v} 工作日` : DSH },
              { title: '阈值', dataIndex: 'max_age_hours', width: 80, render: (v: number | null) => v != null ? `${v}h` : DSH },
              { title: '近7日运行', key: 'runs', width: 90, render: () => DSH },
              { title: '新鲜度', dataIndex: 'passed', width: 90, render: (v: boolean | null, r: any) => v === null || v === undefined ? <Tag>无数据</Tag> : v ? <Tag color="green">达标</Tag> : <Tag color={r.level === 'warning' ? 'orange' : 'red'}>{r.level === 'warning' ? '警告' : '超期'}</Tag> },
              { title: '主源', key: 'src', width: 80, render: () => DSH },
            ]}
          />
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 'calc(6px * var(--density))' }}>
            绿=阈值内 · 黄=贴近阈值或口径性延迟 · 红=超阈值需人工介入（monitor level 实值映射）。
          </div>
        </Card>
      </>
    );
  };

  const titleMap: Record<string, string> = { ov: '总览与调度', qc: '质检与新鲜度' };

  return (
    <Card
      title={titleMap[sub] ?? '数据全景'}
      extra={<Tag color="warning">{UNVERIFIED}</Tag>}
      style={{ height: '100%', display: 'flex', flexDirection: 'column' }}
    >
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(10px * var(--density))' }}>
        {sub === 'ov' && renderOv()}
        {sub === 'qc' && renderQc()}
      </div>
      {/* DS-DEV-087：B 类行点击明细（任务执行/质检样本/数据集） */}
      <Drawer open={!!detail} title={detail?.title} width={520} placement="right" onClose={() => setDetail(null)} destroyOnClose>
        {detail?.kind === 'task' && (
          <div style={{ display: 'grid', gridTemplateColumns: '110px 1fr', rowGap: 8, fontSize: 13 }}>
            <span style={{ color: 'var(--text-muted)' }}>任务</span><span>{taskLabel(detail.row?.task_name)} <Text type="secondary" style={{ fontSize: 11 }}>{detail.row?.task_name ?? ''}</Text></span>
            <span style={{ color: 'var(--text-muted)' }}>最后运行</span><span>{detail.row?.latest_timestamp ? String(detail.row.latest_timestamp).replace('T', ' ') : DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>最新结果</span><span>{detail.row?.latest_status == null ? '无数据' : detail.row.latest_status ? '正常' : '异常'}</span>
            <span style={{ color: 'var(--text-muted)' }}>近 7 日通过</span><span>{detail.row?.passed_count ?? DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>近 7 日失败</span><span>{detail.row?.failed_count ?? DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>口径</span><span style={{ color: 'var(--text-secondary)' }}>monitor tasks 实值；通过/失败为近 7 日计数，非逐次历史序列</span>
          </div>
        )}
        {detail?.kind === 'qc' && (
          <div>
            <div style={{ display: 'grid', gridTemplateColumns: '110px 1fr', rowGap: 8, fontSize: 13 }}>
              <span style={{ color: 'var(--text-muted)' }}>核对项</span><span>{detail.row?.item ?? DSH}</span>
              <span style={{ color: 'var(--text-muted)' }}>结果</span><span>{detail.row?.result ?? DSH}</span>
              <span style={{ color: 'var(--text-muted)' }}>口径</span><span>{detail.row?.caliber ?? DSH}</span>
              <span style={{ color: 'var(--text-muted)' }}>时间</span><span>{detail.row?.time ?? DSH}</span>
            </div>
            {detail.row?.k === 'fresh' && (
              <div style={{ marginTop: 12 }}>
                <Text type="secondary" style={{ fontSize: 12 }}>超阈值 / 警告数据集（monitor 实值）</Text>
                <Table
                  rowKey={(r: any) => r.table ?? r.metric ?? 'k'} size="small" bordered pagination={false}
                  style={{ marginTop: 6 }}
                  dataSource={(monitorFreshness?.items ?? []).filter((it: any) => it.passed === false)}
                  locale={{ emptyText: '无超阈值数据集（全部达标）' }}
                  columns={[
                    { title: '数据集', dataIndex: 'table', render: (v: string | null, r: any) => {
                const raw = v ?? r?.metric ?? null;
                return <span title={raw ?? ''}>{datasetLabel(raw)}<span style={{ color: 'var(--text-muted)', fontSize: 11, marginLeft: 6 }}>{raw ?? DSH}</span></span>;
              } },
                    { title: '最后更新', dataIndex: 'latest', width: 110, render: (v: string | null) => v ?? DSH },
                    { title: '距今', dataIndex: 'workday_lag', width: 90, render: (v: number | null) => v != null ? `${v} 工作日` : DSH },
                    { title: '级别', dataIndex: 'level', width: 80, render: (v: string | null) => v ? <Tag color={v === 'warning' ? 'orange' : 'red'}>{v}</Tag> : DSH },
                  ]}
                />
              </div>
            )}
          </div>
        )}
        {detail?.kind === 'fresh' && (
          <div style={{ display: 'grid', gridTemplateColumns: '110px 1fr', rowGap: 8, fontSize: 13 }}>
            <span style={{ color: 'var(--text-muted)' }}>数据集</span><span>{datasetLabel(detail.row?.table ?? detail.row?.metric)} <Text type="secondary" style={{ fontSize: 11 }}>{detail.row?.table ?? detail.row?.metric ?? ''}</Text></span>
            <span style={{ color: 'var(--text-muted)' }}>最后更新</span><span>{detail.row?.latest ?? DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>距今</span><span>{detail.row?.workday_lag != null ? `${detail.row.workday_lag} 工作日` : DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>阈值</span><span>{detail.row?.max_age_hours != null ? `${detail.row.max_age_hours}h` : DSH}</span>
            <span style={{ color: 'var(--text-muted)' }}>新鲜度</span><span>{detail.row?.passed == null ? '无数据' : detail.row.passed ? '达标' : (detail.row.level === 'warning' ? '警告' : '超期')}</span>
            <span style={{ color: 'var(--text-muted)' }}>口径</span><span style={{ color: 'var(--text-secondary)' }}>monitor data-freshness 逐表核对；距今按工作日计</span>
          </div>
        )}
      </Drawer>
    </Card>
  );
};

export default DataView;