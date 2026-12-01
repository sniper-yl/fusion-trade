/** ThemeContext - 深色主题管理（CSS 变量实现）
 *
 * 支持：仅深色（U-1 用户拍板：亮色主题不再提供）。
 * CSS 变量统一管理颜色，ECharts/组件样式自动适配。
 * localStorage 旧值强制覆盖为暗；新会话 body computed bg 必须深色（V1）。
 */
import React, { createContext, useContext, useEffect, useState, ReactNode } from 'react';

export type ThemeMode = 'dark';  // U-1：仅深色，不再提供亮色

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export const ThemeProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  // U-1：默认深色；localStorage 旧值强制覆盖为暗；新会话无需检测直接暗
  const [theme, setTheme] = useState<ThemeMode>('dark');

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute('data-theme', theme);
    // U-1：强制本地存储为深色，避免旧 bright 滞留
    localStorage.setItem('theme', theme);
  }, [theme]);

  return (
    <ThemeContext.Provider value={{ theme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider');
  return ctx;
};

export default ThemeProvider;