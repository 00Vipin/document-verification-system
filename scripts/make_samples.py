"""Generate the fictional sample documents: python scripts/make_samples.py"""
import io
from pathlib import Path

from docx import Document
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "sample_documents"


def make_pdf(lines: list) -> bytes:
    """Write a minimal one-page PDF containing the given ASCII lines."""
    def escape(text):
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    body = "BT /F1 12 Tf 72 760 Td 18 TL " + " ".join(f"({escape(t)}) Tj T*" for t in lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(body)} >>\nstream\n{body}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, content in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n{content}\nendobj\n".encode("ascii"))
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    out.writelines(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def make_docx(lines: list) -> bytes:
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_image(lines: list, fmt: str) -> bytes:
    image = Image.new("RGB", (900, 120 + 60 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=32)
    for index, line in enumerate(lines):
        draw.text((60, 60 + 60 * index), line, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def main() -> None:
    OUT.mkdir(exist_ok=True)
    samples = {
        "invoice_valid.pdf": make_pdf(["INVOICE (sample data)", "Invoice Number: INV-001",
                                       "Date: 2026-11-01", "Amount: 4500", "Total payable: 4500"]),
        "invoice_missing_fields.pdf": make_pdf(["INVOICE (sample data)", "Invoice Number: INV-002",
                                                "Amount:", "Total: pending"]),
        "resume_valid.docx": make_docx(["Name: Sample Candidate", "Email: sample@example.com",
                                        "Phone: 0000000000", "Education: B.Sc (fictional)",
                                        "Skills: Python, SQL"]),
        "certificate.png": make_image(["CERTIFICATE OF COMPLETION", "Name: Sample Student",
                                       "Date: 2026-10-15"], "PNG"),
        "application_form.jpg": make_image(["APPLICATION FORM", "Name: Sample Person",
                                            "Date of Birth: 01-01-2000",
                                            "Address: 1 Example Street"], "JPEG"),
        "empty_document.docx": make_docx([]),
        "corrupted_file.pdf": b"%PDF-1.4\nthis file is deliberately broken",
    }
    for name, content in samples.items():
        (OUT / name).write_bytes(content)
        print("wrote", name)


if __name__ == "__main__":
    main()
