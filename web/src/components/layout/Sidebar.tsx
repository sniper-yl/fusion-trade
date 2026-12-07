/** Sidebar - 一级业务模块导航（DS-DEV-072 #1，DS-AR-070 #1 裁定采纳 to-be 两级导航）
 *
 * 模块/子页清单由后端 /api/nav/modules 返回（MODULES 唯一可信来源，附件 §6 红线2 前端禁写死）。
 * 平铺 6 项（看板/选股/实盘/验证/数据/设置），每项名称在上、描述小字在下；
 * 不加分组标题（附件 §3.2 已推翻「分组标题」做法）。
 * 1000px 以下收为 48px 图标轨（--bp-lg 断点，附件 §4.1/#3 裁定）。
 * as-is「标的池速览」结构已废止（DS-AR-070 #1）；watchlist 数据由各业务子页承载。
 */
import React, { useEffect, useState } from 'react';
import { useApp } from '../../context/AppContext';
import { api } from '../../api';

export interface NavModule {
  key: string;
  title: string;
  desc: string;
  subs: { key: string; label: string }[];
}

// MODULE_VIEW：模块默认落地的 legacy 视图（MainView 按 activeTab 渲染；不写死清单只映射视图）
const MODULE_VIEW: Record<string, string> = {
  dash: 'dashboard', watch: 'watch', live: 'watch', bt: 'backtest', data: 'data', set: 'settings',
};

export const Sidebar: React.FC = () => {
  const { state, dispatch } = useApp();
  const [modules, setModules] = useState<NavModule[]>([]);

  useEffect(() => {
    // MODULES 后端返回（R2：前端不写死）；失败=空态如实（不 mock 模块清单）
    api.navModules()
      .then((r) => setModules(r.modules ?? []))
      .catch(() => setModules([]));
  }, []);

  const go = (m: NavModule) => {
    const firstSub = m.subs[0]?.key ?? '';
    dispatch({
      type: 'SET_NAV',
      module: m.key,
      sub: firstSub,
      view: (MODULE_VIEW[m.key] ?? 'dashboard') as any,
    });
  };

  return (
    <aside className="side-modules" aria-label="一级业务模块导航">
      {modules.length > 0 ? (
        modules.map((m) => (
          <button
            key={m.key}
            className={`side-module ${state.activeModule === m.key ? 'active' : ''}`}
            aria-current={state.activeModule === m.key ? 'page' : undefined}
            onClick={() => go(m)}
            title={m.title}
          >
            <span className="side-module-title">{m.title}</span>
            <span className="side-module-desc">{m.desc}</span>
          </button>
        ))
      ) : (
        <div className="side-module-empty" style={{ fontSize: 11, color: 'var(--text-muted)', padding: 'calc(12px * var(--density))' }}>
          导航加载中…
        </div>
      )}
    </aside>
  );
};

export default Sidebar;
