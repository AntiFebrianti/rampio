// Kolom angka. Di HP judul kolom tidak tampil, jadi namanya ikut di depan angkanya
export const number = (sKey, sLabel, fnShow = String) => ({
  sKey,
  sLabel,
  get: (v) => String(v[sKey]),
  bNoFilter: sKey === 'Size',
  render: (v) => (
    <>
      <span className="text-muted md:hidden">{sLabel}: </span>
      {fnShow(v[sKey])}
    </>
  ),
})
