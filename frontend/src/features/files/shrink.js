// =========================
// MENGECILKAN GAMBAR DI BROWSER sebelum dikirim. Screenshot 2 MB menjadi sekitar 100-300 KB dan tulisannya tetap terbaca.
// Digambar ulang, jadi lokasi GPS dan keterangan kamera di foto HP ikut terbuang.
// =========================
const nLONG = 2200 // sisi terpanjang
const nTHUMB = 360
const nMAX = 3 * 1024 * 1024

async function draw(pBitmap, pLong, pQuality) {
  const nScale = Math.min(1, pLong / Math.max(pBitmap.width, pBitmap.height))
  const vCanvas = document.createElement('canvas')
  vCanvas.width = Math.max(1, Math.round(pBitmap.width * nScale))
  vCanvas.height = Math.max(1, Math.round(pBitmap.height * nScale))
  const vInk = vCanvas.getContext('2d')
  const encode = (sType) => new Promise((done) => vCanvas.toBlob(done, sType, pQuality))
  vInk.drawImage(pBitmap, 0, 0, vCanvas.width, vCanvas.height)
  const vBlob = await encode('image/webp')
  if (vBlob?.type === 'image/webp') return vBlob
  // Safari lama tidak bisa membuat WebP: memakai JPG dengan latar putih, karena JPG tidak mengenal transparan
  vInk.globalCompositeOperation = 'destination-over'
  vInk.fillStyle = '#ffffff'
  vInk.fillRect(0, 0, vCanvas.width, vCanvas.height)
  return encode('image/jpeg')
}

// Hasil: { sName, vThumb, vBody } dengan vBody = [4 byte panjang gambar kecil][gambar kecil][gambar], atau null bila bukan gambar
export async function shrinkImage(pFile) {
  let vBitmap
  try {
    vBitmap = await createImageBitmap(pFile)
  } catch {
    return null
  }
  let vImage = await draw(vBitmap, nLONG, 0.86)
  if (vImage.size > nMAX) vImage = await draw(vBitmap, nLONG * 0.7, 0.7)
  const vThumb = await draw(vBitmap, nTHUMB, 0.75)
  vBitmap.close()
  const vHead = new DataView(new ArrayBuffer(4))
  vHead.setUint32(0, vThumb.size)
  return { sName: pFile.name, vThumb, vBody: new Blob([vHead.buffer, vThumb, vImage]) }
}

export const uploadPath = (sPath, iRow, vPic) => `${sPath}/${iRow}/files?group=${vPic.sGroup}&name=${encodeURIComponent(vPic.sName.slice(0, 100))}`
