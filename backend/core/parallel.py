# =========================
# Menjalankan beberapa permintaan ke database BERSAMAAN, untuk yang tidak saling menunggu. Tiap permintaan punya waktu tempuh, jadi ini memangkas lamanya Save.
# Jangan memanggil together() dari dalam pekerjaan together() yang lain: bisa saling menunggu tempat.
# =========================
from concurrent.futures import ThreadPoolExecutor, wait

_vPool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="db")


def together(*pJobs) -> list:
    """Hasilnya berurutan. Bila ada yang gagal, semuanya ditunggu dulu, lalu error pertama diteruskan."""
    aRuns = [_vPool.submit(fn) for fn in pJobs]
    wait(aRuns)
    return [v.result() for v in aRuns]
