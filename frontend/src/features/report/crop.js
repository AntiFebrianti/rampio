// =========================
// MENGATUR GAMBAR SEBELUM DIUNGGAH. Yang tampil di layar dan yang diunggah digambar oleh fungsi yang sama, jadi hasilnya pasti sama.
// v = { nZoom, x, y }: x dan y = titik fokus pada gambar (0 sampai 1) yang berada di tengah bingkai
// =========================
export const vFRAME = { PHOTO: [1600, 900], LOGO: [960, 360] }
export const nMAX_ZOOM = 5

// Foto selalu memenuhi bingkai, logo selalu terlihat utuh pada zoom 1
function scaleOf(vPic, [W, H], bPhoto, nZoom) {
  return Math[bPhoto ? 'max' : 'min'](W / vPic.width, H / vPic.height) * nZoom
}

// Titik fokus dijaga supaya gambar tidak bergeser keluar dari bingkai
export function keepInside(vPic, aFrame, bPhoto, v) {
  const n = scaleOf(vPic, aFrame, bPhoto, v.nZoom)
  const hold = (nAt, nPic, nFrame) => {
    const nHalf = nFrame / 2 / (nPic * n)
    return nHalf >= 0.5 ? 0.5 : Math.min(1 - nHalf, Math.max(nHalf, nAt))
  }
  return { ...v, x: hold(v.x, vPic.width, aFrame[0]), y: hold(v.y, vPic.height, aFrame[1]) }
}

// Digeser sejauh dx, dy (dalam piksel bingkai)
export function moveBy(vPic, aFrame, bPhoto, v, dx, dy) {
  const n = scaleOf(vPic, aFrame, bPhoto, v.nZoom)
  return keepInside(vPic, aFrame, bPhoto, { ...v, x: v.x - dx / (vPic.width * n), y: v.y - dy / (vPic.height * n) })
}

export function draw(vCanvas, vPic, aFrame, bPhoto, v, nLight) {
  const [W, H] = aFrame
  ;[vCanvas.width, vCanvas.height] = aFrame
  const vInk = vCanvas.getContext('2d')
  const n = scaleOf(vPic, aFrame, bPhoto, v.nZoom)
  if (bPhoto) {
    vInk.fillStyle = '#ffffff'
    vInk.fillRect(0, 0, W, H)
  }
  vInk.imageSmoothingQuality = 'high'
  vInk.drawImage(vPic, W / 2 - v.x * vPic.width * n, H / 2 - v.y * vPic.height * n, vPic.width * n, vPic.height * n)
  if (nLight) {
    vInk.fillStyle = `rgba(255,255,255,${nLight / 100})`
    vInk.fillRect(0, 0, W, H)
  }
}

// Latar halaman harus sangat terang supaya tulisannya terbaca. Yang sudah terang dibiarkan.
export function firstLight(vPic) {
  const vSmall = document.createElement('canvas')
  ;[vSmall.width, vSmall.height] = [32, 18]
  const vInk = vSmall.getContext('2d')
  vInk.fillStyle = '#ffffff'
  vInk.fillRect(0, 0, 32, 18)
  vInk.drawImage(vPic, 0, 0, 32, 18)
  const a = vInk.getImageData(0, 0, 32, 18).data
  let n = 0
  for (let i = 0; i < a.length; i += 4) n += 0.3 * a[i] + 0.59 * a[i + 1] + 0.11 * a[i + 2]
  return n / (a.length / 4) > 235 ? 0 : 90
}

// Pinggir kosong (transparan atau putih) di sekeliling logo dibuang, supaya logonya tidak tampil kecil di laporan
function trim(vCanvas) {
  const { width: w, height: h } = vCanvas
  const a = vCanvas.getContext('2d').getImageData(0, 0, w, h).data
  let [l, t, r, b] = [w, h, -1, -1]
  for (let y = 0; y < h; y += 1)
    for (let x = 0; x < w; x += 1) {
      const i = (y * w + x) * 4
      if (a[i + 3] < 12 || (a[i] > 246 && a[i + 1] > 246 && a[i + 2] > 246)) continue
      l = Math.min(l, x)
      r = Math.max(r, x)
      t = Math.min(t, y)
      b = Math.max(b, y)
    }
  if (r < l) return vCanvas // seluruhnya putih atau kosong: dibiarkan
  const vOut = document.createElement('canvas')
  ;[vOut.width, vOut.height] = [r - l + 1, b - t + 1]
  vOut.getContext('2d').drawImage(vCanvas, -l, -t)
  return vOut
}

// Hasil: { vBlob, nWide, nHigh }
export async function finish(vCanvas, bPhoto) {
  const vOut = bPhoto ? vCanvas : trim(vCanvas)
  const vBlob = await new Promise((done) => vOut.toBlob(done, bPhoto ? 'image/jpeg' : 'image/png', 0.82))
  return { vBlob, nWide: vOut.width, nHigh: vOut.height }
}
