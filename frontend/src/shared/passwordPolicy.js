// Aturan password (harus sama dengan backend/core/security.py). Kata umum hanya dicek di backend.
export function passwordChecks(pPassword) {
  return {
    rLength: pPassword.length >= 8 && pPassword.length <= 64,
    rLetterNumber: /[A-Za-z]/.test(pPassword) && /[0-9]/.test(pPassword),
    rSymbol: /[@_\-!.$#&]/.test(pPassword) && /^[A-Za-z0-9@_\-!.$#&]+$/.test(pPassword),
    rWeak: pPassword.length > 0 && !/(.)\1{3,}/.test(pPassword),
  }
}

export const isPasswordValid = (pPassword) => Object.values(passwordChecks(pPassword)).every(Boolean)
