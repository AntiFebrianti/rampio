// Siapa yang bisa membuka link: orang tertentu (daftar email yang ditempel) atau siapa saja yang punya link
import Icon from '../../shared/Icon.jsx'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import { nMAX_PEOPLE } from './people.js'

export default function PeopleInput({ sMode, setMode, sText, setText, aPeople, vRead, onRemove }) {
  const { t } = usePrefs()
  return (
    <>
      <fieldset className="grid gap-2">
        <legend className="mb-1.5 font-semibold">{t('linkWho')}</legend>
        {['PEOPLE', 'ANYONE'].map((s) => (
          <label key={s} className="link-who">
            <input type="radio" name="link-who" checked={sMode === s} onChange={() => setMode(s)} />
            <span>
              <b className="block">{t(`linkWho${s}`)}</b>
              <span className="text-[13px] text-muted">{t(`linkWho${s}Hint`)}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {sMode === 'PEOPLE' && (
        <div className="field">
          <label htmlFor="link-people">{t('linkPaste')}</label>
          <textarea id="link-people" className="field-input" rows={4} spellCheck={false} placeholder={'Budi Santoso, budi@contoh.com\nsiti@contoh.com, rina@contoh.com'} value={sText} onChange={(e) => setText(e.target.value)} />
          <p className="field-hint">{t('linkPasteHint')}</p>
          {vRead.aBad.length > 0 && <Notice>{t('linkBad', { n: vRead.aBad.length, list: vRead.aBad.slice(0, 5).join(', ') })}</Notice>}
          {aPeople.length > nMAX_PEOPLE && <Notice>{t('linkTooMany', { n: nMAX_PEOPLE })}</Notice>}
          {aPeople.length > 0 && (
            <div>
              <p>
                <b>{t('linkPeople', { n: aPeople.length })}</b> {vRead.nTwice > 0 && <span className="text-[13px] text-muted">{t('linkTwice', { n: vRead.nTwice })}</span>}
              </p>
              <ul className="link-people">
                {aPeople.map((v) => (
                  <li key={v.Email}>
                    <span className="min-w-0 flex-1 wrap-anywhere">
                      {v.Email}
                      <span className="block text-[13px] text-muted">
                        {[v.Name, v.LastUsed && t('linkSeen', { date: formatDateTime(v.LastUsed) })].filter(Boolean).join(' · ') || t(v.LastUsed === undefined ? 'linkNameLater' : 'linkNoName')}
                      </span>
                    </span>
                    <button type="button" className="btn btn-icon" aria-label={`${t('delete')} ${v.Email}`} title={t('delete')} onClick={() => onRemove(v.Email)}>
                      <Icon sName="close" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </>
  )
}
