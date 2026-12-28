// Siapa yang sedang mengedit satu baris: [[nama, field]]. Field kosong = form-nya yang dibuka.
// Selalu ditampilkan di ID, karena kolom yang diedit bisa sedang tergeser keluar layar atau disembunyikan.
export const whoEdits = (aEditing, pRow, aFields) =>
  aEditing.filter((v) => v.RowId === pRow.RowId).map((v) => [v.User, v.Field ? (aFields.find((f) => f.sKey === v.Field)?.sLabel ?? v.Field) : ''])
