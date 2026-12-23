// =========================
// GAMBAR SVG DARI src/assets
// Isi file dipasang langsung ke halaman supaya warnanya mengikuti tema dan warna aksen.
// Hanya untuk file milik aplikasi sendiri, bukan unggahan pengguna.
// =========================
export default function SvgImage({ sSvg, className = '' }) {
  return <span aria-hidden="true" className={`svg-image ${className}`} dangerouslySetInnerHTML={{ __html: sSvg }} />
}
