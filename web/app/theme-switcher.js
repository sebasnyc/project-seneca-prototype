'use client';

import { useEffect, useState } from 'react';

const themes = {
  ivory: 'Seneca Ivory',
  arctic: 'Arctic',
  monochrome: 'Monochrome HUD',
  'night-city': 'Night City',
  'neon-noir': 'Neon Noir',
  'terminal-green': 'Terminal Green',
};
const key = 'seneca-web-theme';

export default function ThemeSwitcher() {
  const [theme, setTheme] = useState('ivory');

  useEffect(() => {
    try {
      const saved = localStorage.getItem(key);
      if (Object.hasOwn(themes, saved)) {
        document.documentElement.dataset.theme = saved;
        setTheme(saved);
      }
    } catch {}
  }, []);

  function select(event) {
    const value = event.target.value;
    document.documentElement.dataset.theme = value;
    setTheme(value);
    try {
      localStorage.setItem(key, value);
    } catch {}
  }

  return <label className="theme-control">Theme
    <select value={theme} onChange={select}>
      {Object.entries(themes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
  </label>;
}
