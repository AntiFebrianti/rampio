// =========================
// API CLIENT
// Semua request ke "/api/..." (alamat yang sama dengan frontend).
// - Laptop : diteruskan Vite ke backend lokal (vite.config.js)
// - Vercel : diteruskan ke backend lewat rewrite
// Cookie sesi (httpOnly) ikut terkirim otomatis.
// =========================
import { isActive } from './idle.js'

export class ApiError extends Error {
  constructor(pMessage, pHttp, pData) {
    super(pMessage)
    this.nHttp = pHttp
    this.aData = pData
    this.sCode = pData?.Code ?? (pHttp ? '' : 'OFFLINE')
  }
}

const vState = { sLang: 'EN', fnUnauthorized: null, fnGuestOut: null }

export function setApiLang(pLang) {
  vState.sLang = pLang
}

export function onUnauthorized(pHandler) {
  vState.fnUnauthorized = pHandler
}

export function onGuestOut(pHandler) {
  vState.fnGuestOut = pHandler
}

// Di halaman client (/g/3-kunci), data project diambil lewat jalur tamu. Ditentukan dari alamat, jadi berlaku juga untuk <img>.
export function apiUrl(pPath) {
  const iLink = /^\/g\/(\d+)-/.exec(location.pathname)?.[1]
  return iLink && pPath.startsWith('/projects/') ? `/api/guest/${iLink}${pPath}` : `/api${pPath}`
}

// vRaw = isi file mentah (bukan JSON). bFile = jawabannya berupa file.
export async function apiFetch(pPath, { sMethod = 'GET', vBody, vRaw, bFile } = {}) {
  const vHeaders = { 'X-DFM-Client': 'web', 'X-DFM-Lang': vState.sLang }
  if (isActive()) vHeaders['X-DFM-Active'] = '1'
  if (vBody !== undefined || vRaw) vHeaders['Content-Type'] = vRaw ? 'application/octet-stream' : 'application/json'

  let vResponse
  let vJson
  try {
    vResponse = await fetch(apiUrl(pPath), {
      method: sMethod,
      headers: vHeaders,
      body: vRaw ?? (vBody !== undefined ? JSON.stringify(vBody) : undefined),
      credentials: 'same-origin',
    })
    if (bFile && vResponse.ok) return { vBlob: await vResponse.blob(), sName: decodeURIComponent(/filename\*=UTF-8''(.+)$/.exec(vResponse.headers.get('Content-Disposition'))?.[1] ?? 'export.xlsx') }
    vJson = await vResponse.json()
  } catch {
    const sOffline = vState.sLang === 'EN' ? 'Cannot reach the server. Check your connection.' : 'Server tidak bisa dihubungi. Periksa koneksi Anda.'
    throw new ApiError(sOffline, 0, null)
  }

  if (!vResponse.ok || vJson?.Status !== 1) {
    const vError = new ApiError(vJson?.Message || 'Request failed', vResponse.status, vJson?.Data ?? null)
    if (vError.sCode === 'NOT_SIGNED_IN') vState.fnUnauthorized?.()
    if (['GUEST_NAME', 'LINK_INVALID'].includes(vError.sCode) && pPath.startsWith('/projects/')) vState.fnGuestOut?.()
    throw vError
  }
  return vJson.Data
}

export const apiPost = (pPath, pBody = {}) => apiFetch(pPath, { sMethod: 'POST', vBody: pBody })
export const apiPut = (pPath, pBody = {}) => apiFetch(pPath, { sMethod: 'PUT', vBody: pBody })
export const apiUpload = (pPath, pRaw) => apiFetch(pPath, { sMethod: 'POST', vRaw: pRaw })
export const apiDelete = (pPath) => apiFetch(pPath, { sMethod: 'DELETE' })

// Mengunduh file. Lewat fetch, bukan link biasa, supaya error dari server bisa ditampilkan.
export async function apiDownload(pPath, pBody) {
  const { vBlob, sName } = await apiFetch(pPath, { sMethod: pBody ? 'POST' : 'GET', vBody: pBody, bFile: true })
  saveBlob(vBlob, sName)
}

export function saveBlob(pBlob, pName) {
  const vLink = document.createElement('a')
  vLink.href = URL.createObjectURL(pBlob)
  vLink.download = pName
  vLink.click()
  setTimeout(() => URL.revokeObjectURL(vLink.href), 60_000)
}
