import { useTheme } from '../context/ThemeContext';

export function useChartTheme() {
  const { theme } = useTheme();
  const isDark = theme === 'dark';

  return {
    isDark,
    gridStroke: isDark ? '#334155' : '#e2e8f0',
    axisStroke: isDark ? '#94a3b8' : '#64748b',
    tooltipStyle: {
      backgroundColor: isDark ? '#0f172a' : '#ffffff',
      borderColor: isDark ? '#334155' : '#e2e8f0',
      borderRadius: '8px',
      color: isDark ? '#f1f5f9' : '#0f172a',
      fontSize: '12px',
    },
    legendStyle: {
      color: isDark ? '#cbd5e1' : '#334155',
      fontSize: '12px',
    },
  };
}
