// Pertanyaan di tengah layar sebelum fase ditandai selesai, atau dibuka lagi
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'

export default function ConfirmDialog({ sTitle, sButton, onYes, onClose, children }) {
  const { t } = usePrefs()
  return (
    <Modal
      sTitle={sTitle}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button
            onClick={() => {
              onClose()
              onYes()
            }}
          >
            {sButton}
          </Button>
        </>
      }
    >
      {children}
    </Modal>
  )
}
