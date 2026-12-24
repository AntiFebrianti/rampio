// =========================
// DAFTAR PROJECT yang boleh dilihat user. Dipakai navbar, halaman Projects, dan halaman User.
// =========================
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { apiFetch } from './api.service.js'
import useAction from './useAction.js'

const ProjectsContext = createContext(null)

export function ProjectsProvider({ children }) {
  const [aProjects, setProjects] = useState(null) // null = sedang dimuat
  const { sError, runLoad } = useAction()

  const load = useCallback(() => runLoad(async () => setProjects(await apiFetch('/projects'))), [runLoad])
  useEffect(() => {
    load()
  }, [load])

  // Tambah atau ganti satu project tanpa memuat ulang semuanya
  const put = useCallback(
    (pProject) =>
      setProjects((a) => [...(a ?? []).filter((v) => v.ProjectId !== pProject.ProjectId), { ...a?.find((v) => v.ProjectId === pProject.ProjectId), ...pProject }].sort((x, y) => x.Name.localeCompare(y.Name))),
    [],
  )

  const vValue = useMemo(() => ({ aProjects, sError, load, put }), [aProjects, sError, load, put])
  return <ProjectsContext.Provider value={vValue}>{children}</ProjectsContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export function useProjects() {
  return useContext(ProjectsContext)
}
