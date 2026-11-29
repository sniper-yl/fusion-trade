/** 数据页（D-4）：消费 /api/data/*；禁 ETL 状态/质量台账 */
import React, { useEffect, useState } from 'react';
import { Card, Table, Button, Space, Tag, Select, Input, Alert, Typography, Spin, Empty, Row, Col, Statistic } from 'antd';
import { api, type DataAssetsResp, type DataSyncStatusResp, type EtlLogsResp } from '../api';
import { DATA, UNVERIFIED } from '../copy';

const { Text } = Typography;

export const DataView: React.FC = () => {
  const [assets, setAssets] = useState<DataAssetsResp | null>(null);
  const [syncStatus, setSyncStatus] = useState<DataSyncStatusResp | null>(null);
  const [etlLogs, setEtlLogs] = useState<EtlLogsResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [ingestDataset, setIngestDataset] = useState('vipdoc');
  const [syncDataset, setSyncDataset] = useState('vipdoc');
  const [syncCmd, setSyncCmd] = useState('');

  useEffect(() => {
    const load = async () => {
      setLoading(true); setError('');
      try {
        const [a, s, e] = await Promise.all([
          api.dataAssets(), api.dataSyncStatus(), api.dataEtlLogs(),
        ]);
        setAssets(a); setSyncStatus(s); setEtlLogs(e);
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
    <Card title={DATA.title} extra={<Tag color="default">{UNVERIFIED}</Tag>} style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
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
      </div>
    </Card>
  );
};

function Caption({ text }: { text: string }) {
  return <div style={{ marginBottom: 12 }}><Text type="secondary" style={{ fontSize: 12 }}>{text}</Text></div>;
}
