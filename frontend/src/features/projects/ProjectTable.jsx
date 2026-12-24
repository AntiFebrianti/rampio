// Tampilan daftar di halaman Projects: satu tabel dengan cari, filter, dan urutan sendiri
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { formatDate } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { colorStyle } from './color.js'
import PhaseToday, { phaseText } from './PhaseToday.jsx'

export default function ProjectTable({ aProjects }) {
  const { t } = usePrefs()
  const aColumns = useMemo(() => [
    { sKey: 'CategoryId', sLabel: 'Project Category ID', get: (v) => v.CategoryId, render: (v) => v.CategoryId || '-' },
    { sKey: 'Code', sLabel: t('catCodeColumn'), get: (v) => v.Code, render: (v) => <span className="project-code" style={colorStyle(v.Color)}>{v.Code}</span> },
    { sKey: 'Name', sLabel: 'Project', get: (v) => v.Name, render: (v) => <Link className="link" to={`/p/${v.Code}`}>{v.Name}</Link> },
    { sKey: 'Category', sLabel: t('category'), get: (v) => v.Category?.Name ?? '', render: (v) => v.Category?.Name ?? t('catNone') },
    { sKey: 'Phase', sLabel: t('phColumn'), get: (v) => phaseText(t, v.Phase), render: (v) => <span style={colorStyle(v.Color)}><PhaseToday v={v.Phase} /></span> },
    { sKey: 'LastUsed', sLabel: t('catUsedColumn'), bNoFilter: true, get: (v) => formatDate(v.LastUsed) },
  ], [t])
  const vTable = useTable(aProjects, aColumns)
  return <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.ProjectId} sSearch={t('catFind')} />
}
