/** 数据页（D-4）：消费 /api/data/* + /api/monitor/*；禁 ETL 状态/质量台账 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Space, Tag, Select, Input, Alert, Typography, Spin, Empty, Row, Col, Statistic } from 'antd';
import { api, type DataAssetsResp, type DataSyncStatusResp, type EtlLogsResp, type MonitorTasksResp, type MonitorFreshnessResp } from '../api';
import { DATA, UNVERIFIED } from '../copy';

const { Text } = Typography;
import { useApp } from '../context/AppContext';

export const DataView: React.FC = () => {
  const { state } = useApp();  // DS-DEV-074：按 activeSub 分支
  const [assets, setAssets] = useState<DataAssetsResp | null>(null);
  const [syncStatus, setSyncStatus] = useState<DataSyncStatusResp | null>(null);
  const [etlLogs, setEtlLogs] = useState<EtlLogsResp | null>(null);
  const [monitorTasks, setMonitorTasks] = useState<MonitorTasksResp | null>(null);
  const [monitorFreshness, setMonitorFreshness] = useState<MonitorFreshnessResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [ingestDataset, setIngestDataset] = useState('vipdoc');
  const [syncDataset, setSyncDataset] = useState('vipdoc');
  const [syncCmd, setSyncCmd] = useState('');

  useEffect(() => {
    const load = async () => {
      setLoading(true); setError('');
      try {
        const [a, s, e, mt, mf] = await Promise.all([
          api.dataAssets(), api.dataSyncStatus(), api.dataEtlLogs(),
          api.monitorTasks(), api.monitorDataFreshness(),
        ]);
        setAssets(a); setSyncStatus(s); setEtlLogs(e);
        setMonitorTasks(mt); setMonitorFreshness(mf);
      } catch (e) { setError(String(e)); }
      finally { setLoading(false); }
    };
    void load();
  }, []);

  const showSyncCmd = async () => {
    try {
      const r = await api.dataSync(syncDataset);
      setSyncCmd(r.windows_command);
    } catch (e) { setError(String(e)); }
  };

  const triggerIngest = async () => {
    try {
      await api.dataIngest(ingestDataset);
      const e = await api.dataEtlLogs();
      setEtlLogs(e);
    } catch (e) { setError(String(e)); }
  };

  const datasets = Object.keys(syncStatus?.datasets ?? {});

  // DS-DEV-074：子页内容区分——ov/qc 互异
  const sub = state.activeSub;

  return (
    <>
    {sub === 'ov' && (
    <Card title={DATA.title} extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: 'calc(8px * var(--density)) calc(12px * var(--density))', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={DATA.desc} />
        <Alert message={DATA.bannedNotice} type="info" showIcon style={{ marginBottom: 'calc(8px * var(--density))' }} />
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 'calc(12px * var(--density))' }}>
        {loading && <Spin tip="加载中..." style={{ textAlign: 'center', marginTop: 'calc(40px * var(--density))' }} />}
        {error && <Text type="danger">{error}</Text>}

        {/* 数据资产总览 */}
        <Card title={DATA.assetsTitle} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Table
            rowKey="name" size="small" bordered
            dataSource={assets?.assets ?? []}
            pagination={{ pageSize: 10, showSizeChanger: false }}
            columns={[
              { title: DATA.assetsCols[0], dataIndex: 'name' },
              { title: DATA.assetsCols[1], dataIndex: 'kind', width: 80 },
              { title: DATA.assetsCols[2], dataIndex: 'cover_start', width: 110 },
              { title: DATA.assetsCols[3], dataIndex: 'cover_end', width: 110 },
              { title: DATA.assetsCols[4], dataIndex: 'frequency', width: 80 },
              { title: DATA.assetsCols[5], dataIndex: 'quality_status', width: 120, render: (v: string) =>
                v === 'ok' ? <Tag color="green">ok</Tag> : <Tag color="orange">{v}</Tag> },
              { title: DATA.assetsCols[6], dataIndex: 'notes', ellipsis: true },
            ]}
          />
        </Card>

        {/* 同步 / 入库 两按钮 */}
        <Row gutter={16} style={{ marginBottom: 'calc(16px * var(--density))' }}>
          <Col span={12}>
            <Card title={DATA.syncTitle}>
              <Space direction="vertical" style={{ width: '100%' }}>
                <Select
                  value={syncDataset}
                  options={datasets.map(d => ({ value: d, label: d }))}
                  onChange={(v) => setSyncDataset(v)}
                  style={{ width: '100%' }}
                />
                <Button type="primary" onClick={showSyncCmd}>{DATA.syncCopy}</Button>
                {syncCmd && (
                  <Input value={syncCmd} readOnly size="small" style={{ fontFamily: 'monospace', fontSize: 11 }} />
                )}
                <Caption text={DATA.syncCaption} />
              </Space>
            </Card>
          </Col>
          <Col span={12}>
            <Card title={DATA.ingestTitle}>
              <Space direction="vertical" style={{ width: '100%' }}>
                <Select
                  value={ingestDataset}
                  onChange={(v) => setIngestDataset(v)}
                  style={{ width: '100%' }}
                  options={[
                    { value: 'vipdoc', label: DATA.ingestVipdoc },
                    { value: 'minline', label: DATA.ingestMinline },
                    { value: 'xdxr', label: DATA.ingestXdxr },
                  ]}
                />
                <Button type="primary" onClick={triggerIngest}>触发入库</Button>
                <Caption text={DATA.ingestCaption} />
              </Space>
            </Card>
          </Col>
        </Row>

        {/* 执行留痕 */}
        <Card title={DATA.etlTitle}>
          <Caption text={DATA.etlCaption} />
          <Table
            rowKey="ts" size="small" bordered
            dataSource={etlLogs?.logs ?? []}
            pagination={{ pageSize: 8, showSizeChanger: false }}
            columns={[
              { title: DATA.etlCols[0], dataIndex: 'ts' },
              { title: DATA.etlCols[1], dataIndex: 'action' },
              { title: DATA.etlCols[2], dataIndex: 'dataset' },
              { title: DATA.etlCols[3], dataIndex: 'mode' },
              { title: DATA.etlCols[4], dataIndex: 'files' },
              { title: DATA.etlCols[5], dataIndex: 'bytes' },
              { title: DATA.etlCols[6], dataIndex: 'status' },
              { title: DATA.etlCols[7], dataIndex: 'detail', ellipsis: true },
            ]}
          />
        </Card>

        {/* 同步状态查询（Ubuntu 侧 mtime） */}
        <Card title={DATA.syncStatus} style={{ marginTop: 'calc(16px * var(--density))' }}>
          <Table
            rowKey="key" size="small" bordered
            dataSource={Object.entries(syncStatus?.datasets ?? {}).map(([k, v]: [string, any]) => ({ key: k, ...v }))}
            pagination={false}
            columns={[
              { title: '数据集', dataIndex: 'key' },
              { title: '最新 mtime', dataIndex: 'latest_mtime', render: (v: string | null) => v || '—' },
              { title: '路径', dataIndex: 'path' },
            ]}
          />
        </Card>

        {/* DS-DEV-037 R-3：定时任务运行状态（红黄绿两块 + 最近刷新时间） */}
        <Card
          title={monitorTasks?.date ? `定时任务运行状态 · ${monitorTasks.date}` : '定时任务运行状态'}
          extra={
            monitorTasks?.latest_timestamp ? (
              <Text type="secondary" style={{ fontSize: 12 }}>
                最近刷新：{monitorTasks.latest_timestamp.replace('T', ' ')}
              </Text>
            ) : null
          }
          style={{ marginTop: 'calc(16px * var(--density))' }}
        >
          {!monitorTasks?.checkers ? (
            <Empty description={monitorTasks?.reason || '暂无定时任务监控记录'} />
          ) : (
            <Table
              rowKey="task_name" size="small" bordered
              dataSource={monitorTasks.checkers.map(c => ({ ...c, key: c.task_name }))}
              pagination={false}
              /* DS-DEV-072 ⑫：6 列规格 + scroll x（720px 宽完整显示，附件 §5.1-④ 根因=列溢出被裁）；
                 成功率与柱状图同行（inline-flex，成功率由 passed/failed 事实计算禁编造） */
              scroll={{ x: 'max-content' }}
              columns={[
                {
                  title: '检查项',
                  dataIndex: 'task_name',
                  ellipsis: true,
                },
                {
                  title: '通过',
                  dataIndex: 'passed_count',
                  width: 64,
                  align: 'center' as const,
                  render: (v: number | null) => (v === null || v === undefined) ? <Text type="secondary">—</Text> : v,
                },
                {
                  title: '失败',
                  dataIndex: 'failed_count',
                  width: 64,
                  align: 'center' as const,
                  render: (v: number | null) => {
                    if (v === null || v === undefined) return <Text type="secondary">—</Text>;
                    const color = v === 0 ? 'var(--color-green)' : v < 5 ? 'var(--warn-yellow)' : 'var(--color-red)';
                    return <Tag color={color} style={{ color: '#fff' }}>{v}</Tag>;
                  },
                },
                {
                  title: '最新状态',
                  dataIndex: 'latest_status',
                  width: 100,
                  align: 'center' as const,
                  render: (v: boolean | null) => {
                    if (v === null) return <Tag color="error">无数据</Tag>;
                    return v ? <Tag color="success">正常</Tag> : <Tag color="error">异常</Tag>;
                  },
                },
                {
                  title: '成功率(7日)',
                  dataIndex: 'passed_count',
                  width: 140,
                  render: (_v: number | null, r: any) => {
                    const p = Number(r.passed_count ?? 0), f = Number(r.failed_count ?? 0);
                    const total = p + f;
                    if (total === 0) return <Text type="secondary">—</Text>; /* 无数据禁填 0 */
                    const rate = p / total;
                    const pctTxt = `${(rate * 100).toFixed(1)}%`;
                    return (
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 'calc(6px * var(--density))', fontVariantNumeric: 'tabular-nums' }}>
                        <span>{pctTxt}</span>
                        <span style={{ display: 'inline-block', width: 56, height: 6, background: 'var(--bg-hover)', borderRadius: 3, overflow: 'hidden' }}>
                          <span style={{ display: 'block', height: '100%', width: `${(rate * 100).toFixed(1)}%`, background: rate >= 0.99 ? 'var(--color-green)' : rate >= 0.95 ? 'var(--warn-orange)' : 'var(--color-red)' }} />
                        </span>
                      </span>
                    );
                  },
                },
                {
                  title: '最新时间',
                  dataIndex: 'latest_timestamp',
                  width: 150,
                  render: (v: string | null, r: any) => (
                    <span title={(r.latest_message || '').slice(0, 200) || undefined}>
                      {v ? v.replace('T', ' ') : '—'}
                    </span>
                  ),
                },
              ]}
            />
          )}
        </Card>

        {/* DS-DEV-037 R-3：数据到位新鲜度（按表红黄绿） */}
        <Card
          title={monitorFreshness?.date ? `数据到位新鲜度 · ${monitorFreshness.date}` : '数据到位新鲜度'}
          extra={
            monitorFreshness?.latest_timestamp ? (
              <Text type="secondary" style={{ fontSize: 12 }}>
                最近刷新：{monitorFreshness.latest_timestamp.replace('T', ' ')}
              </Text>
            ) : null
          }
          style={{ marginTop: 'calc(16px * var(--density))' }}
        >
          {!monitorFreshness?.items ? (
            <Empty description={monitorFreshness?.reason || '暂无数据新鲜度记录'} />
          ) : (
            <Table
              rowKey="table" size="small" bordered
              dataSource={monitorFreshness.items.map(it => ({ ...it, key: it.table || it.metric || 'unknown' }))}
              pagination={false}
              columns={[
                {
                  title: '表',
                  dataIndex: 'table',
                  ellipsis: true,
                  render: (v: string | null) => v || '—',
                },
                {
                  title: '最新',
                  dataIndex: 'latest',
                  width: 180,
                  render: (v: string | null) => v || '—',
                },
                {
                  title: '滞后(小时)',
                  dataIndex: 'age_hours',
                  width: 100,
                  align: 'center' as const,
                  render: (v: number | null) => v === null || v === undefined ? '—' : v.toFixed(1),
                },
                {
                  title: '工作日滞后',
                  dataIndex: 'workday_lag',
                  width: 100,
                  align: 'center' as const,
                  render: (v: number | null) => v === null || v === undefined ? '—' : v,
                },
                {
                  title: '状态',
                  dataIndex: 'level',
                  width: 100,
                  align: 'center' as const,
                  render: (v: string | null, record: any) => {
                    if (record.passed === null || record.passed === undefined) return <Tag color="#ef4444">无数据</Tag>;
                    if (record.passed) return <Tag color="#22c55e">正常</Tag>;
                    return <Tag color="#ef4444">{v === 'critical' ? '严重' : v === 'warning' ? '警告' : '异常'}</Tag>;
                  },
                },
                {
                  title: '说明',
                  dataIndex: 'message',
                  ellipsis: true,
                  render: (v: string | null) => v || '—',
                },
              ]}
            />
          )}
        </Card>
      </div>
    </Card>
    )}

    {sub === 'qc' && (
      <Card title="质检与新鲜度（qc）" extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
        <div style={{ flex: 1, overflow: 'auto', padding: 'calc(12px * var(--density))' }}>
          <Card title="质检对拍 5 项" style={{ marginBottom: 'calc(16px * var(--density))' }}>
            <Empty description="THS/东财对拍一致率明细属质检计算数据层（qcSampleSize/qcConsistencyMin，§8 非目标：不新增后端）——如实空态，禁 mock" />
          </Card>
          <Card title="数据到位新鲜度矩阵（8 列）" style={{ marginBottom: 'calc(16px * var(--density))' }}>
            {monitorFreshness?.items && monitorFreshness.items.length > 0 ? (
              <Table rowKey="key" size="small" bordered pagination={false}
                dataSource={monitorFreshness.items.map((it: any) => ({ ...it, key: it.table || it.metric || 'unknown' }))}
                columns={[
                  { title: '数据集', dataIndex: 'table', render: (v: string | null) => v || '—' },
                  { title: '覆盖行数', render: () => '—' },
                  { title: '最后更新', dataIndex: 'latest', render: (v: string | null) => v ? v.replace('T', ' ') : '—' },
                  { title: '距今(小时)', dataIndex: 'age_hours', render: (v: number | null) => v == null ? '—' : v },
                  { title: '阈值(小时)', dataIndex: 'max_age_hours', render: (v: number | null) => v == null ? '—' : v },
                  { title: '近7日运行', render: () => '—' },
                  { title: '新鲜度', dataIndex: 'passed', render: (v: boolean | null) => v === null ? '—' : (v ? <Tag color="green">达标</Tag> : <Tag color="red">超期</Tag>) },
                  { title: '主源', dataIndex: 'level', render: (v: string | null) => v || '—' },
                ]} />
            ) : <Empty description={monitorFreshness?.reason || '暂无数据新鲜度记录'} />}
          </Card>
        </div>
      </Card>
    )}
    </>
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 'calc(12px * var(--density))' }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}
