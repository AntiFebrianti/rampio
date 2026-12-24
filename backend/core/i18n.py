# =========================
# TEKS DUA BAHASA (ID default, EN). Bahasa diambil dari header X-DFM-Lang.
# =========================
from contextvars import ContextVar

vLangCtx: ContextVar[str] = ContextVar("vLangCtx", default="ID")
aLANGS = ("ID", "EN")

vTEXT = {
    # Umum
    "OK": ("Berhasil", "Success"),
    "INVALID_REQUEST": ("Isian tidak valid", "Invalid request"),
    "FORBIDDEN": ("Akses ditolak", "Forbidden"),
    "NOT_FOUND": ("Tidak ditemukan", "Not found"),
    "SERVER_ERROR": ("Terjadi kesalahan di server. Coba lagi.", "Something went wrong on the server. Try again."),
    "DB_DOWN": ("Database tidak bisa dihubungi. Coba lagi sebentar.", "The database cannot be reached. Try again shortly."),
    "NOT_SIGNED_IN": ("Sesi berakhir. Silakan masuk lagi.", "Your session has ended. Please sign in again."),
    "ADMIN_ONLY": ("Hanya Admin yang boleh melakukan ini", "Only an Admin can do this"),
    # Password
    "PW_LENGTH": ("Password harus 8 sampai 64 karakter", "Password must be 8 to 64 characters"),
    "PW_LETTER_NUMBER": ("Password harus berisi huruf dan angka", "Password must contain letters and numbers"),
    "PW_SYMBOL": ("Password harus berisi simbol: @ _ - ! . $ # &", "Password must contain a symbol: @ _ - ! . $ # &"),
    "PW_CHARS": ("Password hanya boleh huruf, angka, dan simbol @ _ - ! . $ # &",
                 "Password may only use letters, numbers and @ _ - ! . $ # &"),
    "PW_WEAK": ("Password terlalu mudah ditebak. Hindari karakter berulang, kata umum, dan username.",
                "Password is too easy to guess. Avoid repeated characters, common words and your username."),
    "PW_SAME": ("Password baru harus berbeda dari yang lama", "The new password must be different"),
    "PW_WRONG": ("Password salah", "Incorrect password"),
    # Login & registrasi
    "LOGIN_FAILED": ("Username/email atau password salah", "Incorrect username/email or password"),
    "LOGIN_LOCKED": ("Terlalu banyak percobaan. Coba lagi dalam {n} menit.",
                     "Too many attempts. Try again in {n} minute(s)."),
    "ACCOUNT_PENDING": ("Akun Anda masih menunggu persetujuan Admin", "Your account is still waiting for Admin approval"),
    "ACCOUNT_CLOSED": ("Akun ini tidak aktif. Hubungi Admin.", "This account is not active. Contact the Admin."),
    "INVITE_INVALID": ("Undangan ini sudah dipakai atau kedaluwarsa. Minta undangan baru ke Admin.", "This invitation has been used or has expired. Ask an Admin for a new one."),
    "REG_FULL": ("Pendaftaran sedang penuh. Hubungi Admin.", "Registration is full right now. Contact the Admin."),
    "EMAIL_INVALID": ("Alamat email tidak valid", "Invalid email address"),
    "EMAIL_TAKEN": ("Email sudah dipakai", "This email is already in use"),
    "USERNAME_INVALID": ("Username 3-30 karakter: huruf kecil, angka, titik, garis bawah",
                         "Username must be 3-30 characters: lowercase letters, numbers, dot, underscore"),
    "USERNAME_TAKEN": ("Username sudah dipakai", "This username is already taken"),
    "NAME_INVALID": ("Nama harus 1 sampai 50 karakter", "Name must be 1 to 50 characters"),
    # User (Admin)
    "USER_MISSING": ("User tidak ditemukan", "User not found"),
    "USER_IS_ADMIN": ("User ini Admin. Ubah perannya menjadi Member dulu.", "This user is an Admin. Change the role to Member first."),
    "ACCESS_INVALID": ("Akses harus View, Edit, Manage, atau tanpa akses", "Access must be View, Edit, Manage or no access"),
    "ROLE_SELF": ("Anda tidak bisa mengubah peran sendiri. Minta Admin lain.", "You cannot change your own role. Ask another Admin."),
    "ROLE_NOT_ACTIVE": ("Setujui user ini dulu sebelum mengubah perannya", "Approve this user before changing the role"),
    "ACCESS_EMPTY": ("Pilih minimal satu project", "Select at least one project"),
    # Project
    "PROJECT_MISSING": ("Project tidak ditemukan", "Project not found"),
    "PROJECT_NAME": ("Nama project harus 1 sampai 60 karakter", "Project name must be 1 to 60 characters"),
    "PROJECT_CODE": ("Kode project 2 sampai 5 huruf besar atau angka, diawali huruf",
                     "Project code must be 2 to 5 capital letters or numbers, starting with a letter"),
    "PROJECT_CODE_TAKEN": ("Kode project sudah dipakai", "This project code is already in use"),
    "VIEW_ONLY": ("Anda hanya bisa melihat project ini", "You can only view this project"),
    "MANAGE_ONLY": ("Hanya Admin atau user dengan akses Manage yang boleh melakukan ini",
                    "Only an Admin or a user with Manage access can do this"),
    "KEEP_INVALID": ("Durasi riwayat harus 3, 6, 12, atau 24 bulan", "History must be kept for 3, 6, 12 or 24 months"),
    "KEEP_SHORTER": ("{n} riwayat yang lebih lama akan dihapus permanen", "{n} older history entries will be permanently deleted"),
    # Master
    "NAME_EMPTY": ("Nama harus 1 sampai 80 karakter", "Name must be 1 to 80 characters"),
    "NODE_MISSING": ("Data Master tidak ditemukan. Mungkin sudah dihapus.", "Master item not found. It may have been deleted."),
    "NODE_LEVEL": ("Susunannya harus Application, Section, Module, lalu Tab", "The order must be Application, Section, Module, then Tab"),
    "NODE_EXISTS": ("\"{s}\" sudah ada", "\"{s}\" already exists"),
    "NODE_USED": ("Tidak bisa dihapus karena masih dipakai {n} data. Ubah nama atau gabungkan.",
                  "Cannot be deleted because {n} items still use it. Rename or merge it."),
    "NODE_CHILDREN": ("Hapus dulu isi di bawahnya", "Delete the items under it first"),
    "VALUE_LOCKED": ("\"{s}\" dipakai aturan otomatis, jadi tidak bisa diubah atau dihapus",
                     "\"{s}\" is used by automatic rules, so it cannot be changed or deleted"),
    # SIT, UAT, List Issue
    "REC_MISSING": ("Data tidak ditemukan. Mungkin sudah dihapus.", "Item not found. It may have been deleted."),
    "REC_REQUIRED": ("Wajib diisi: {s}", "Required: {s}"),
    "REC_LONG": ("{s} terlalu panjang (maksimal {n} karakter)", "{s} is too long (maximum {n} characters)"),
    "REC_CHOICE": ("Nilai {s} tidak dikenal", "Unknown value for {s}"),
    "REC_CONFLICT": ("{s} baru saja diubah orang lain. Perubahan Anda belum disimpan.",
                     "{s} was just changed by someone else. Your change has not been saved."),
    "REC_DELETE": ("Hanya pembuatnya, Admin, atau user Manage yang boleh menghapus. Anda bisa mengubah Status menjadi CLOSED.",
                   "Only its creator, an Admin or a Manage user can delete it. You can set the Status to CLOSED."),
    "NUMBER_INVALID": ("{s} harus berupa angka", "{s} must be a number"),
    "URL_INVALID": ("{s} harus berupa link yang diawali https://", "{s} must be a link starting with https://"),
    "PIC_COMMA": ("Nama PIC tidak boleh memakai koma. Tambahkan satu per satu.", "A PIC name cannot contain a comma. Add them one by one."),
    # Log & field
    "LOG_MISSING": ("Log tidak ditemukan. Mungkin sudah dihapus.", "Log not found. It may have been deleted."),
    "LOG_NAME": ("Nama harus 1 sampai {n} karakter", "The name must be 1 to {n} characters"),
    "LOG_CODE": ("Kode 2 sampai 5 huruf besar atau angka, diawali huruf", "The code must be 2 to 5 capital letters or numbers, starting with a letter"),
    "LOG_FULL": ("Satu project paling banyak {n} log", "A project can have at most {n} logs"),
    "LOG_USED": ("Log ini masih berisi {n} data, jadi tidak bisa dihapus", "This log still has {n} items, so it cannot be deleted"),
    "FIELD_LOCKED": ("Field wajib tidak bisa disembunyikan", "Mandatory fields cannot be hidden"),
    "FIELD_FULL": ("Paling banyak {n} field tambahan", "At most {n} custom fields"),
    "FIELD_OPTIONS": ("Dropdown perlu 1 sampai {n} pilihan, masing-masing paling panjang 80 karakter", "A dropdown needs 1 to {n} options of at most 80 characters"),
    "FIELD_USED": ("\"{s}\" masih terisi di {n} data. Sembunyikan saja, atau kosongkan dulu isinya.",
                   "\"{s}\" still has a value in {n} items. Hide it instead, or clear the values first."),
    "DATE_INVALID": ("{s} bukan tanggal yang benar", "{s} is not a valid date"),
    "ISS_UNKNOWN": ("{s} tidak ditemukan di project ini", "{s} was not found in this project"),
    "ISS_SELF": ("Issue tidak bisa menjadi duplikat dirinya sendiri", "An issue cannot be a duplicate of itself"),
    "ISS_LINKED": ("Issue ini masih ditunjuk {s}. Kosongkan ID-nya di sana dulu.", "This issue is still used by {s}. Clear its ID there first."),
    "SOURCE_LATER": ("{s} bukan dari tahap sebelumnya, jadi tidak bisa menjadi Source ID", "{s} is not from an earlier stage, so it cannot be the Source ID"),
    "COPY_EMPTY": ("Pilih skenario yang akan disalin", "Select the scenarios to copy"),
    # Gambar bukti
    "FILE_TYPE": ("File ini bukan gambar yang didukung (PNG, JPG, atau WebP)", "This file is not a supported picture (PNG, JPG, or WebP)"),
    "FILE_BIG": ("Gambar terlalu besar (batas {n} MB)", "The picture is too large (limit {n} MB)"),
    "FILE_MANY": ("Satu data paling banyak {n} gambar", "An item can have at most {n} pictures"),
    "FILE_FULL": ("Ruang gambar sudah penuh ({n} MB untuk semua project). Hapus gambar yang tidak diperlukan, atau hubungi Admin.",
                  "The picture storage is full ({n} MB for all projects). Delete pictures you do not need, or contact an Admin."),
    "FILE_MISSING": ("Gambar tidak ditemukan. Mungkin sudah dihapus.", "Picture not found. It may have been deleted."),
    "CLOUD_KEY": ("Kunci Cloudinary belum diisi atau tidak berlaku lagi. Hubungi Admin. Data lain tetap bisa dipakai.",
                  "The Cloudinary key is missing or no longer valid. Contact an Admin. Other data still works."),
    "CLOUD_DOWN": ("Tempat penyimpanan gambar tidak bisa dihubungi. Coba lagi sebentar.", "The picture storage cannot be reached. Try again shortly."),
    "LINK_INVALID": ("Link ini sudah tidak berlaku. Minta link baru ke tim yang mengirimnya.", "This link is no longer valid. Ask the team that sent it for a new one."),
    "LINK_MISSING": ("Link tidak ditemukan", "Link not found"),
    "LINK_TEAM": ("\"{s}\" sudah dipakai sebagai label tim internal. Pakai label lain untuk client.", "\"{s}\" is already the internal team label. Use another label for clients."),
    "TEAM_TAKEN": ("\"{s}\" sudah dipakai sebagai label link client. Pakai label lain untuk tim.", "\"{s}\" is already used by a client link. Use another label for the team."),
    "ALIAS_TAKEN": ("\"{s}\" sudah dipakai user lain", "\"{s}\" is already used by another user"),
    "RESET_INVALID": ("Link reset ini sudah dipakai atau kedaluwarsa. Minta link baru ke Admin.", "This reset link was already used or has expired. Ask an Admin for a new one."),
    "RESET_NOT_ACTIVE": ("Link reset hanya untuk user lain yang aktif. Password sendiri diganti lewat ikon pengaturan.", "Reset links are only for other active users. Change your own password from the settings icon."),
    "ALIAS_LONG": ("Paling panjang {n} huruf", "At most {n} characters"),
    "LINK_TEXT": ("Isi 2 sampai {n} huruf", "Enter 2 to {n} characters"),
    "LINK_LOGS": ("Pilih minimal satu log", "Choose at least one log"),
    "GUEST_NAME": ("Isi nama Anda dulu", "Enter your name first"),
    "GUEST_FIELD": ("Bagian ini hanya bisa diubah oleh tim: {s}", "Only the team can change this: {s}"),
    "GUEST_SCENARIO": ("Skenario di log ini hanya bisa ditambah oleh tim", "Only the team can add scenarios to this log"),
    "GUEST_STATUS": ("Status ini belum bisa diubah. PASSED atau REOPENED bisa dipilih setelah tim menandai DONE.",
                     "This status cannot be changed yet. PASSED or REOPENED can be chosen once the team marks it DONE."),
    "GUEST_QUOTA": ("Batas {n} data per hari untuk link ini sudah tercapai. Hubungi tim.", "This link has reached its limit of {n} entries per day. Contact the team."),
    "FILE_DELETE": ("Anda hanya bisa menghapus gambar yang Anda unggah sendiri", "You can only delete pictures you uploaded"),
    # Excel
    "XLS_BAD": ("File tidak bisa dibaca. Simpan sebagai .xlsx tanpa password, lalu coba lagi.", "The file cannot be read. Save it as .xlsx without a password, then try again."),
    "FEED_BIG": ("Isi log terlalu besar untuk sync otomatis. Pakai Export.", "This log is too large for automatic sync. Use Export."),
    # Timeline
    "PLAN_NONE": ("Buat rencana project dulu di menu Timeline", "Create the project plan first in the Timeline menu"),
    "PLAN_NAME": ("Nama harus 1 sampai 100 karakter", "Name must be 1 to 100 characters"),
    "PLAN_DATES": ("Tanggal selesai tidak boleh sebelum tanggal mulai", "The end date cannot be before the start date"),
    "PLAN_LONG": ("Rentang tanggalnya terlalu panjang. Periksa tahunnya.", "The date range is too long. Check the year."),
    "PLAN_LABEL": ("Label client hanya boleh huruf, angka, spasi, _ dan -, paling banyak 20 karakter", "The client label may only use letters, numbers, spaces, _ and -, up to 20 characters"),
    "PLAN_WORKDAYS": ("Pilih minimal satu hari kerja", "Select at least one working day"),
    "PLAN_HOLIDAY": ("Satu libur paling lama 60 hari", "One holiday can be at most 60 days"),
    "PLAN_CHANGED": ("Baru saja diubah orang lain. Isian Anda belum disimpan. Tutup, lalu buka lagi untuk melihat yang terbaru.", "Someone else just changed this. Your entry is not saved. Close it and open it again to see the latest."),
    "PLAN_FULL": ("Sudah mencapai batas {n}", "The limit of {n} has been reached"),
    "PLAN_MISSING": ("Fase atau aktivitas ini sudah dihapus", "This phase or activity has been deleted"),
    "PLAN_FROM_ACTS": ("Persen fase ini dihitung dari aktivitasnya", "This phase's percentage comes from its activities"),
    "XLS_BIG": ("File terlalu besar (batas {n} MB). Hapus gambar di dalamnya atau bagi menjadi beberapa file.", "The file is too large (limit {n} MB). Remove pictures or split it into several files."),
    "XLS_EMPTY": ("Tidak ada baris data di file ini", "This file has no data rows"),
    "IMP_DEFAULT": ("Nilai tetap belum benar: {s}", "The fixed value is not valid: {s}"),
    "IMP_CHOICE": ("{s}: \"{v}\" tidak dikenal. Pasangkan nilainya, atau perbaiki di Excel.", "{s}: \"{v}\" is not recognised. Match the value, or fix it in Excel."),
    "IMP_LINK": ("{s}: {v} tidak ditemukan, atau bukan dari tahap sebelumnya", "{s}: {v} was not found, or is not from an earlier stage"),
    "IMP_GONE": ("{s} tidak ada di log ini. Mungkin sudah dihapus. Kosongkan ID-nya untuk membuat data baru.", "{s} is not in this log. It may have been deleted. Clear the ID to create a new item."),
    "IMP_TWICE": ("{s} ada lebih dari sekali di file ini", "{s} appears more than once in this file"),
    "IMP_OLDID": ("ID lama {s} tidak dipakai. Data mendapat ID baru.", "The old ID {s} is not kept. The item gets a new ID."),
    "IMP_STATUS": ("Status {s} dibaca sebagai FAILED dengan Retest Status {s}", "Status {s} is read as FAILED with Retest Status {s}"),
    "IMP_RETEST": ("Retest Status {s} diabaikan karena Status bukan FAILED", "Retest Status {s} is ignored because Status is not FAILED"),
    "IMP_LATER": ("Perlu dilengkapi nanti: {s}", "To be completed later: {s}"),
    "IMP_NEWER": ("Sudah diubah di website setelah file ini diexport", "Changed on the website after this file was exported"),
    "IMP_NOSTAMP": ("File ini tidak mencatat kapan diexport, jadi tidak bisa dipastikan datanya masih terbaru", "This file does not record when it was exported, so it may be out of date"),
    "IMP_SAME": ("Judul, aplikasi, dan module sama dengan {s}", "Same title, application, and module as {s}"),
    "IMP_TWIN": ("Isinya sama dengan baris {n}", "Same content as row {n}"),
}


def norm_lang(pLang: str | None) -> str:
    sLang = (pLang or "").upper()[:2]
    return sLang if sLang in aLANGS else "ID"


def tr(pCode: str, **pArgs) -> str:
    aText = vTEXT.get(pCode)
    if not aText:
        return pCode
    sText = aText[aLANGS.index(vLangCtx.get())]
    return sText.format(**pArgs) if pArgs else sText
