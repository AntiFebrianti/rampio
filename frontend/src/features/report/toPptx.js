// Slide -> PowerPoint. Semuanya bentuk dan teks biasa, jadi masih bisa diubah di PowerPoint atau Google Slides.
import PptxGenJS from 'pptxgenjs'
import { nH, nW } from './canvas.js'

const inch = (n) => n / 72
const hex = (s) => s.slice(1).toUpperCase()

export function toPptx(aSlides, sTitle) {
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
      else if (v.sKind === 'line') vSlide.addShape(vDeck.ShapeType.line, { x: inch(Math.min(v.x1, v.x2)), y: inch(Math.min(v.y1, v.y2)), w: inch(Math.abs(v.x2 - v.x1)), h: inch(Math.abs(v.y2 - v.y1)), line: { color: hex(v.color), width: v.width, dashType: v.dash ? 'dash' : 'solid' } })
      else if (v.sKind === 'diamond') vSlide.addShape(vDeck.ShapeType.diamond, { ...vBox, fill: { color: hex(v.fill) } })
      else vSlide.addShape(v.round ? vDeck.ShapeType.roundRect : vDeck.ShapeType.rect, { ...vBox, fill: { color: hex(v.fill) }, ...(v.round && { rectRadius: inch(v.round) }) })
    }
  }
  return vDeck.write({ outputType: 'blob' })
}
