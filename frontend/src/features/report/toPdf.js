// Slide -> PDF. Teksnya tetap teks, jadi bisa dicari dan disalin.
import { GState, jsPDF } from 'jspdf'
import { nH, nW } from './canvas.js'

// Titik pertama mutlak, berikutnya jarak dari titik sebelumnya
function fillPath(vDoc, aPath) {
  let [, x, y] = aPath[0]
  const [x0, y0] = [x, y]
  const aRows = aPath.slice(1).map(([, ...a]) => {
    const aRow = a.map((n, i) => n - (i % 2 ? y : x))
    ;[x, y] = a.slice(-2)
    return aRow
  })
  vDoc.lines(aRows, x0, y0, [1, 1], 'F', true)
}

// vPictures = { nomor gambar: data URL }
export function toPdf(aSlides, sTitle, vPictures = {}) {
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
      } else if (v.sKind === 'para') {
        vDoc.setFont('helvetica', v.bold ? 'bold' : 'normal')
        vDoc.setFontSize(v.size)
        vDoc.setTextColor(v.color)
        v.aText.forEach((s, n) => vDoc.text(s, v.x + { left: 0, center: v.w / 2, right: v.w }[v.align], v.y + (n + 0.5) * v.lead + v.size * 0.355, { align: v.align }))
      } else if (v.sKind === 'image') {
        const sData = vPictures[v.iImage]
        if (sData) vDoc.addImage(sData, sData.startsWith('data:image/png') ? 'PNG' : 'JPEG', v.x, v.y, v.w, v.h, `img${v.iImage}`, 'FAST')
      } else {
        vDoc.setFillColor(v.fill)
        const sHow = v.stroke ? 'FD' : 'F'
        if (v.stroke) {
          vDoc.setDrawColor(v.stroke)
          vDoc.setLineWidth(1)
          vDoc.setLineDashPattern([], 0)
        }
        if (v.alpha) vDoc.setGState(new GState({ opacity: v.alpha }))
        if (v.sKind === 'path') fillPath(vDoc, v.aPath)
        else if (v.sKind === 'diamond') vDoc.lines([[v.w / 2, v.h / 2], [-v.w / 2, v.h / 2], [-v.w / 2, -v.h / 2]], v.x + v.w / 2, v.y, [1, 1], 'F', true)
        else if (v.round) vDoc.roundedRect(v.x, v.y, v.w, v.h, v.round, v.round, sHow)
        else vDoc.rect(v.x, v.y, v.w, v.h, sHow)
        if (v.alpha) vDoc.setGState(new GState({ opacity: 1 }))
      }
    }
  })
  return vDoc.output('blob')
}
