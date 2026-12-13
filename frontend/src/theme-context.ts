import { createContext, useContext } from 'react'

export type ThemeState = { dark: boolean, toggle: () => void }
export const ThemeContext = createContext<ThemeState | null>(null)

export function useTheme() {
  const theme = useContext(ThemeContext)
  if (!theme) throw new Error('ThemeProvider is missing')
  return theme
}
