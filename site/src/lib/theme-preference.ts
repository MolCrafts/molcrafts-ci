import { useState, useSyncExternalStore } from "react";

export type ThemeChoice = "system" | ThemeMode;
type ThemeMode = "light" | "dark";
const key = "molci.colorMode";
const system = window.matchMedia("(prefers-color-scheme: dark)");

const contrast = window.matchMedia("(forced-colors: active)");
function subscribeContrast(notify: () => void) {
  contrast.addEventListener("change", notify);
  return () => contrast.removeEventListener("change", notify);
}
function subscribe(notify: () => void) {
  system.addEventListener("change", notify);
  return () => system.removeEventListener("change", notify);
}

export function useThemePreference() {
  const highContrast = useSyncExternalStore(subscribeContrast, () => contrast.matches);
  const dark = useSyncExternalStore(subscribe, () => system.matches);
  const [choice, setChoice] = useState<ThemeChoice>(() => {
    try {
      const stored = localStorage.getItem(key);
      return stored === "dark" || stored === "light" ? stored : "system";
    } catch {
      return "system";
    }
  });
  function select(mode: ThemeChoice) {
    setChoice(mode);
    try {
      if (mode === "system") localStorage.removeItem(key);
      else localStorage.setItem(key, mode);
    } catch {
      // The session choice also works when storage is disabled.
    }
  }
  return {
    choice,
    mode: choice === "system" ? (dark ? ("dark" as const) : ("light" as const)) : choice,
    setChoice: select,
    highContrast,
  };
}
