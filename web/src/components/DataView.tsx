/** 数据页（D-4）：消费 /api/data/* + /api/monitor/*；禁 ETL 状态/质量台账 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Space, Tag, Select, Input, Alert, Typography, Spin, Empty, Row, Col, Statistic } from 'antd';
import { api, type DataAssetsResp, type DataSyncStatusResp, type EtlLogsResp, type MonitorTasksResp, type MonitorFreshnessResp } from '../api';
import { DATA, UNVERIFIED } from '../copy';

const { Text } = Typography;

export const DataView: React.FC = () => {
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

  return (
    <Card title={DATA.title} extra={<Tag color="warning">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-light)', background: 'var(--bg-tertiary)' }}>
        <Caption text={DATA.desc} />
        <Alert message={DATA.bannedNotice} type="info" showIcon style={{ marginBottom: 8 }} />
      </div>
      <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>
        {loading && <Spin tip="加载中..." style={{ textAlign: 'center', marginTop: 40 }} />}
        {error && <Text type="danger">{error}</Text>}

        {/* 数据资产总览 */}
        <Card title={DATA.assetsTitle} style={{ marginBottom: 16 }}>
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
        <Row gutter={16} style={{ marginBottom: 16 }}>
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
        <Card title={DATA.syncStatus} style={{ marginTop: 16 }}>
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
          style={{ marginTop: 16 }}
        >
          {!monitorTasks?.checkers ? (
            <Empty description={monitorTasks?.reason || '暂无定时任务监控记录'} />
          ) : (
            <Table
              rowKey="task_name" size="small" bordered
              dataSource={monitorTasks.checkers.map(c => ({ ...c, key: c.task_name }))}
              pagination={false}
              columns={[
                {
                  title: '检查项',
                  dataIndex: 'task_name',
                  ellipsis: true,
                },
                {
                  title: '通过',
                  dataIndex: 'passed_count',
                  width: 80,
                  align: 'center' as const,
                  render: (v: number | null) => (v === null || v === undefined) ? <Text type="secondary">—</Text> : v,
                },
                {
                  title: '失败',
                  dataIndex: 'failed_count',
                  width: 80,
                  align: 'center' as const,
                  render: (v: number | null) => {
                    if (v === null || v === undefined) return <Text type="secondary">—</Text>;
                    const color = v === 0 ? '#22c55e' : v < 5 ? '#f59e0b' : '#ef4444';
                    return <Tag color={color}>{v}</Tag>;
                  },
                },
                {
                  title: '最新状态',
                  dataIndex: 'latest_status',
                  width: 100,
                  align: 'center' as const,
                  render: (v: boolean | null) => {
                    if (v === null) return <Tag color="#ef4444">无数据</Tag>;
                    return v ? <Tag color="#22c55e">正常</Tag> : <Tag color="#ef4444">异常</Tag>;
                  },
                },
                {
                  title: '最新消息',
                  dataIndex: 'latest_message',
                  ellipsis: true,
                  render: (v: string | null) => v || '—',
                },
                {
                  title: '最新时间',
                  dataIndex: 'latest_timestamp',
                  width: 160,
                  render: (v: string | null) => v ? v.replace('T', ' ') : '—',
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
          style={{ marginTop: 16 }}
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
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}
