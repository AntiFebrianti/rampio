try {
  document.documentElement.dataset.theme = localStorage.getItem('DFM_THEME') === 'DARK' ? 'dark' : 'light'
} catch {
  document.documentElement.dataset.theme = 'light'
}
