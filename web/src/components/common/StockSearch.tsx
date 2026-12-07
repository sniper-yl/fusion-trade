/** StockSearch - 股票搜索（受控弹窗；消费 /api/search 代码+名称模糊检索，禁 mock）
 *
 * R-A (DS-DEV-030 续令②)：TopBar ⌘K 接线；结果点击 → SELECT_STOCK 联动详情抽屉（闭环）。
 */
import React, { useState } from 'react';
import { Modal, Input, Button, List, Tag, Empty, Spin, Space } from 'antd';
import { useApp } from '../../context/AppContext';
import { api, type SearchResp } from '../../api';

interface StockSearchProps {
  open?: boolean;
  onClose?: () => void;
}

export const StockSearch: React.FC<StockSearchProps> = ({ open = false, onClose }) => {
  const { dispatch } = useApp();
  const [results, setResults] = useState<SearchResp['items']>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  const doSearch = async (v: string) => {
    setLoading(true);
    setSearched(true);
    try {
      const res = await api.search(v);
      setResults(res.items);
    } catch {
      setResults([]);
    }
    setLoading(false);
  };

  return (
    <Modal
      title="搜索股票"
      open={open}
      onCancel={() => onClose?.()}
      footer={null}
      width={500}
      destroyOnClose
    >
      <Input.Search
        placeholder="输入代码或名称（如 600519 / 茅台）"
        autoFocus
        onSearch={doSearch}
        loading={loading}
        allowClear
        enterButton="搜索"
      />
      <div style={{ marginTop: 'calc(12px * var(--density))', minHeight: 120 }}>
        {loading ? (
          <div style={{ textAlign: 'center', padding: 'calc(24px * var(--density))' }}><Spin /></div>
        ) : !searched ? (
          <Empty description="输入代码或名称检索（如 600519 / 茅台）" image={Empty.PRESENTED_IMAGE_SIMPLE} />
        ) : results.length === 0 ? (
          <Empty description="无匹配结果" image={Empty.PRESENTED_IMAGE_SIMPLE} />
        ) : (
          <List
            rowKey="code"
            size="small"
            dataSource={results}
            renderItem={(item) => (
              <List.Item
                style={{ cursor: 'pointer' }}
                onClick={() => {
                  dispatch({ type: 'SELECT_STOCK', code: item.code, source: 'search' });
                  onClose?.();
                }}
                actions={[
                  <Button key="detail" size="small">详情</Button>,
                ]}
              >
                <List.Item.Meta
                  title={
                    <Space>
                      <span>{item.code}</span>
                      {item.status === '正常' ? <Tag color="green">正常</Tag> : item.status ? <Tag>{item.status}</Tag> : null}
                    </Space>
                  }
                  description={item.name || '—'}
                />
              </List.Item>
            )}
          />
        )}
      </div>
    </Modal>
  );
};

export default StockSearch;