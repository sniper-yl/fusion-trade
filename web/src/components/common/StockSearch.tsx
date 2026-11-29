/** StockSearch - 股票搜索（点击触发 SELECT_STOCK 联动打开详情抽屉） */
import React, { useState } from 'react';
import { Modal, Input, Button, List, Tag } from 'antd';
import { useApp } from '../../context/AppContext';
import { api } from '../../api';

export const StockSearch: React.FC = () => {
  const { state, dispatch } = useApp();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  return (
    <Modal title="搜索股票" open={false} onCancel={() => {}} footer={null} width={500}>
      <Input.Search
        placeholder="输入代码/名称/拼音..."
        onSearch={async (v) => {
          setQuery(v);
          setLoading(true);
          try {
            const res = await api.universe('', v, 20, 0);
            setResults(res.items);
          } catch {}
          setLoading(false);
        }}
        loading={loading}
      />
      <List
        rowKey="code"
        size="small"
        dataSource={results}
        renderItem={(item: any) => (
          <List.Item>
            <List.Item.Meta
              title={item.code}
              description={item.name || '—'}
            />
            <Tag>{item.inAdvice ? '今日建议' : '—'}</Tag>
            <Button size="small" onClick={() => dispatch({ type: 'SELECT_STOCK', code: item.code, source: 'search' })}>详情</Button>
          </List.Item>
        )}
      />
    </Modal>
  );
};

export default StockSearch;