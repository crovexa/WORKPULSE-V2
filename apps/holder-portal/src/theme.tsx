import { createContext, useContext, useEffect, useState, ReactNode } from "react";

export type Theme = "dark" | "vampire" | "light";
const Ctx = createContext<{ theme: Theme; setTheme: (t: Theme) => void }>({
  theme: "dark",
  setTheme: () => {},
});

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(
    (localStorage.getItem("wp_theme") as Theme) || "dark"
  );
  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove("theme-dark", "theme-vampire", "theme-light");
    root.classList.add(`theme-${theme}`);
    localStorage.setItem("wp_theme", theme);
  }, [theme]);
  return <Ctx.Provider value={{ theme, setTheme }}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);