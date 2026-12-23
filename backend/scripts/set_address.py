# =========================
# MENYAMBUNGKAN WEBSITE KE API setelah backend ter-deploy. Dari folder backend:  python -m scripts.set_address
# Alamatnya diperiksa dulu: kalau ternyata milik orang lain, password user akan terkirim ke sana.
# =========================
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

vROOT = Path(__file__).resolve().parent.parent.parent
vVERCEL, vENV = vROOT / "frontend" / "vercel.json", vROOT / "backend" / ".env.vercel"
_reURL = re.compile(r"^https://[a-z0-9.-]+\.[a-z]{2,}$")


def clean(pText: str) -> str:
    sText = pText.strip().lower()
    sText = re.sub(r"^(https?://)?([^/\s]+).*$", r"https://\2", sText)
    return sText if _reURL.match(sText) else ""


def check_api(pUrl: str) -> str:
    """Kosong = benar milik Rampio dan databasenya tersambung."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{pUrl}/api/health", headers={"User-Agent": "Rampio"}), timeout=40) as vResp:
            vData = json.loads(vResp.read())["Data"]
    except urllib.error.HTTPError as vError:
        return {401: "Alamat ini dikunci Vercel. Di project itu buka Settings > Deployment Protection, atau pakai alamat di bagian Domains.",
                404: "Tidak ada API di alamat ini. Periksa lagi alamatnya di bagian Domains.",
                503: "API menyala, tetapi database tidak tersambung. Di Atlas > Network Access harus ada 0.0.0.0/0."}.get(
                    vError.code, f"API menjawab error {vError.code}. Periksa Environment Variables, lalu Redeploy.")
    except (OSError, ValueError, KeyError, TypeError):
        return "Alamat ini tidak bisa dibuka, atau isinya bukan API Rampio."
    if not isinstance(vData, dict) or vData.get("App") != "MYDFMESH":
        return "Alamat ini bukan API Rampio. Jangan dipakai."
    return "" if vData.get("Env") == "production" else "APP_ENV di Vercel belum production. Perbaiki, lalu Redeploy."


def save(pApi: str, pWeb: str) -> None:
    sText = vVERCEL.read_text(encoding="utf-8")
    vVERCEL.write_text(re.sub(r"https://[^/\"]+/api/:path\*", f"{pApi}/api/:path*", sText), encoding="utf-8", newline="\n")
    if vENV.exists():
        vENV.write_text(re.sub(r"(?m)^FRONTEND_ORIGIN=.*$", f"FRONTEND_ORIGIN={pWeb}", vENV.read_text(encoding="utf-8")), encoding="utf-8")


def main() -> int:
    sApi = clean(input("Alamat API dari Vercel (misalnya rampio-api.vercel.app): "))
    if not sApi:
        print("Bentuk alamatnya belum benar.")
        return 1
    print("Memeriksa...")
    if sError := check_api(sApi):
        print(f"\nBELUM DISIMPAN. {sError}")
        return 1
    sWeb = clean(input("OK, ini API Rampio milik Anda.\nAlamat website yang akan dipakai user (misalnya rampio.vercel.app): "))
    if not sWeb:
        print("Bentuk alamatnya belum benar. Tidak ada yang disimpan.")
        return 1
    save(sApi, sWeb)
    print(f"\nTersimpan di frontend/vercel.json: {sApi}")
    print(f"Pastikan FRONTEND_ORIGIN di project API Vercel berisi: {sWeb}")
    print("Berikutnya: commit dan push.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
