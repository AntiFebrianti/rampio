// =========================
// PENGAMAN LAYAR PUTIH
// File versi lama gagal dimuat setelah deploy -> muat ulang otomatis SEKALI. Error lain -> pesan + tombol.
// =========================
import { Component } from 'react'
import en from '../i18n/en.js'
import id from '../i18n/id.js'
import { isStaleBuildError, reloadOnce } from './staleBuild.js'
import { readLocal } from './storage.js'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { vErr: null }
  }

  static getDerivedStateFromError(vErr) {
    return { vErr }
  }

  componentDidCatch(vErr) {
    if (isStaleBuildError(vErr)) reloadOnce()
  }

  render() {
    if (!this.state.vErr) return this.props.children
    const vText = readLocal('DFM_LANG') === 'EN' ? en : id
    return (
      <div className="p-6">
        <p className="text-xl font-bold">{vText.crashed}</p>
        <button type="button" onClick={() => window.location.reload()} className="btn btn-primary mt-4">
          {vText.reload}
        </button>
      </div>
    )
  }
}
