// =========================
// LABEL ANTIASTECH: logo dan namanya saja. Tidak pernah ada di PPT, PDF, atau mode presentasi.
// bFull = logo lengkap untuk halaman masuk. bMark = lambangnya saja, untuk sidebar yang diciutkan.
// =========================
import sLogo from '../assets/brand/antiastech-logo.svg?raw'
import sMark from '../assets/brand/antiastech-mark.svg'
import { sSTUDIO } from './brand.js'
import SvgImage from './SvgImage.jsx'

export default function StudioBadge({ bFull, bMark, className = '' }) {
  if (bFull)
    return (
      <p className={`studio-full ${className}`}>
        <SvgImage sSvg={sLogo} />
        <span className="sr-only">{sSTUDIO}</span>
      </p>
    )
  return (
    <p className={`studio ${className}`} title={bMark ? sSTUDIO : undefined}>
      <img src={sMark} alt={bMark ? sSTUDIO : ''} />
      {!bMark && sSTUDIO}
    </p>
  )
}
