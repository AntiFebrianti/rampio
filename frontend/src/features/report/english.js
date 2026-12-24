// Report selalu berbahasa Inggris untuk judul dan nama field, apa pun bahasa layarnya. Isinya sesuai yang diketik.
import en from '../../i18n/en.js'

export const sREPORT_LANG = 'EN'
export function te(pKey, pArgs) {
  let s = en[pKey] ?? pKey
  for (const [sName, v] of Object.entries(pArgs ?? {})) s = s.replace(`{${sName}}`, () => v)
  return s
}
