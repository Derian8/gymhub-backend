const themeStorageKey = 'gymhub-theme'
try {
  const savedTheme = localStorage.getItem(themeStorageKey)
  const savedState = JSON.parse(localStorage.getItem('gymhub-auth') || '{}')
  const legacyTheme = savedState?.state?.theme
  const theme = savedTheme === 'light' || savedTheme === 'dark'
    ? savedTheme
    : legacyTheme === 'light' || legacyTheme === 'dark'
      ? legacyTheme
      : 'dark'
  localStorage.setItem(themeStorageKey, theme)
  document.documentElement.classList.toggle('dark', theme === 'dark')
  document.documentElement.style.colorScheme = theme
} catch {
  document.documentElement.classList.add('dark')
  document.documentElement.style.colorScheme = 'dark'
}
