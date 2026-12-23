// =========================
// MASTER: Application > Section > Module > Tab. Module boleh langsung di bawah Application.
// =========================
export const aLEVEL_NAMES = ['Application', 'Section', 'Module', 'Tab']
export const vCHILD_LEVELS = { 0: [1, 2], 1: [2], 2: [3], 3: [] }

const same = (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase()
const byName = (a, b) => a.localeCompare(b, 'id', { numeric: true, sensitivity: 'base' })

// Pilihan untuk satu level, disaring menurut level di atasnya yang sudah diisi
export function childNames(vMaster, nLevel, pRow) {
  if (!vMaster) return []
  let aParents = [0]
  for (let n = 0; n < nLevel; n++) {
    const sName = pRow[aLEVEL_NAMES[n]] ?? ''
    const aHere = vMaster.Nodes.filter((v) => v.Level === n && aParents.includes(v.ParentId) && (!sName || same(v.Name, sName))).map((v) => v.NodeId)
    // Section kosong: module langsung di bawah aplikasi DAN di dalam section mana pun tetap ditawarkan
    aParents = n === 1 && !sName ? [...aParents, ...aHere] : aHere
  }
  const aNames = vMaster.Nodes.filter((v) => v.Level === nLevel && aParents.includes(v.ParentId)).map((v) => v.Name)
  return [...new Set(aNames)].sort(byName)
}

export const listValues = (vMaster, sList) => vMaster?.Values.filter((v) => v.List === sList).map((v) => v.Value) ?? []

// Susunan bertingkat untuk halaman Master, lengkap dengan jumlah skenario yang memakainya
export function buildTree(vMaster) {
  const build = (iParent, pPath) =>
    vMaster.Nodes.filter((v) => v.ParentId === iParent)
      .sort((a, b) => a.Level - b.Level || byName(a.Name, b.Name))
      .map((v) => {
        const vPath = { ...pPath, [aLEVEL_NAMES[v.Level]]: v.Name }
        // Level yang dilewati harus kosong (module tanpa section)
        const aMust = aLEVEL_NAMES.slice(0, v.Level + 1)
        const nUsed = vMaster.Used.filter((u) => aMust.every((s) => u[s] === (vPath[s] ?? ''))).reduce((n, u) => n + u.Count, 0)
        return { ...v, nUsed, aChildren: build(v.NodeId, vPath) }
      })
  return build(0, {})
}

export function filterTree(aNodes, sFind) {
  if (!sFind) return aNodes
  return aNodes.flatMap((v) => {
    if (v.Name.toLowerCase().includes(sFind)) return [v]
    const aChildren = filterTree(v.aChildren, sFind)
    return aChildren.length ? [{ ...v, aChildren }] : []
  })
}
