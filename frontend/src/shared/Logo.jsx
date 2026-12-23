import sLogo from '../assets/logo.svg?raw'
import { sNAME } from './brand.js'
import SvgImage from './SvgImage.jsx'

export default function Logo({ className }) {
  return (
    <span className={className}>
      <SvgImage sSvg={sLogo} />
      <b>{sNAME}</b>
    </span>
  )
}
