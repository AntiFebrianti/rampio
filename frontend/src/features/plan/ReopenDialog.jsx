// Membuka lagi fase yang sudah selesai. Dua alasan yang berbeda menghasilkan persen yang berbeda, jadi ditanyakan.
import { useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'

export default function ReopenDialog({ vPhase, onYes, onClose }) {
  const { t } = usePrefs()
  const [bResults, setResults] = useState(true)
  const aTests = vPhase.Logs.filter((v) => v.IsTest)
  const sum = (s) => aTests.reduce((n, v) => n + v[s], 0)
  function submit() {
    onClose()
    onYes(bResults)
  }
  return (
    <Modal
      sTitle={t('reopenTitle', { phase: vPhase.Name })}
      onClose={onClose}
      onSubmit={submit}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit">{t('reopenYes')}</Button>
        </>
      }
    >
      {vPhase.Mode === 'LOG' ? (
        <>
          {[true, false].map((b) => (
            <label key={String(b)} className="check items-start">
              <input type="radio" name="reopen" className="mt-1" checked={bResults === b} onChange={() => setResults(b)} />
              <span>
                <b>{t(b ? 'reopenResults' : 'reopenMore')}</b>
                <span className="block text-muted">{b ? t('reopenResultsHint', { a: sum('Passed'), b: sum('Total'), n: Math.min(99, Math.floor((sum('Passed') * 100) / Math.max(1, sum('Total')))) }) : t('reopenMoreHint')}</span>
              </span>
            </label>
          ))}
          <p className="text-muted">{t('reopenNote')}</p>
        </>
      ) : (
        <p>{t('reopenHint')}</p>
      )}
    </Modal>
  )
}
