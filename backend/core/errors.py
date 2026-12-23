# =========================
# ERROR APLIKASI: dilempar service, diterjemahkan & dibalas oleh app.py
# =========================


class AppError(Exception):
    def __init__(self, pHttp: int, pCode: str, pData: dict | None = None, **pArgs):
        super().__init__(pCode)
        self.nHttp = pHttp
        self.sCode = pCode      # kunci teks di core/i18n.py
        self.aData = pData
        self.vArgs = pArgs      # nilai untuk mengisi {placeholder} pada teks
