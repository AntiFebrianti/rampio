// =========================
// URUTAN TANGGAL untuk kalender: hari yang tidak masuk akal tidak bisa dipilih. Aturannya sama dengan backend/services/record/date_rules.py, yang tetap memeriksa saat disimpan.
// =========================
const aHAPPENED = ['RaisedDate', 'TestDate', 'FixedDate', 'RetestDate'] // sudah terjadi, jadi paling lambat hari ini
const aORDER = [['RaisedDate', 'TargetDate'], ['RaisedDate', 'FixedDate'], ['RaisedDate', 'RetestDate'], ['TestDate', 'TargetDate'], ['TestDate', 'FixedDate'], ['TestDate', 'RetestDate'], ['FixedDate', 'RetestDate']]

const today = () => {
  const d = new Date()
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
}

// { min, max } untuk input tanggal. aFields = field yang tampil di log ini
export function dateLimits(aFields, sKey, pRow) {
  const on = (s) => aFields.some((f) => f.sKey === s && (!f.show || f.show(pRow))) && pRow[s]
  const aMin = aORDER.filter(([a, b]) => b === sKey && on(a)).map(([a]) => pRow[a])
  if (sKey === 'FixedDate') aMin.push(...(pRow.Rounds ?? []).map((v) => v.RetestDate).filter(Boolean))
  const aMax = aORDER.filter(([a, b]) => a === sKey && on(b)).map(([, b]) => pRow[b])
  if (aHAPPENED.includes(sKey)) aMax.push(today())
  return { min: aMin.sort().at(-1), max: aMax.sort()[0] }
}
