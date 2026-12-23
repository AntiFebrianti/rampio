// Ikon dari src/assets/icons. sName = nama file tanpa .svg
import SvgImage from './SvgImage.jsx'

const vFiles = import.meta.glob('../assets/icons/*.svg', { query: '?raw', import: 'default', eager: true })
const vICONS = Object.fromEntries(Object.entries(vFiles).map(([sPath, sSvg]) => [sPath.split('/').pop().slice(0, -4), sSvg]))

export default function Icon({ sName, className = 'icon' }) {
  return <SvgImage sSvg={vICONS[sName] ?? ''} className={className} />
}
