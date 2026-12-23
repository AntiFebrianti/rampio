# =========================
# MENGENALI GAMBAR DARI ISINYA, bukan dari nama file. SVG tidak diterima karena bisa berisi script.
# =========================
def image_type(pData: bytes) -> str:
    """'' = bukan gambar yang didukung."""
    if pData.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if pData.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if pData[:4] == b"RIFF" and pData[8:12] == b"WEBP":
        return "image/webp"
    return ""
