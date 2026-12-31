# Tiruan S3 di memori untuk tes, yang menyimpan versi lama seperti Backblaze
import urllib.parse
from xml.sax.saxutils import escape


class FakeS3:
    """Hapus tanpa versionId hanya menambah penanda, seperti Backblaze. bVersions=False: seperti Cloudflare R2."""

    def __init__(self, pVersions=True):
        self.aItems, self.bVersions, self.nVersion, self.nStatus = [], pVersions, 0, 0

    def live(self):
        vOut = {}
        for sKey, _, aBody in self.aItems:
            vOut[sKey] = aBody
        return {s: a for s, a in vOut.items() if a is not None}

    def http(self, pMethod, pUrl, pHeaders, pBody=None):
        if self.nStatus:
            return self.nStatus, b""
        vUrl = urllib.parse.urlsplit(pUrl)
        vAsk = dict(urllib.parse.parse_qsl(vUrl.query, keep_blank_values=True))
        assert vUrl.netloc == "s3.us-east-005.backblazeb2.com" and vAsk["X-Amz-Credential"].startswith("005kunci/") and "K005" not in pUrl
        sKey = urllib.parse.unquote(vUrl.path).removeprefix("/rampio-uji").lstrip("/")
        if pMethod == "PUT":
            self.nVersion += 1
            self.aItems.append((sKey, f"v{self.nVersion}", pBody))
            return 200, b""
        if pMethod == "DELETE":
            if "versionId" in vAsk:
                self.aItems = [v for v in self.aItems if (v[0], v[1]) != (sKey, vAsk["versionId"])]
            elif self.bVersions:
                self.nVersion += 1
                self.aItems.append((sKey, f"v{self.nVersion}", None))
            else:
                self.aItems = [v for v in self.aItems if v[0] != sKey]
            return 204, b""
        if sKey:
            return (200, self.live()[sKey]) if sKey in self.live() else (404, b"")
        if "versions" in vAsk:
            if not self.bVersions:
                return 501, b""
            aRows = [v for v in self.aItems if v[0].startswith(vAsk["prefix"])]
            sBody = "".join(f"<{s}><Key>{escape(k)}</Key><VersionId>{i}</VersionId></{s}>" for k, i, a in aRows for s in ["DeleteMarker" if a is None else "Version"])
            return 200, f'<ListVersionsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated>{sBody}</ListVersionsResult>'.encode()
        aKeys = sorted(s for s in self.live() if s.startswith(vAsk["prefix"]))  # dua per halaman, supaya halaman berikutnya ikut diuji
        iFrom = int(vAsk.get("continuation-token", 0))
        sBody = "".join(f"<Contents><Key>{escape(s)}</Key><Size>{len(self.live()[s])}</Size></Contents>" for s in aKeys[iFrom:iFrom + 2])
        bMore = iFrom + 2 < len(aKeys)
        sNext = f"<NextContinuationToken>{iFrom + 2}</NextContinuationToken>" if bMore else ""
        return 200, f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>{str(bMore).lower()}</IsTruncated>{sBody}{sNext}</ListBucketResult>'.encode()
