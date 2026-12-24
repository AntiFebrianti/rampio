// Slide -> PDF. Teksnya tetap teks, jadi bisa dicari dan disalin.
import { jsPDF } from 'jspdf'
import { nH, nW } from './canvas.js'

export function toPdf(aSlides, sTitle) {
  const vDoc = new jsPDF({ orientation: 'landscape', unit: 'pt', format: [nW, nH], compress: true })
  vDoc.setProperties({ title: sTitle })
  aSlides.forEach((aShapes, i) => {
    if (i) vDoc.addPage([nW, nH], 'landscape')
    for (const v of aShapes) {
      if (v.sKind === 'line') {
        vDoc.setDrawColor(v.color)
        vDoc.setLineWidth(v.width)
        vDoc.setLineDashPattern(v.dash ? [4, 3] : [], 0)
        vDoc.line(v.x1, v.y1, v.x2, v.y2)
      } else if (v.sKind === 'text') {
        vDoc.setFont('helvetica', v.bold ? 'bold' : 'normal')
        vDoc.setFontSize(v.size)
        vDoc.setTextColor(v.color)
        vDoc.text(v.s, v.x + { left: 0, center: v.w / 2, right: v.w }[v.align], v.y + v.h / 2 + v.size * 0.355, { align: v.align })
      } else {
        vDoc.setFillColor(v.fill)
        if (v.sKind === 'diamond') vDoc.lines([[v.w / 2, v.h / 2], [-v.w / 2, v.h / 2], [-v.w / 2, -v.h / 2]], v.x + v.w / 2, v.y, [1, 1], 'F', true)
        else if (v.round) vDoc.roundedRect(v.x, v.y, v.w, v.h, v.round, v.round, 'F')
        else vDoc.rect(v.x, v.y, v.w, v.h, 'F')
      }
    }
  })
  return vDoc.output('blob')
}
