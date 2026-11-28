"""Visible signatures (images placed on pages) and digital signatures with a .p12/.pfx certificate."""
import os

from .common import UserError, out_file, temp_path
from .stamp import apply_items


def sign(p, progress):
    f = p["files"][0]
    items = p.get("items") or []
    cert = p.get("cert")
    if not items and not cert:
        raise UserError("err_nothing_to_apply")
    out = out_file(p, f["path"], "signed")
    src = f["path"]
    tmp = None
    if items:
        tmp = temp_path(".pdf")
        apply_items(src, f.get("password"), items, tmp)
        src = tmp
        progress(0.5)
    try:
        if cert:
            digital_sign(src, out, cert, p.get("cert_password") or "", p.get("reason"), p.get("location"),
                         p.get("signer_name"), password=None if tmp else f.get("password"))
        else:
            import shutil
            shutil.move(src, out)
            tmp = None
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
    progress(1)
    return {"files": [out]}


def digital_sign(src, out, cert_path, cert_password, reason=None, location=None, name=None, password=None):
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers

    if not os.path.exists(cert_path):
        raise UserError("err_missing", name=os.path.basename(cert_path))
    try:
        signer = signers.SimpleSigner.load_pkcs12(pfx_file=cert_path, passphrase=cert_password.encode("utf-8"))
    except Exception:
        signer = None
    if signer is None:
        raise UserError("err_cert")
    meta = signers.PdfSignatureMetadata(field_name="Signature_%d" % (os.getpid() % 100000),
                                        reason=reason or None, location=location or None, name=name or None)
    try:
        with open(src, "rb") as inf:
            w = IncrementalPdfFileWriter(inf, strict=False)
            if password and w.prev.encrypted:
                w.encrypt(password)
            with open(out, "wb") as outf:
                signers.sign_pdf(w, meta, signer=signer, output=outf)
    except UserError:
        raise
    except Exception as e:
        if os.path.exists(out):
            os.remove(out)
        msg = str(e).lower()
        if "gost" in msg or "unsupported" in msg or "algorithm" in msg:
            raise UserError("err_cert_algo")
        raise UserError("err_sign", detail=str(e)[:200])
