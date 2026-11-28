import { createContext, useContext, useEffect, useState, ReactNode } from "react";

type Theme = "dark" | "vampire";
const Ctx = createContext<{ theme: Theme; setTheme: (t: Theme) => void }>({
  theme: "dark",
  setTheme: () => {},
});

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(
    (localStorage.getItem("wp_theme") as Theme) || "dark"
  );
  useEffect(() => {
    document.documentElement.classList.toggle("theme-vampire", theme === "vampire");
    localStorage.setItem("wp_theme", theme);
  }, [theme]);
  return <Ctx.Provider value={{ theme, setTheme }}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);