# Rampio

Website pengelola SIT, UAT, dan List Issue. Repo ini harus **private**.

Nama yang tampil diatur di `backend/core/settings.py` (`sNAME`), `frontend/src/shared/brand.js`, dan `frontend/index.html`. Folder laptop, kode, dan database tetap memakai nama lama.

Kode aplikasi `MYDFMESH`. Database `DVMYDFM` (laptop) dan `DBMYDFM` (production).

## Menjalankan di laptop

Butuh Python 3.10 ke atas dan Node.js 20.19 ke atas (atau 22.12 ke atas).

Backend, terminal pertama:

```
cd "D:\M Asep S\defectmesh\backend"
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m scripts.init_db
.venv\Scripts\python -m scripts.create_admin
.venv\Scripts\python -m uvicorn app:app --reload --port 8040
```

Sebelum `init_db`, isi `MONGODB_URI` di `backend\.env`.

Frontend, terminal kedua:

```
cd "D:\M Asep S\defectmesh\frontend"
npm install
npm run dev
```

Buka http://localhost:5200

## Perintah lain (dari folder backend)

| Perintah | Kegunaan |
|---|---|
| `.venv\Scripts\python -m pytest` | Menjalankan semua tes |
| `.venv\Scripts\python -m scripts.create_admin --reset` | Mengganti password Admin yang lupa. User lain: halaman Users > **Reset password** |
| `.venv\Scripts\python -m scripts.dummy_data` | Mengisi data dummy: log, Master, dan Timeline yang cocok dengan log-nya. `--baru` mengganti dengan versi terbaru, `--hapus` menghapusnya. `--online`: dicadangkan dulu, lalu ditanya per project |
| tambahkan `--online` | Menjalankan script ke database asli `DBMYDFM` |

## Cloudinary untuk gambar bukti

Tanpa langkah ini, gambar disimpan di database (batas 300 MB). Setelah disambungkan, susunannya: `Rampio / Online atau Laptop / KODE - nama project / nama log / gambar`.

1. Buka https://console.cloudinary.com, lalu **Settings > API Keys**.
2. Salin baris **API environment variable** (`CLOUDINARY_URL=cloudinary://...`) dengan API secret yang sudah ditampilkan.
3. Dari folder backend:

```
.venv\Scripts\python -m scripts.connect_cloud
```

4. Tempel barisnya, Enter, lalu jalankan ulang backend.

Di Vercel, salin baris `CLOUDINARY_URL` dari `.env` ke Environment Variables.

- Gambar diunggah sebagai *authenticated*: link tanpa tanda tangan ditolak, dan website selalu memeriksa hak akses sebelum menampilkannya.
- Jangan menghapus atau mengganti nama gambar langsung di Cloudinary, karena di website akan tampil sebagai tidak ditemukan.
- Cadangan: **Properties > Picture backup > Unduh ZIP** (Admin dan Manage).
- Mengganti akun Cloudinary: jalankan lagi `scripts.connect_cloud` dengan kunci baru, ganti juga di Vercel, lalu `scripts.move_pictures` dan tempel kunci akun lama. Akun lama jangan ditutup sebelum gambarnya diperiksa.

### Tempat lain untuk gambar

| Tempat | Pengaturan |
|---|---|
| Cloudinary | `CLOUDINARY_URL` |
| Backblaze B2, AWS S3, Cloudflare R2 | `IMAGE_STORE_URL`, lewat `scripts.connect_storage` pilihan 2 |
| MongoDB | kosongkan keduanya. Hanya untuk gambar sedikit |

`IMAGE_STORE` (`S3`, `CLOUDINARY`, `MONGODB`) memaksa salah satu bila keduanya terisi. Setiap gambar mencatat tempatnya sendiri, jadi gambar lama tetap terbuka selama kunci lamanya masih ada. Memindahkannya: `scripts.move_pictures`.

## Online (Vercel)

Dua project dari repo yang sama: API (Root Directory `backend`) dan website (Root Directory `frontend`).

1. `.venv\Scripts\python -m scripts.go_online` membuat tabel di `DBMYDFM`, menyalin akun dan project pilihan, dan menulis `backend\.env.vercel`.
2. Push ke repo GitHub yang **private**. Email di `git config user.email` harus email akun GitHub pemilik Vercel, kalau tidak deploy ditolak.
3. Vercel: buat project API, tempel isi `.env.vercel` ke Environment Variables.
4. `.venv\Scripts\python -m scripts.set_address` memeriksa alamat API lalu mengisi `frontend/vercel.json`. Commit dan push.
5. Vercel: buat project website.

- Atlas > Network Access harus mengizinkan `0.0.0.0/0`, karena alamat server Vercel berubah-ubah.
- `scripts.go_online` bisa dijalankan lagi untuk menambah project dari laptop.
- Hapus project (Admin, Properties > General) memindahkannya ke **Trash** di halaman Projects. Dari sana bisa dipulihkan atau dihapus permanen, dan setelah 30 hari terhapus sendiri: setiap hari oleh jadwal di `backend/vercel.json`, atau saat Admin membuka halaman Projects.
- Hapus permanen ikut membuang gambarnya di Cloudinary, kecuali yang masih dipakai salinan project itu di laptop atau online. File backup tidak ikut terhapus.
- `scripts.reset_data` menghapus project beserta gambarnya, di online, laptop, atau keduanya. Akun tetap ada. Bila sasarannya online: wajib mengetik `DBMYDFM`, dan dicadangkan dulu ke folder `Sebelum reset`. Cadangan gagal = tidak ada yang dihapus. Gambar Cloudinary tidak ada di cadangan itu.
- Setelah online, data laptop dan data online terpisah. Gambar di Cloudinary dipakai bersama untuk project yang disalin, jadi menghapus gambar di satu tempat menghilangkannya di keduanya.

## Kategori project

Halaman Projects terpisah per kategori. Project mendapat **Project Category ID** dari kode kategori dan nomor urut, misalnya `FNC-00001`. ID data tetap memakai kode project (`MYF-SIT-0001`).

- Admin mengatur nama dan kode di Projects > **Kategori** (disimpan di `MYDFMESH_MSTCONFIGS`, `PROJECT_CATEGORIES`), dan memindahkan project di Properties > General. Kategori boleh dikosongkan; Manage bisa mengisi yang masih kosong.
- Nomor tidak pernah diberikan ke project lain. Project yang kembali ke kategori lamanya mendapat nomor lamanya.
- Kartu menampilkan fase yang berjalan hari ini dan persennya dari Timeline. Tiap kategori bisa ditutup, dan menampilkan 8 project dulu (HP: 4).
- Kode kategori terkunci dan kategorinya tidak bisa dihapus selama masih dipakai project, termasuk yang ada di Trash. Namanya selalu bisa diubah.

## Pengajuan project

Manage (di minimal satu project) bisa mengajukan project baru, paling banyak 3 sekaligus. Sampai disetujui Admin, project itu tidak bisa dibuka siapa pun. Disimpan di `MYDFMESH_MSTPROJECTS` dengan `BACTIVE` W (menunggu) atau R (ditolak: kodenya langsung bebas, dan terhapus sendiri setelah 30 hari). Pengaju mengusulkan akses anggota, Admin boleh mengubahnya. Nama atau kode yang sudah dipakai project aktif atau pengajuan lain ditolak. Timeline, kategori, dan log tidak memerlukan persetujuan.

## Timeline

Menu **Planning > Timeline** di setiap project: fase, aktivitas, milestone, dan Gantt.

- **Tempel dari Excel** (Manage): salin selnya di Excel, tempel, periksa, simpan. Hanya menambah.
- **Persen fase yang punya log SIT, UAT, atau UT**: selama tanggalnya belum lewat, selalu mengikuti hasil tes. Setelah lewat, mengikuti konfirmasi (centang). Belum dikonfirmasi = tetap dari log dan ditandai terlambat. Aktivitasnya hanya jadwal.
- **Kelompok**: fase dengan kelompok yang sama tampil di bawah satu judul, dan tanggal serta persennya dihitung dari fase di dalamnya.
- **Template**: dipilih saat Timeline dibuat, disimpan dari Pengaturan rencana. Hanya nama fase, kelompok, lama hari, dan jenis log. Yang bawaan ada di `backend/services/plan/plan_templates.py`.
- Client tidak bisa membuka Timeline.
- Pengaturan dan fase: Admin dan Manage. Aktivitas dan progress: Edit.
- Lama fase dihitung dalam hari kerja. Hari kerja dan libur diatur per project.
- Progress project: berdasarkan hari kerja setiap fase (bawaan), rata-rata aktivitas, atau bobot manual per fase. Milestone tidak ikut dihitung.
- "Rencana sampai hari ini" menghitung hari kerja yang sudah lewat. Hari ini belum ikut.
- Satu fase bisa berisi beberapa log, dan satu log paling banyak di satu fase. Diatur dari dialog fase, **Log baru**, atau **Atur log**.
- Fase lain: persennya dari aktivitas bila ada, kalau tidak diisi sendiri. Hasil tes berhenti di 99% sampai dikonfirmasi. Log yang masih kosong diisi sendiri. Log issue tidak mengubah persen.
- Fase yang sudah lewat dan dikonfirmasi: log terkunci untuk data baru sampai Manage membuka lagi fasenya. Hasil dan retest data lama selalu bisa diubah.
- Rumus hari kerja ada di dua tempat dan harus sama: `backend/services/plan/workdays.py` dan `frontend/src/features/plan/workdays.js`.

## Report

Menu **Planning > Report**: Timeline per fase dalam bentuk slide 16:9 untuk share screen, PDF, dan PPT. **Summary** hanya fase, **Detail** beserta aktivitasnya. PIC hanya bila dicentang, dan catatan konfirmasi tidak pernah ikut. Judul dan nama field selalu Inggris.

- Isi slide disusun sekali di `frontend/src/features/report/timelineSlides.js` sebagai daftar bentuk, lalu digambar ke layar, PDF, dan PPT.
- Nama client dan label untuk nama file diambil dari Timeline > Pengaturan.
- Pustaka `jspdf` dan `pptxgenjs` dimuat saat tombolnya ditekan saja.

### Laporan berkala (Daily, Weekly, Monthly, Yearly, Custom)

- Weekly selalu 7 hari sebelum hari meeting (Pengaturan report). Minggu yang meetingnya batal bisa digabung.
- Isinya otomatis dari Timeline dan Risk & Issue (`reportRows.js`). Tulisan tim (ringkasan, Remarks, Next action, lampu status) tersimpan sendiri sebagai konsep.
- Persen periode yang sudah lewat memakai catatan harian. Bila tidak ada catatannya, dipakai angka hari ini dan ada pemberitahuannya.
- **Tandai terkirim** menyimpan slide persis seperti yang terlihat. Tidak bisa diubah lagi; mengirim ulang periode yang sama menjadi Rev 1, 2, dan seterusnya.
- Tiga template di `themes.js`: Modern (bawaan), Photo, Plain. Halamannya di `periodSlides.js`, jadi satu kali diubah berlaku untuk ketiganya.
- Tabel: `MYDFMESH_TXNREPORTS` (konsep dan terkirim) dan `MYDFMESH_TXNREPIMGS` (logo dan foto). Semua gambar diatur di **Properties > Report**: logo client per project; logo tim serta foto sampul, foto penutup, dan latar tiap template satu untuk semua project, hanya Admin.

### Urutan tanggal

Aturannya di `backend/services/record/date_rules.py` (yang menentukan) dan `frontend/src/features/records/dateRules.js` (kalender). Mencatat kejadian yang sudah lewat boleh, tetapi Due Date, Target Date, Fixed Date, dan Retest Date tidak bisa sebelum Raised At atau Tested Date, Retest Date tidak bisa sebelum Fixed Date, dan tanggal yang sudah terjadi tidak bisa di masa depan. Berlaku juga untuk import Excel. Hanya tanggal yang sedang diubah yang diperiksa.

Template yang disembunyikan Admin (**Properties > Report**) hilang dari pilihan di semua project. Laporan terkirim tetap bisa dibuka dan diperbaiki dengan template aslinya.

## Risk & Issue

Menu **Planning > Risk & Issue**, untuk risk, issue, dan open item yang masuk ke laporan. Impact dan How to Resolve hanya untuk Risk dan Issue. Bug aplikasi tetap di log testing.

- Dibuat saat menunya pertama kali dibuka. Teknisnya sebuah log berjenis `RISK`, jadi pencarian, Excel, riwayat, dan Atur log (ganti nama, sembunyikan, tambah field) sama dengan log lain.
- Tidak masuk Overview, dan tidak bisa dibagikan lewat link client.

## Catatan progress harian

Setiap dini hari Vercel memanggil `/api/cron/daily` (jadwal di `backend/vercel.json`) untuk mencatat progress hari yang baru selesai ke `MYDFMESH_TXNDAILY`, sekitar 70 KB per project per tahun. Laporan bulan lalu memakai catatan ini.

## Notifikasi

Lonceng di sebelah tombol tema. Satu baris per penerima di `MYDFMESH_TXNNOTIFS`, dihapus 30 hari setelah dibaca, dan yang belum dibaca setelah 180 hari. Client tidak mendapat notifikasi.

- **Urusan akun**, hanya untuk Admin: lupa password (tidak bisa dimatikan), pendaftaran baru, ruang simpan mulai penuh.
- **Kabar project**: skenario FAILED, dibuka lagi, data baru di log issue dan Risk & Issue, melewati Due Date, fase tes lewat jadwal. Awalnya untuk View, Edit, dan Manage. Admin tidak.
- Admin mengatur role penerimanya dan bisa menambah aturan sendiri (jenis log + Status) di lonceng > ikon roda gigi. Berlaku di semua project, disimpan di `MYDFMESH_MSTCONFIGS` (`NOTIFY_RULES`).
- Setiap orang bisa mematikan miliknya sendiri di halaman yang sama.
- Yang mengerjakan tidak dikabari pekerjaannya sendiri. Kejadian yang sama digabung selama belum dibaca.
- Due Date, jadwal, dan ruang simpan diperiksa sekali sehari oleh `/api/cron/daily`. Alamat cron tidak memakai login, jadi pekerjaannya dibatasi sekali per 10 menit (`core/once.py`).

## Usage dan History

- **Usage** (Admin): MongoDB dari 512 MB (semua database di cluster) dan Cloudinary dari kredit bulanannya. Hijau di bawah 60%, kuning 60%, merah 80%. Pemakaian Vercel dilihat di vercel.com.
- **History > Hapus riwayat lama** (Admin): semua riwayat sebelum satu tanggal. Penghapusannya sendiri tetap tercatat.

## Trash

- **Trash** di tiap project (Edit dan Manage): data semua log, gambar, dan log beserta isinya. **Projects > Trash** (Admin): project yang dihapus, dan isi Trash semua project.
- Terhapus permanen sendiri setelah 30 hari lewat `/api/cron/trash`. Data yang dihapus sebelum fitur ini ada mendapat 30 hari penuh.
- Edit hanya melihat dan memulihkan hapusannya sendiri. Hapus permanen: Manage di project-nya, Admin di semua project. View dan client tidak melihat Trash.
- Hapus permanen membuang datanya, gambarnya di tempat penyimpanan, riwayatnya, dan notifikasinya. Yang tersisa satu catatan di History: siapa, kapan, dan ID-nya. Salinannya di Backup hilang paling lama 30 hari kemudian.
- Kode log yang ada di Trash masih terpakai. ID data tidak pernah dipakai ulang.
- Tanpa Trash: isi Master (hanya yang tidak dipakai yang bisa dihapus) dan link client (langsung terhapus, beserta nama dan email orangnya). Link kedaluwarsa terhapus sendiri setelah 30 hari.

## Backup otomatis dan restore

Tiap project di-backup setiap malam oleh Vercel ke Backblaze B2 (atau AWS S3, Cloudflare R2), terkunci dengan `BACKUP_KEY`.

1. Buat bucket **private** khusus Rampio, dan Application Key dengan hak **Read and Write** hanya untuk bucket itu.
2. Dari folder backend: `.venv\Scripts\python -m scripts.connect_storage`, pilih 1.
3. Salin `BACKUP_STORE_URL` dan `BACKUP_KEY` dari `backend\.env.vercel` ke Environment Variables rampio-api, lalu Redeploy.

- **Simpan `BACKUP_KEY` di pengelola password.** Tanpa kunci itu tidak ada backup yang bisa dibuka.
- Disimpan 30 hari, dan tiga yang terbaru tidak pernah dihapus otomatis. Project yang dihapus permanen ikut membuang semua backup-nya.
- Membuat: **Properties > Backup** (Admin dan Manage), atau menu **Backup** untuk semua project (Admin). Restore: Admin saja.
- *Kembalikan yang hilang saja* tidak menyentuh data lain. *Kembalikan seluruh project* menghapus perubahan sesudahnya. Keduanya membuat backup *Before Restore* dulu.
- Tidak ikut: gambar bukti dan link client. Akses anggota tidak berubah saat restore.
- Database hilang seluruhnya: `.venv\Scripts\python -m scripts.rebuild` membangunnya lagi dari backup terakhir, termasuk akun.

## Cadangan ke laptop

Tidak wajib bila backup otomatis sudah tersambung. Dari folder backend, di laptop:

```
.venv\Scripts\python -m scripts.backup
```

- Pertama kali: pilih folder, lalu pilih `y` supaya dijalankan sendiri setiap hari jam 12:00 (atau begitu laptop menyala). Mengatur ulang jadwalnya: tambahkan `--jadwal`.
- Isinya semua tabel `DBMYDFM` dalam satu ZIP yang sudah diperiksa ulang. Disimpan: 14 hari terakhir, dan satu per bulan selama 12 bulan. Hasil setiap kali jalan ada di `backup.log`.
- ZIP ini berisi data client dan password yang sudah diacak. Jangan dibagikan.
- File gambar di Cloudinary tidak ikut. Cadangannya: Properties > Picture backup.
- Admin diingatkan di halaman Projects bila sudah lebih dari 3 hari tidak dicadangkan.
- Mengembalikan: `.venv\Scripts\python -m scripts.restore`. Bisa satu project saja atau semuanya, ke online atau ke laptop. Isi yang sekarang disimpan dulu di folder `Sebelum restore`.

## Sync otomatis ke Excel atau Google Sheets

Halaman log > **Excel > Sync otomatis** (Admin dan Manage). Satu arah: website ke Excel. Langkah pemasangannya ada di dialog itu.

- Link-nya berupa CSV (`/api/data/...`) yang terbuka tanpa login, jadi perlakukan seperti password. **Ganti link** atau **Matikan sync** berlaku seketika.
- Kuncinya dihitung dari `JWT_SECRET_KEY`, sama seperti link client.

## Link client

**Properties > Client links > Buat link** (Admin dan Manage). Client membuka link, mengetik nama, lalu hanya melihat log yang dipilih.

- **View** hanya melihat. **Edit** bisa mengisi hasil tes dan retest, menambah issue, dan mengunggah gambar. Aturannya di `backend/services/guest/guest_rules.py`, dan harus sama dengan `frontend/src/features/guest/rules.js`.
- Client hanya bisa memakai alamat yang tertulis di `aOPEN` (`backend/routers/guest.py`). Fitur baru otomatis tertutup untuk client.
- Master yang dikirim ke client hanya berisi nama yang dipakai di log yang dibagikan, ditambah nilai awal yang umum (`_for_guest` di `value_service.py`). Nama aplikasi, PIC, dan client lain di log lain tidak ikut.
- Dua link untuk log yang sama saling melihat isi log itu. Untuk perusahaan yang berbeda, pakai log atau project sendiri. Form link memperingatkan hal ini.
- **Siapa yang bisa membuka:** *Orang tertentu* (`VMODE` PEOPLE) memakai satu link, tetapi hanya email di `APEOPLE` yang bisa masuk; *Siapa saja* cukup mengetik nama. Link lama tetap *Siapa saja*. Email tidak dibuktikan dengan kode, atas keputusan pemilik.
- Email yang dihapus dari daftar langsung keluar. Daftarnya hanya terlihat oleh Admin dan Manage; di History hanya jumlahnya yang tertulis.
- Kunci link dihitung dari `JWT_SECRET_KEY`. Kalau kunci itu diganti, semua link lama mati dan harus disalin ulang.

## Isi folder

| Lokasi | Isi |
|---|---|
| `backend/app.py` | Pintu masuk API |
| `backend/core/` | Koneksi database, keamanan, hak akses, pesan ID/EN |
| `backend/routers/` | Alamat API |
| `backend/services/auth/` | Daftar, masuk, persetujuan, akses user |
| `backend/services/project/` | Project, riwayat edit, dan penghapusan riwayat lama |
| `backend/services/master/` | Hierarki Application, Section, Module, Tab, dan daftar nilai lain |
| `backend/services/log/` | Log per project: buat, ganti nama, hapus, atur field |
| `backend/services/record/` | Isi log: aturan field (`kinds.py`), alur retest (`flow.py`), simpan, hubungan antar ID, kerja bersama |
| `backend/services/file/` | Gambar bukti. Tersimpan di Cloudinary bila sudah disambungkan, atau di database dengan batas `FILES_MAX_MB` |
| `backend/services/guest/` | Link client dan aturan apa yang boleh diubah client |
| `backend/services/excel/` | Export, template, dan import Excel. File tidak disimpan di server |
| `backend/scripts/` | Membuat collection, akun Admin, dan data dummy |
| `backend/tests/` | Tes otomatis |
| `frontend/src/shared/` | Navbar, dialog, status masuk, bahasa dan tema |
| `frontend/src/features/auth/` | Masuk, daftar, akun |
| `frontend/src/features/projects/` | Daftar project, pengaturan, riwayat |
| `frontend/src/features/logs/` | Log baru, Atur log, ringkasan log |
| `frontend/src/features/records/` | Halaman isi log: tabel, form, retest |
| `frontend/src/features/files/` | Gambar bukti di form |
| `frontend/src/features/excel/` | Menu Excel dan dialog import |
| `frontend/src/features/master/` | Halaman Master |
| `frontend/src/shared/table/` | Cari, filter, urut, halaman. Dipakai semua tabel |
| `frontend/src/features/users/` | Persetujuan, peran, dan akses: per user atau per project |
| `frontend/src/i18n/` | Teks Indonesia dan Inggris |
| `frontend/src/styles/` | CSS per bagian |

## Anggota baru

Pendaftaran umum ditutup. Admin membuat link di **Users > Undang anggota** (3 hari, sekali pakai), lalu menyetujui akunnya.

## Standar AntiasTech

Rampio mengikuti `docs/STANDAR-ANTIASTECH.md` di repo `asepms2023/my-finance`. Yang sengaja berbeda, jangan disamakan lagi:

- **Bahasa awal selalu Inggris**, tidak mengikuti bahasa HP. Setelah seseorang memilih ID, pilihannya diingat.
- Nama field, isi dropdown, ringkasan total, menu, dan field report tetap Inggris di kedua bahasa. Teks Indonesia memakai "Anda", karena client ikut membacanya.
- Tabel mulai 10 baris.
- Warna diatur per project, bukan per user. Tombol tetap biru, supaya project berwarna merah tidak membuat Simpan terlihat seperti Hapus.
- Logo dan nama AntiasTech ada di aplikasi dan halaman client, tidak di PPT, PDF, atau mode presentasi.
- Ingatan tampilan ada di `shared/sticky.js` dan `shared/scrollMemory.js`, dihapus saat keluar atau sesi habis.

## Username

User bisa mengganti username sendiri 3 kali, selamanya, dengan password. Setelah itu lewat Admin di halaman Users. Username lama tidak bisa dipakai akun lain. Login, akses, dan History tidak terpengaruh, karena memakai nomor akun dan nama tampilan.

## Peran dan akses

| Peran | Hak |
|---|---|
| Admin (boleh lebih dari satu) | Semua project, persetujuan user, akses user, peran user lain |
| Member, Manage | Edit, ditambah: membuat dan mengatur log, merapikan Master, dan menghapus data siapa pun |
| Member, Edit | Melihat dan mengisi project itu, menghapus data buatannya sendiri |
| Member, View | Hanya melihat project itu |
| Member, No access | Project tidak terlihat sama sekali |

## Aturan yang harus tetap berlaku

- Setiap alamat API yang menyentuh isi project wajib memakai `get_project`, `get_project_edit`, atau `get_project_manage` (`backend/core/auth_deps.py`). Tanpa itu, user bisa melihat data project lain.
- Project yang tidak boleh dilihat dijawab sama seperti project yang tidak ada (404).
- Field baru ditulis di dua tempat dengan nama yang sama: `backend/services/record/kinds.py` dan `frontend/src/features/records/` (`testFields.js` atau `issueFields.js`).
- Setiap menu data adalah log (`MYDFMESH_MSTLOGS`). Kode log tersimpan di `VKIND` dan di ID data, jadi tidak boleh diubah.
- Status mencatat tes pertama. Perbaikan dan retest dicatat terpisah, dan putaran lama disimpan di `AROUNDS`.
- Import selalu diperiksa dulu (`check`), lalu disimpan (`save`) dengan pemeriksaan yang sama. Tidak pernah mengosongkan isi, dan tidak menimpa perubahan yang lebih baru tanpa dicentang.
- Data client tidak boleh masuk ke repo, termasuk di tes dan data contoh.
