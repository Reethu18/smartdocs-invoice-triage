from __future__ import annotations

import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont


OUT_DIR = Path("sample_invoices")


def write_text_pdf(path: Path, lines: list[str]) -> None:
    """Write a clean, selectable-text single-page PDF using standard Helvetica."""
    escaped_ops = ["BT", "/F1 11 Tf", "50 760 Td", "16 TL"]
    for idx, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            escaped_ops.append("/F1 15 Tf")
            escaped_ops.append(f"({safe}) Tj")
            escaped_ops.append("T*")
            escaped_ops.append("/F1 11 Tf")
        else:
            escaped_ops.append(f"({safe}) Tj")
            escaped_ops.append("T*")
    escaped_ops.append("ET")
    stream_data = "\n".join(escaped_ops).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("ascii")
        + stream_data
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf_bytes = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf_bytes))
        pdf_bytes.extend(obj)

    xref_pos = len(pdf_bytes)
    pdf_bytes.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf_bytes.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_bytes.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf_bytes.extend(
        (
            f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    path.write_bytes(bytes(pdf_bytes))


def make_messy_scan(path: Path) -> None:
    """Create a skewed, noisy, low-contrast scan image of an invoice."""
    img = Image.new("RGB", (900, 1150), (235, 232, 224))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    lines = [
        "GREENFIELD GROUNDS & LANDSCAPING LTD",
        "14 Meadow Lane, Council District",
        "",
        "INVOICE NO: GF-2026-883",
        "INVOICE DATE: 2026-12-03",
        "DUE DATE: 2027-01-02",
        "PO NUMBER: [illegible smudge]",
        "",
        "LINE ITEMS:",
        "1. Park verge mowing (Nov)      Qty: 5    Unit: 150.00    Total: 750.00",
        "2. Winter leaf clearance        Qty: 2    Unit: 250.00    Total: 500.00",
        "",
        "SUBTOTAL: GBP 1,250.00",
        "VAT (20%): GBP 250.00",
        "TOTAL DUE: GBP 1,500.00",
    ]
    y = 90
    for line in lines:
        draw.text((80, y), line, fill=(75, 75, 72), font=font)
        y += 42

    # Add smudge over PO line
    draw.rectangle([190, 338, 360, 358], fill=(170, 168, 160))

    # Slight rotation + blur + grain to simulate a poor office scan
    rotated = img.rotate(-2.3, expand=False, fillcolor=(225, 222, 215))
    blurred = rotated.filter(ImageFilter.GaussianBlur(radius=0.7))

    px = blurred.load()
    rng = random.Random(42)
    for x in range(blurred.width):
        for y_px in range(blurred.height):
            if rng.random() < 0.04:
                r, g, b = px[x, y_px]
                delta = rng.randint(-18, 18)
                px[x, y_px] = (
                    max(0, min(255, r + delta)),
                    max(0, min(255, g + delta)),
                    max(0, min(255, b + delta)),
                )

    blurred.save(path, "PNG")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Clean invoice
    write_text_pdf(
        OUT_DIR / "01_clean_apex_it.pdf",
        [
            "SUPPLIER INVOICE",
            "Vendor: Apex IT Services Ltd",
            "Invoice Number: INV-2026-0412",
            "PO Number: PO-99210",
            "Invoice Date: 2026-12-01",
            "Due Date: 2026-12-31",
            "--------------------------------------------------",
            "Line Items:",
            "- Cloud backup & archive | Qty: 10 | Unit: 150.00 | Total: 1500.00",
            "- Helpdesk support hours | Qty: 5 | Unit: 100.00 | Total: 500.00",
            "--------------------------------------------------",
            "Subtotal: £2,000.00",
            "VAT (20%): £400.00",
            "Grand Total: £2,400.00",
        ],
    )

    # 2. Math error invoice (Subtotal 1000 + VAT 200 = 1200, but Grand Total says 1350)
    write_text_pdf(
        OUT_DIR / "02_math_error_metro_cleaning.pdf",
        [
            "SUPPLIER INVOICE",
            "Vendor: Metro Facilities & Cleaning Co",
            "Invoice Number: MFC-8841",
            "PO Number: PO-99104",
            "Invoice Date: 2026-12-02",
            "Due Date: 2027-01-01",
            "--------------------------------------------------",
            "Line Items:",
            "- Town Hall deep clean | Qty: 4 | Unit: 200.00 | Total: 800.00",
            "- Window & facade wash | Qty: 1 | Unit: 200.00 | Total: 200.00",
            "--------------------------------------------------",
            "Subtotal: £1,000.00",
            "VAT (20%): £200.00",
            "Grand Total: £1,350.00",
        ],
    )

    # 3. Exact duplicate of 01_clean_apex_it.pdf (re-submitted with different filename)
    write_text_pdf(
        OUT_DIR / "03_duplicate_exact_apex_it.pdf",
        [
            "SUPPLIER INVOICE (RE-SUBMITTED)",
            "Vendor: Apex IT Services Ltd",
            "Invoice Number: INV-2026-0412",
            "PO Number: PO-99210",
            "Invoice Date: 2026-12-01",
            "Due Date: 2026-12-31",
            "--------------------------------------------------",
            "Line Items:",
            "- Cloud backup & archive | Qty: 10 | Unit: 150.00 | Total: 1500.00",
            "- Helpdesk support hours | Qty: 5 | Unit: 100.00 | Total: 500.00",
            "--------------------------------------------------",
            "Subtotal: £2,000.00",
            "VAT (20%): £400.00",
            "Grand Total: £2,400.00",
        ],
    )

    # 4. Near-duplicate with typo in invoice number (INV-2026-0412A)
    write_text_pdf(
        OUT_DIR / "04_near_duplicate_typo_apex_it.pdf",
        [
            "SUPPLIER INVOICE",
            "Vendor: Apex IT Services Ltd",
            "Invoice Number: INV-2026-0412A",
            "PO Number: PO-99210",
            "Invoice Date: 2026-12-01",
            "Due Date: 2026-12-31",
            "--------------------------------------------------",
            "Line Items:",
            "- Cloud backup & archive | Qty: 10 | Unit: 150.00 | Total: 1500.00",
            "- Helpdesk support hours | Qty: 5 | Unit: 100.00 | Total: 500.00",
            "--------------------------------------------------",
            "Subtotal: £2,000.00",
            "VAT (20%): £400.00",
            "Grand Total: £2,400.00",
        ],
    )

    # 5. Messy skewed scan PNG
    make_messy_scan(OUT_DIR / "05_messy_scan_greenfield_landscaping.png")

    # 6. Missing invoice number & inverted due date
    write_text_pdf(
        OUT_DIR / "06_missing_fields_rapid_couriers.pdf",
        [
            "SUPPLIER INVOICE",
            "Vendor: Rapid Civic Couriers",
            "Invoice Date: 2026-12-08",
            "Due Date: 2026-11-30",
            "--------------------------------------------------",
            "Line Items:",
            "- Urgent legal document delivery | Qty: 3 | Unit: 45.00 | Total: 135.00",
            "--------------------------------------------------",
            "Subtotal: £135.00",
            "VAT (20%): £27.00",
            "Grand Total: £162.00",
        ],
    )

    print(f"Generated {len(list(OUT_DIR.iterdir()))} sample invoices in {OUT_DIR}/")


if __name__ == "__main__":
    main()
