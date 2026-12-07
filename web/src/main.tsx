import React from 'react';
import ReactDOM from 'react-dom/client';
import 'antd/dist/reset.css';
import App from './App';
import './styles.css';
// DS-DEV-073：启动即应用 localStorage 密度档（刷新保持——不能只在设置页挂载时应用，
// 否则刷新落默认看板页不触发 SettingsView，密度回退 CSS 默认值）
import { getStoredDensity, applyDensity } from './components/SettingsView';
applyDensity(getStoredDensity());

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
