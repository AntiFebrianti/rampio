# Menulis satu baris pengaturan ke .env atau .env.vercel. Baris lain tidak disentuh.
import re
from pathlib import Path

vENV = Path(__file__).resolve().parent.parent / ".env"
vVERCEL = vENV.with_name(".env.vercel")  # daftar yang ditempel di Vercel


def set_line(pPath: Path, pKey: str, pValue: str) -> None:
    sText, sLine = pPath.read_text(encoding="utf-8"), f"{pKey}={pValue}"
    sNew, nFound = re.subn(rf"(?m)^{pKey}=.*$", lambda _: sLine, sText)
    pPath.write_text(sNew if nFound else f"{sText.rstrip()}\n{sLine}\n", encoding="utf-8")


def set_both(pKey: str, pValue: str) -> bool:
    """Hasil: True bila .env.vercel ada dan ikut ditulis."""
    set_line(vENV, pKey, pValue)
    if vVERCEL.exists():
        set_line(vVERCEL, pKey, pValue)
    return vVERCEL.exists()
