# =========================
# PENYIMPANAN YANG MENDUKUNG API S3: Backblaze B2, AWS S3, Cloudflare R2, dan sejenisnya.
# Alamatnya satu baris: s3://KEY_ID:SECRET@endpoint/bucket  (diisi oleh: python -m scripts.connect_storage)
# Bucket harus private. Setiap permintaan ditandatangani di sini, jadi tidak ada paket tambahan.
# =========================
import hashlib
import hmac
import logging
import re
import xml.etree.ElementTree as ET
from typing import NamedTuple
from urllib.parse import quote

from defusedxml.ElementTree import fromstring

from core import cloud
from core.errors import AppError
from core.timeutil import now_utc

vLog = logging.getLogger("mydfmesh")
_reURL = re.compile(r"^s3(\+http)?://([^:/\s]+):(\S+)@([\w.-]+(?::\d+)?)/([\w.-]+)$")  # secret boleh berisi / dan +
nSECONDS = 300


class Store(NamedTuple):
    sKey: str
    sSecret: str
    sHost: str
    sBucket: str
    sScheme: str = "https"


def parse(pUrl: str) -> Store | None:
    """+http hanya untuk server percobaan di laptop."""
    m = _reURL.match((pUrl or "").strip())
    return Store(m[2], m[3], m[4], m[5], "http" if m[1] else "https") if m else None


def _region(pHost: str) -> str:
    if ".r2.cloudflarestorage." in pHost:
        return "auto"
    m = re.match(r"s3[.-]([\w-]+)\.", pHost)
    return m[1] if m and m[1] != "amazonaws" else "us-east-1"


def presign(pStore: Store, pMethod: str, pKey: str, pMore: dict | None = None) -> str:
    """pKey kosong = bucket itu sendiri (untuk melihat daftar isinya)."""
    sHost, dNow, sRegion = pStore.sHost, now_utc(), _region(pStore.sHost)
    sStamp, sDay = dNow.strftime("%Y%m%dT%H%M%SZ"), dNow.strftime("%Y%m%d")
    sScope = f"{sDay}/{sRegion}/s3/aws4_request"
    sPath = f"/{pStore.sBucket}" + (f"/{quote(pKey, safe='/')}" if pKey else "")
    vQuery = {**(pMore or {}), "X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{pStore.sKey}/{sScope}", "X-Amz-Date": sStamp,
              "X-Amz-Expires": str(nSECONDS), "X-Amz-SignedHeaders": "host"}
    sQuery = "&".join(f"{quote(s, safe='')}={quote(v, safe='')}" for s, v in sorted(vQuery.items()))
    sRequest = f"{pMethod}\n{sPath}\n{sQuery}\nhost:{sHost}\n\nhost\nUNSIGNED-PAYLOAD"
    sToSign = f"AWS4-HMAC-SHA256\n{sStamp}\n{sScope}\n{hashlib.sha256(sRequest.encode()).hexdigest()}"
    aKey = f"AWS4{pStore.sSecret}".encode()
    for sPart in (sDay, sRegion, "s3", "aws4_request"):
        aKey = hmac.new(aKey, sPart.encode(), hashlib.sha256).digest()
    return f"{pStore.sScheme}://{sHost}{sPath}?{sQuery}&X-Amz-Signature={hmac.new(aKey, sToSign.encode(), hashlib.sha256).hexdigest()}"


def _call(pStore: Store | None, pMethod: str, pKey: str, pBody: bytes | None = None, pMore: dict | None = None, pAllow: tuple = ()) -> tuple[int, bytes]:
    if not pStore:
        raise AppError(503, "STORE_KEY")
    vHeaders = {"Content-Type": "application/octet-stream"} if pBody is not None else {}
    nStatus, aReply = cloud.http(pMethod, presign(pStore, pMethod, pKey, pMore), vHeaders, pBody)
    if nStatus in (200, 204, *pAllow):
        return nStatus, aReply
    vLog.error(f"S3 | {pMethod} | {nStatus} | {aReply[:200].decode('utf-8', 'replace')}")
    raise AppError(503, "STORE_KEY" if nStatus in (401, 403) else "STORE_DOWN")


def put(pStore: Store | None, pKey: str, pBody: bytes) -> None:
    _call(pStore, "PUT", pKey, pBody)


def get(pStore: Store | None, pKey: str) -> bytes | None:
    nStatus, aBody = _call(pStore, "GET", pKey, pAllow=(404,))
    return aBody if nStatus == 200 else None


def _pages(pStore: Store | None, pMore: dict, pNext: dict[str, str], pAllow: tuple = ()):
    """pNext = {nama di jawaban: nama di permintaan berikutnya}."""
    while True:
        nStatus, aBody = _call(pStore, "GET", "", None, pMore, pAllow)
        if nStatus != 200:
            return
        vRoot = fromstring(aBody)
        for v in vRoot.iter():  # nama tanpa alamat XML-nya, karena tiap layanan berbeda
            v.tag = v.tag.rpartition("}")[2]
        yield vRoot
        if vRoot.findtext("IsTruncated") != "true":
            return
        pMore = {**pMore, **{sAsk: vRoot.findtext(sGot) for sGot, sAsk in pNext.items() if vRoot.findtext(sGot)}}


def list_keys(pStore: Store | None, pPrefix: str) -> dict[str, int]:
    """{nama: ukuran} semua isi dengan awalan ini."""
    return {v.findtext("Key"): int(v.findtext("Size") or 0)
            for vRoot in _pages(pStore, {"list-type": "2", "prefix": pPrefix}, {"NextContinuationToken": "continuation-token"}) for v in vRoot.iter("Contents")}


def _versions(pRoot: ET.Element, pPrefix: str) -> list[tuple[str, str]]:
    return [(v.findtext("Key"), v.findtext("VersionId") or "") for v in pRoot.iter() if v.tag in ("Version", "DeleteMarker") and (v.findtext("Key") or "").startswith(pPrefix)]


def delete_all(pStore: Store | None, pPrefix: str, pExact: bool = False) -> int:
    """Benar-benar terhapus. Backblaze menyimpan versi lama dari file yang dihapus biasa, jadi setiap versinya dihapus satu per satu.
    Layanan tanpa daftar versi (Cloudflare R2) dihapus biasa."""
    aVersions = [v for vRoot in _pages(pStore, {"versions": "", "prefix": pPrefix}, {"NextKeyMarker": "key-marker", "NextVersionIdMarker": "version-id-marker"}, (400, 404, 405, 501))
                 for v in _versions(vRoot, pPrefix)]
    aItems = aVersions or [(s, "") for s in list_keys(pStore, pPrefix)]
    aItems = [v for v in aItems if v[0] == pPrefix or not pExact]
    for sKey, sVersion in aItems:
        _call(pStore, "DELETE", sKey, None, {"versionId": sVersion} if sVersion else None, (404,))
    return len(aItems)


def delete(pStore: Store | None, pKey: str) -> None:
    delete_all(pStore, pKey, pExact=True)
