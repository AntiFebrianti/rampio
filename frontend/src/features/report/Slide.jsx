// Satu slide di layar. Bentuknya sama dengan yang ditulis ke PDF dan PPT.
import { nH, nW } from './canvas.js'

const vANCHOR = { left: ['start', 0], center: ['middle', 0.5], right: ['end', 1] }

function shape(v, i, vPictures) {
  if (v.sKind === 'rect') return <rect key={i} x={v.x} y={v.y} width={v.w} height={v.h} rx={v.round} fill={v.fill} stroke={v.stroke} fillOpacity={v.alpha} />
  if (v.sKind === 'path') return <path key={i} d={`${v.aPath.map(([s, ...a]) => s + a.join(' ')).join('')}Z`} fill={v.fill} />
  if (v.sKind === 'image') return vPictures?.[v.iImage] ? <image key={i} x={v.x} y={v.y} width={v.w} height={v.h} preserveAspectRatio="none" href={vPictures[v.iImage]} /> : null
  if (v.sKind === 'diamond') return <polygon key={i} points={`${v.x + v.w / 2},${v.y} ${v.x + v.w},${v.y + v.h / 2} ${v.x + v.w / 2},${v.y + v.h} ${v.x},${v.y + v.h / 2}`} fill={v.fill} />
  if (v.sKind === 'line') return <line key={i} x1={v.x1} y1={v.y1} x2={v.x2} y2={v.y2} stroke={v.color} strokeWidth={v.width} strokeDasharray={v.dash ? '4 3' : undefined} />
  const [sAnchor, nPart] = vANCHOR[v.align]
  if (v.sKind === 'para')
    return (
      <text key={i} fontSize={v.size} fontWeight={v.bold ? 700 : 400} fill={v.color} textAnchor={sAnchor} fontFamily="Arial, Helvetica, sans-serif">
        {v.aText.map((s, n) => (
          <tspan key={n} x={v.x + v.w * nPart} y={v.y + (n + 0.5) * v.lead + v.size * 0.355}>
            {s}
          </tspan>
        ))}
      </text>
    )
  return (
    <text key={i} x={v.x + v.w * nPart} y={v.y + v.h / 2 + v.size * 0.355} fontSize={v.size} fontWeight={v.bold ? 700 : 400} fill={v.color} textAnchor={sAnchor} fontFamily="Arial, Helvetica, sans-serif">
      {v.s}
    </text>
  )
}

export default function Slide({ aShapes, sLabel, vPictures }) {
  return (
    <svg className="report-slide" viewBox={`0 0 ${nW} ${nH}`} role="img" aria-label={sLabel}>
      {aShapes.map((v, i) => shape(v, i, vPictures))}
    </svg>
  )
}
