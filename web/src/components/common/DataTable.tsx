/** DataTable 通用表格（DS-DEV-305 · B3-① / item-37）
 *
 * 七项能力：①表头排序 ②条件筛选 ③列显隐（localStorage 保持）④列宽拖拽（原生指针事件，零新依赖）
 * ⑤数值列右对齐 ⑥虚拟滚动（行数 ≥ virtualThreshold 自动启用，阈值由调用方声明）
 * ⑦导出 CSV（应用列显隐，UTF-8 BOM，缺失值导出「—」不填 0）
 *
 * 口径：不新增 npm 依赖；间距走密度变量；等宽数字字体沿用 tabular-nums；缺数据一律「—」。
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Table, Button, Checkbox, Dropdown, Space } from 'antd';
import type { ColumnsType } from 'antd/es/table';

export type DTCol = {
  /** 列唯一键（列显隐持久化用，须稳定） */
  key: string;
  title: React.ReactNode;
  dataIndex?: string;
  width?: number;
  fixed?: 'left' | 'right';
  /** 数值列：右对齐 + tabular-nums；默认按数值排序 */
  numeric?: boolean;
  /** 排序取值（默认取 dataIndex 原值；numeric 时转数字） */
  sortValue?: (r: any) => number | string | null | undefined;
  /** 筛选：可选项与取值函数（都提供才启用列筛选） */
  filterOptions?: { text: string; value: string }[];
  filterValue?: (r: any) => string;
  render?: (v: any, r: any) => React.ReactNode;
  /** 导出取值（默认取 dataIndex；无值导出「—」） */
  csvValue?: (r: any) => string | null | undefined;
};

export type DataTableProps = {
  /** 列显隐 localStorage 命名空间（不同表须不同） */
  tableKey: string;
  columns: DTCol[];
  dataSource: any[];
  rowKey: string | ((r: any) => string);
  onRow?: (r: any) => any;
  pageSize?: number;
  scrollY?: number;
  /** 虚拟滚动阈值：行数 ≥ 该值且提供了 scrollY 时启用（默认 200，调用方可覆盖） */
  virtualThreshold?: number;
  emptyText?: string;
  /** 导出文件名（不含扩展名）；默认 data */
  exportName?: string;
};

const LS_PREFIX = 'dt.cols.';
const MIN_W = 40;

const loadVisible = (tableKey: string, keys: string[]): string[] => {
  try {
    const raw = localStorage.getItem(LS_PREFIX + tableKey);
    if (!raw) return keys;
    const arr = JSON.parse(raw);
    if (!Array.isArray(arr)) return keys;
    // 只保留仍存在的列键（列结构演进时安全降级）
    const kept = arr.filter((k: any) => typeof k === 'string' && keys.includes(k));
    return kept.length ? kept : keys;
  } catch { return keys; }
};

export const DataTable: React.FC<DataTableProps> = ({
  tableKey, columns, dataSource, rowKey, onRow,
  pageSize = 20, scrollY, virtualThreshold = 200, emptyText, exportName = 'data',
}) => {
  const allKeys = useMemo(() => columns.map((c) => c.key), [columns]);
  const [visible, setVisible] = useState<string[]>(() => loadVisible(tableKey, allKeys));
  const [widths, setWidths] = useState<Record<string, number>>({});
  const dragRef = useRef<{ key: string; startX: number; startW: number } | null>(null);
  // DS-DEV-305R：容器宽度（决定是否可启用 antd 虚拟滚动——虚拟表不支持横向滚动）
  const wrapRef = useRef<HTMLDivElement>(null);
  const [containerW, setContainerW] = useState(0);
  useEffect(() => {
    const el = wrapRef.current; if (!el) return;
    const ro = new ResizeObserver((entries) => setContainerW(entries[0].contentRect.width));
    ro.observe(el);
    setContainerW(el.clientWidth);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    try { localStorage.setItem(LS_PREFIX + tableKey, JSON.stringify(visible)); } catch { /* 存储不可用时如实忽略 */ }
  }, [tableKey, visible]);

  // 列宽拖拽（原生指针事件，零依赖）
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      const d = dragRef.current; if (!d) return;
      const w = Math.max(MIN_W, d.startW + (e.clientX - d.startX));
      setWidths((prev) => ({ ...prev, [d.key]: w }));
    };
    const onUp = () => { dragRef.current = null; document.body.style.cursor = ''; };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    return () => { window.removeEventListener('pointermove', onMove); window.removeEventListener('pointerup', onUp); };
  }, []);

  const antCols: ColumnsType<any> = useMemo(() => {
    const shown = columns.filter((c) => visible.includes(c.key));
    return shown.map((c) => {
      const col: any = {
        key: c.key,
        title: c.title,
        dataIndex: c.dataIndex,
        width: widths[c.key] ?? c.width,
        fixed: c.fixed,
        align: c.numeric ? 'right' : undefined,
        render: c.render,
        onCell: c.numeric
          ? () => ({ style: { fontVariantNumeric: 'tabular-nums' as const } })
          : undefined,
        // ④ 列宽拖拽手柄（挂在表头右边缘；data-col-key 供 header.cell 定位列）
        onHeaderCell: () => ({
          'data-col-key': c.key,
          style: { position: 'relative' as const },
        } as any),
      };
      // ② 条件筛选
      if (c.filterOptions && c.filterValue) {
        col.filters = c.filterOptions;
        col.onFilter = (val: any, r: any) => String(c.filterValue!(r)) === String(val);
      }
      // ① 表头排序（antd 三态：升 → 降 → 还原）
      const sv = c.sortValue;
      if (sv || c.numeric) {
        col.sorter = (a: any, b: any) => {
          const pick = (r: any) => {
            const raw = sv ? sv(r) : (c.dataIndex ? r?.[c.dataIndex] : null);
            if (raw == null || raw === '') return null;
            return c.numeric ? Number(raw) : raw;
          };
          const va = pick(a); const vb = pick(b);
          if (va == null && vb == null) return 0;
          if (va == null) return 1;   // 缺失值排最后
          if (vb == null) return -1;
          if (typeof va === 'number' && typeof vb === 'number') return va - vb;
          return String(va).localeCompare(String(vb));
        };
      }
      return col;
    });
  }, [columns, visible, widths]);

  // DS-DEV-305R（PM-1340 打回）：antd 虚拟表不支持横向滚动（表体裁剪层 overflow:hidden 且无同步横向滚动容器）。
  // 口径：表宽 ≤ 容器宽（虚拟安全）且行数达阈值 → 虚拟；表宽 > 容器宽 → 不启用虚拟，走 antd 常规横向滚动（.ant-table-content）。
  const totalWidth = antCols.reduce((sum: number, c: any) => sum + (Number(c?.width) || 120), 0);
  const virtualFits = containerW === 0 || totalWidth <= containerW;
  const useVirtual = !!scrollY && dataSource.length >= virtualThreshold && virtualFits;

  // ⑦ 导出 CSV（应用列显隐；UTF-8 BOM；缺失「—」）
  const onExport = useCallback(() => {
    const shown = columns.filter((c) => visible.includes(c.key));
    const cell = (r: any, c: DTCol): string => {
      const raw = c.csvValue ? c.csvValue(r) : (c.dataIndex ? r?.[c.dataIndex] : undefined);
      if (raw == null || raw === '') return '—';
      return String(raw);
    };
    const esc = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
    const head = shown.map((c) => esc(typeof c.title === 'string' ? c.title : c.key)).join(',');
    const body = dataSource.map((r) => shown.map((c) => esc(cell(r, c))).join(',')).join('\n');
    const csv = '\uFEFF' + head + '\n' + body + '\n';
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `${exportName}-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, [columns, visible, dataSource, exportName]);

  const colMenu = (
    <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 6, padding: 'calc(6px * var(--density)) calc(8px * var(--density))', maxHeight: 320, overflow: 'auto' }}>
      {columns.map((c) => (
        <label key={c.key} style={{ display: 'block', fontSize: 12, padding: '2px 0', whiteSpace: 'nowrap' }}>
          <Checkbox
            checked={visible.includes(c.key)}
            onChange={() => setVisible((prev) => (prev.includes(c.key) ? prev.filter((k) => k !== c.key) : [...prev, c.key]))}
          >
            {typeof c.title === 'string' ? c.title : c.key}
          </Checkbox>
        </label>
      ))}
    </div>
  );

  return (
    <div data-dt={tableKey}>
      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 'calc(6px * var(--density))', marginBottom: 'calc(6px * var(--density))' }}>
        <Dropdown dropdownRender={() => colMenu} trigger={['click']}>
          <Button size="small">列设置</Button>
        </Dropdown>
        <Button size="small" onClick={onExport}>导出 CSV</Button>
      </div>
      {/* DS-DEV-305R：虚拟模式 antd 不生成 .ant-table-content，表格会把卡片撑宽且无横向滚动；
          此处补一层横向滚动容器（overflow:auto 使 min-content 归零，卡片可缩到栅格宽度） */}
      <div data-dt-scroll="" ref={wrapRef} style={{ overflowX: 'auto' }}>
      <Table
        rowKey={rowKey as any}
        size="small"
        bordered
        dataSource={dataSource}
        columns={antCols}
        onRow={onRow as any}
        locale={{ emptyText: emptyText ?? '暂无数据（如实空态，禁 mock）' }}
        scroll={{ x: useVirtual ? totalWidth : 'max-content', ...(scrollY ? { y: scrollY } : {}) }}
        virtual={useVirtual || undefined}
        pagination={useVirtual ? false : { pageSize, showSizeChanger: false }}
        // ④ 列宽拖拽：表头单元格右缘 6px 命中区（不新增可见元素，hover 显示 col-resize）
        components={{
          header: {
            cell: (props: any) => {
              const { onPointerDown, style, children, ...rest } = props;
              const key = props['data-col-key'];
              return (
                <th {...rest} style={style}>
                  {children}
                  <span
                    data-col-key={key}
                    onPointerDown={(e) => {
                      if (!key) return;
                      e.preventDefault(); e.stopPropagation();
                      const th = (e.currentTarget as HTMLElement).parentElement as HTMLElement;
                      dragRef.current = { key, startX: e.clientX, startW: th?.offsetWidth ?? MIN_W };
                      document.body.style.cursor = 'col-resize';
                    }}
                    style={{ position: 'absolute', top: 0, right: -3, width: 6, height: '100%', cursor: 'col-resize', userSelect: 'none', zIndex: 2 }}
                  />
                </th>
              );
            },
          },
        }}
      />
      </div>
    </div>
  );
};

export default DataTable;
