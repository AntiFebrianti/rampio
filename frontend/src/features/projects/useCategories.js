// Daftar kategori lengkap, khusus Admin. null = sedang dimuat
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import useAction from '../../shared/useAction.js'

export default function useCategories(bLoad = true) {
  const [aCats, setCats] = useState(null)
  const { sError, runLoad } = useAction()
  useEffect(() => {
    if (bLoad) runLoad(async () => setCats(await apiFetch('/projects/categories')))
  }, [bLoad, runLoad])
  return { aCats, setCats, sError }
}
