# Membaca isi permintaan mentah (file). Dihentikan begitu melewati batas, jadi file raksasa tidak sempat memenuhi memori.
from fastapi import Request

from core.errors import AppError


def raw_body(pMax: int, pCode: str):
    async def _read(vRequest: Request) -> bytes:
        aData = bytearray()
        async for aPart in vRequest.stream():
            aData += aPart
            if len(aData) > pMax:
                raise AppError(422, pCode, n=pMax // 1024 // 1024)
        return bytes(aData)
    return _read
