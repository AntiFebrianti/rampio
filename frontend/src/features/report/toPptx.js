// Slide -> PowerPoint. Semuanya bentuk dan teks biasa, jadi masih bisa diubah di PowerPoint atau Google Slides.
import PptxGenJS from 'pptxgenjs'
import { nH, nW } from './canvas.js'

const inch = (n) => n / 72
const hex = (s) => s.slice(1).toUpperCase()

// Titik path dihitung dari sudut kiri atas bentuknya
const points = (v) => [
  ...v.aPath.map(([s, ...a]) => {
    const p = a.map((n, i) => inch(n - (i % 2 ? v.y : v.x)))
    if (s === 'C') return { x: p[4], y: p[5], curve: { type: 'cubic', x1: p[0], y1: p[1], x2: p[2], y2: p[3] } }
    return { x: p[0], y: p[1], moveTo: s === 'M' }
  }),
  { close: true },
]

// vPictures = { nomor gambar: data URL }
export function toPptx(aSlides, sTitle, vPictures = {}) {
  const vDeck = new PptxGenJS()
  vDeck.defineLayout({ name: 'WIDE', width: inch(nW), height: inch(nH) })
  vDeck.layout = 'WIDE'
  vDeck.title = sTitle
  vDeck.author = vDeck.company = vDeck.subject = 'Rampio'
  for (const aShapes of aSlides) {
    const vSlide = vDeck.addSlide()
    for (const v of aShapes) {
      const vBox = { x: inch(v.x), y: inch(v.y), w: inch(v.w), h: inch(v.h) }
      if (v.sKind === 'text') vSlide.addText(v.s, { ...vBox, fontFace: 'Arial', fontSize: Math.round(v.size * 10) / 10, bold: v.bold, color: hex(v.color), align: v.align, valign: 'middle', margin: 0, wrap: false })
      else if (v.sKind === 'para') vSlide.addText(v.aText.join('\n'), { ...vBox, fontFace: 'Arial', fontSize: Math.round(v.size * 10) / 10, bold: v.bold, color: hex(v.color), align: v.align, valign: 'top', margin: 0, wrap: false, lineSpacing: v.lead })
      else if (v.sKind === 'image') {
        if (vPictures[v.iImage]) vSlide.addImage({ ...vBox, data: vPictures[v.iImage] })
      }
      else if (v.sKind === 'path') vSlide.addShape(vDeck.ShapeType.custGeom, { ...vBox, fill: { color: hex(v.fill) }, points: points(v) })
      else if (v.sKind === 'line') vSlide.addShape(vDeck.ShapeType.line, { x: inch(Math.min(v.x1, v.x2)), y: inch(Math.min(v.y1, v.y2)), w: inch(Math.abs(v.x2 - v.x1)), h: inch(Math.abs(v.y2 - v.y1)), line: { color: hex(v.color), width: v.width, dashType: v.dash ? 'dash' : 'solid' } })
      else if (v.sKind === 'diamond') vSlide.addShape(vDeck.ShapeType.diamond, { ...vBox, fill: { color: hex(v.fill) } })
      else vSlide.addShape(v.round ? vDeck.ShapeType.roundRect : vDeck.ShapeType.rect, { ...vBox, fill: { color: hex(v.fill), ...(v.alpha && { transparency: Math.round(100 - v.alpha * 100) }) }, ...(v.stroke && { line: { color: hex(v.stroke), width: 1 } }), ...(v.round && { rectRadius: inch(v.round) }) })
    }
  }
  return vDeck.write({ outputType: 'blob' })
}
