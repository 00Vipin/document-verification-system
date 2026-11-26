"""QR codes that link to a document's page. Login and ownership checks still apply."""
import io

import qrcode


def make_png(url: str) -> bytes:
    buffer = io.BytesIO()
    qrcode.make(url, box_size=6, border=4).save(buffer)
    return buffer.getvalue()
