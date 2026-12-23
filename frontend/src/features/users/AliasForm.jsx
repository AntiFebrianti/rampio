// Isian alias (atau label tim) beserta contoh hasilnya. Dipakai halaman Users dan pengaturan akun sendiri.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Field } from '../../shared/ui.jsx'

export default function AliasForm({ bTeam, sText, setText, bFix, setFix, sBefore, sAfter }) {
  const { t } = usePrefs()
  return (
    <>
      <Field sLabel={t(bTeam ? 'teamLabel' : 'alias')} sHint={t(bTeam ? 'teamHint' : 'aliasHint')} maxLength={20} placeholder={bTeam ? 'TOP' : 'AS'} value={sText} onChange={(e) => setText(e.target.value)} />
      <p>
        {t('picWritten')} <b>{sAfter}</b>
      </p>
      {sBefore !== sAfter && (
        <label className="flex items-start gap-2.5">
          <input type="checkbox" className="mt-1" checked={bFix} onChange={(e) => setFix(e.target.checked)} />
          <span>{t(bTeam ? 'teamFix' : 'aliasFix', { old: sBefore, new: sAfter })}</span>
        </label>
      )}
    </>
  )
}
