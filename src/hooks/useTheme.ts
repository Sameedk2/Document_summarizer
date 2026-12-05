import { useCallback, useState } from "react";

export type Theme = "light" | "dark";
const STORAGE_KEY = "marginalia.theme";

function current(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(current);

  const toggle = useCallback(() => {
    const next: Theme = current() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* preference just will not persist */
    }
    setTheme(next);
  }, []);

  return { theme, toggle };
}
