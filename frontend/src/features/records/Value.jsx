// Nilai field: berwarna untuk nilai tetap, bisa diklik untuk ID dan link, teks biasa untuk lainnya
import { Link, useParams } from 'react-router-dom'
import { readIds } from './kinds.js'

const hostOf = (s) => {
  try {
    return new URL(s).hostname
  } catch {
    return s
  }
}

export default function Value({ vField, sValue }) {
  const { sCode } = useParams()
  const sColor = vField.vColors?.[sValue]
  if (sColor) return <span className={`chip chip-${sColor}`}>{sValue}</span>
  if (vField.sType === 'url' && /^https?:\/\//i.test(sValue))
    return (
      <a className="link break-all" href={sValue} target="_blank" rel="noopener noreferrer" title={sValue}>
        {hostOf(sValue)}
      </a>
    )
  const aIds = vField.bLink ? readIds(sValue) : []
  if (!aIds.length) return sValue
  return aIds.map((v) => (
    <Link key={v.sId} className="link mr-2 whitespace-nowrap" to={`/p/${sCode}/${v.sPath}?open=${v.sId}`}>
      {v.sId}
    </Link>
  ))
}
