// Panduan field: arti setiap kolom, di luar tabel
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'
import { hintOf } from './hints.js'

const vNEED = { M: ['red', 'Mandatory'], C: ['yellow', 'Conditional'], O: ['gray', 'Optional'], A: ['blue', 'Auto'] }

export default function GuideDialog({ bTest, aFields, onClose }) {
  const { t, sLang } = usePrefs()
  return (
    <Modal bWide sTitle={t('guide')} onClose={onClose} vFoot={<Button onClick={onClose}>{t('close')}</Button>}>
      <dl className="guide">
        {aFields.map((f) => (
          <div key={f.sKey}>
            <dt>
              {f.sLabel} <span className={`chip chip-${vNEED[f.sNeed][0]}`}>{vNEED[f.sNeed][1]}</span>
            </dt>
            <dd>
              {f.bCustom ? t('customField') : hintOf(bTest, f.sKey, sLang)}
              {f.sLabel !== f.sOriginal && ` ${t('originalName', { name: f.sOriginal })}`}
            </dd>
          </div>
        ))}
      </dl>
    </Modal>
  )
}
