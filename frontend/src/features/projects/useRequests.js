// Pengajuan project: milik sendiri, atau semua yang menunggu bila Admin. Diambil ulang setiap daftar project dimuat ulang.
import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'

export default function useRequests(aProjects) {
  const [aRequests, setRequests] = useState([])
  const load = useCallback(() => apiFetch('/projects/requests').then((a) => (setRequests(a), a), () => []), [])
  useEffect(() => {
    if (aProjects) load()
  }, [aProjects, load])
  return { aRequests, setRequests, load }
}
