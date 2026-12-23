// true bila lebar layar HP (sama dengan batas "md" di CSS)
import { useSyncExternalStore } from 'react'

const vQuery = window.matchMedia('(max-width: 767px)')

function subscribe(pChanged) {
  vQuery.addEventListener('change', pChanged)
  return () => vQuery.removeEventListener('change', pChanged)
}

export default function useMobile() {
  return useSyncExternalStore(subscribe, () => vQuery.matches)
}
