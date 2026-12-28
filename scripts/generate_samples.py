"""Generate 14 realistic synthetic medical and insurance documents for testing.

Usage:
    python scripts/generate_samples.py

All names, IDs, addresses, phone numbers, and clinical records are 100% fictional.
"""

from __future__ import annotations

import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = PROJECT_ROOT / "sample_documents"


def _write_digital_pdf(output_path: Path, title: str, subtitle: str, lines: list[str]) -> None:
    """Create a clean, digitally generated text PDF using ReportLab."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=LETTER)
    width, height = LETTER

    # Header bar
    c.setFillColorRGB(0.06, 0.30, 0.51)
    c.rect(0, height - 88, width, 88, fill=1, stroke=0)

    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 19)
    c.drawString(48, height - 46, title)
    c.setFont("Helvetica", 10.5)
    c.drawString(48, height - 67, subtitle)

    # Body text
    c.setFillColorRGB(0.08, 0.12, 0.18)
    y = height - 130
    for line in lines:
        if not line:
            y -= 12
            continue
        if line.startswith("## "):
            y -= 6
            c.setFont("Helvetica-Bold", 12)
            c.setFillColorRGB(0.06, 0.30, 0.51)
            c.drawString(48, y, line[3:])
            c.setStrokeColorRGB(0.75, 0.82, 0.89)
            c.line(48, y - 4, width - 48, y - 4)
            c.setFillColorRGB(0.08, 0.12, 0.18)
            y -= 22
        else:
            c.setFont("Helvetica", 11)
            c.drawString(48, y, line)
            y -= 19

        if y < 72:
            c.showPage()
            y = height - 60

    # Synthetic disclaimer footer
    c.setFillColorRGB(0.45, 0.50, 0.56)
    c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(48, 36, "SYNTHETIC TEST DATA ONLY — Fictional patient and clinical details for portfolio demonstration.")
    c.save()


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _render_scanned_image(title: str, lines: list[str], seed: int = 42) -> Image.Image:
    """Create a realistic scanned-style page image with light paper noise and subtle skew."""
    rng = random.Random(seed)
    width, height = 1650, 2100
    img = Image.new("RGB", (width, height), color=(248, 247, 243))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(44, bold=True)
    body_font = _load_font(30, bold=False)
    header_font = _load_font(32, bold=True)

    # Header rectangle
    draw.rectangle([(80, 90), (width - 80, 210)], fill=(230, 236, 242), outline=(90, 105, 120), width=2)
    draw.text((115, 125), title, fill=(20, 40, 65), font=title_font)

    y = 275
    for line in lines:
        if not line:
            y += 28
            continue
        if line.startswith("## "):
            draw.text((110, y), line[3:], fill=(25, 55, 90), font=header_font)
            y += 52
            draw.line([(110, y - 6), (width - 110, y - 6)], fill=(150, 160, 170), width=2)
        else:
            draw.text((110, y), line, fill=(28, 28, 32), font=body_font)
            y += 54

    draw.text(
        (110, height - 110),
        "SYNTHETIC SCANNED SAMPLE — Fictional record generated for OCR testing.",
        fill=(100, 105, 110),
        font=_load_font(22, bold=False),
    )

    # Light realistic scan speckles
    for _ in range(900):
        px = rng.randint(0, width - 1)
        py = rng.randint(0, height - 1)
        shade = rng.randint(200, 235)
        img.putpixel((px, py), (shade, shade, shade))

    rotated = img.rotate(rng.uniform(-0.8, 0.8), resample=Image.Resampling.BICUBIC, fillcolor=(245, 244, 240))
    return rotated.filter(ImageFilter.GaussianBlur(radius=0.3))


def _write_scanned_png(output_path: Path, title: str, lines: list[str], seed: int) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = _render_scanned_image(title, lines, seed=seed)
    img.save(output_path, format="PNG")


def _write_scanned_pdf(output_path: Path, title: str, lines: list[str], seed: int) -> None:
    """Embed a scanned-style image into a PDF with NO embedded text layer."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = _render_scanned_image(title, lines, seed=seed)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    c = canvas.Canvas(str(output_path), pagesize=LETTER)
    width, height = LETTER
    c.drawImage(ImageReader(buf), 0, 0, width=width, height=height)
    c.save()


def generate_all() -> list[Path]:
    """Generate all 14 synthetic medical and insurance test documents."""
    created: list[Path] = []

    # 1. Patient Information — Complete digital PDF
    p1 = SAMPLE_DIR / "patient_information" / "patient_sheet_complete.pdf"
    _write_digital_pdf(
        p1,
        "PATIENT INFORMATION SHEET",
        "Oakridge Community Clinic (Synthetic)",
        [
            "## Patient Demographics",
            "Patient Name: Elena Martinez",
            "Patient ID: PAT-2041",
            "Date of Birth: 1989-07-14",
            "Gender: Female",
            "Phone Number: (555) 234-8910",
            "Address: 742 Evergreen Terrace, Suite 4B, Springfield, IL 62704",
            "",
            "## Registration Notes",
            "Emergency Contact: Carlos Martinez (555) 234-8911",
        ],
    )
    created.append(p1)

    # 2. Patient Information — Missing required Date of Birth
    p2 = SAMPLE_DIR / "patient_information" / "patient_sheet_missing_dob.pdf"
    _write_digital_pdf(
        p2,
        "PATIENT INFORMATION SHEET",
        "Harborview Family Health (Synthetic)",
        [
            "## Patient Demographics",
            "Patient Name: Marcus Holloway",
            "Patient ID: PAT-3092",
            "Gender: Male",
            "Phone Number: 555-801-4422",
            "Address: 18 Maplewood Drive, Portland, OR 97205",
        ],
    )
    created.append(p2)

    # 3. Patient Information — Scanned-style PNG image
    p3 = SAMPLE_DIR / "patient_information" / "patient_sheet_scanned.png"
    _write_scanned_png(
        p3,
        "PATIENT INFORMATION SHEET",
        [
            "## Patient Demographics",
            "Patient Name: Priya Nair",
            "Patient ID: PAT-4410",
            "Date of Birth: 1994-11-03",
            "Gender: Female",
            "Phone Number: (555) 619-7731",
            "Address: 509 Cedar Avenue, Austin, TX 78701",
        ],
        seed=101,
    )
    created.append(p3)

    # 4. Medical Encounter — Complete digital PDF
    e1 = SAMPLE_DIR / "encounter_reports" / "encounter_complete.pdf"
    _write_digital_pdf(
        e1,
        "MEDICAL ENCOUNTER REPORT",
        "Northside Internal Medicine (Synthetic)",
        [
            "## Visit Information",
            "Patient Name: Elena Martinez",
            "Encounter ID: ENC-8841",
            "Provider Name: Dr. Samuel Brooks",
            "Encounter Date: 2026-09-18",
            "",
            "## Clinical Assessment",
            "Chief Complaint: Persistent dry cough and mild fatigue for 10 days",
            "Diagnosis: Acute viral bronchitis",
            "Treatment Plan: Rest, oral hydration, honey-lemon lozenges, and follow-up in",
            "7 days if fever develops or symptoms worsen.",
            "Clinical Notes: Lungs clear to auscultation bilaterally. Oxygen saturation 99%.",
        ],
    )
    created.append(e1)

    # 5. Medical Encounter — Inconsistent date format + pipe inline layout
    e2 = SAMPLE_DIR / "encounter_reports" / "encounter_inconsistent_date.pdf"
    _write_digital_pdf(
        e2,
        "CLINICAL ENCOUNTER SUMMARY",
        "Riverside Urgent Care (Synthetic)",
        [
            "## Visit Details",
            "Patient Name: David Kim | Encounter ID: ENC-9015",
            "Attending Physician: Dr. Hannah Patel",
            "Visit Date: October 15, 2026",
            "Reason for Visit: Sprained right ankle after jogging",
            "Diagnosis: Grade I lateral ankle sprain",
            "Plan: RICE protocol, elastic bandage wrap, ibuprofen 400 mg as needed.",
            "Notes: No focal bony tenderness; X-ray not indicated.",
        ],
    )
    created.append(e2)

    # 6. Medical Encounter — Missing required Diagnosis
    e3 = SAMPLE_DIR / "encounter_reports" / "encounter_missing_diagnosis.pdf"
    _write_digital_pdf(
        e3,
        "MEDICAL ENCOUNTER REPORT",
        "Summit Health Partners (Synthetic)",
        [
            "## Encounter Details",
            "Patient Name: Jordan Avery",
            "Encounter ID: ENC-7720",
            "Provider Name: Dr. Evelyn Ross",
            "Encounter Date: 2026-08-22",
            "Chief Complaint: Intermittent tension headaches",
            "Clinical Notes: Pending follow-up neurology review.",
        ],
    )
    created.append(e3)

    # 7. Medical Encounter — Scanned image-only PDF (no text layer)
    e4 = SAMPLE_DIR / "encounter_reports" / "encounter_scanned.pdf"
    _write_scanned_pdf(
        e4,
        "MEDICAL ENCOUNTER REPORT",
        [
            "## Office Visit Summary",
            "Patient Name: Lucas Bennett",
            "Encounter ID: ENC-6633",
            "Provider Name: Dr. Claire Donovan",
            "Encounter Date: 2026-07-09",
            "Chief Complaint: Seasonal allergic rhinitis",
            "Diagnosis: Allergic rhinitis",
            "Treatment Plan: Daily intranasal corticosteroid spray.",
        ],
        seed=202,
    )
    created.append(e4)

    # 8. Laboratory Report — Complete digital PDF
    l1 = SAMPLE_DIR / "laboratory_reports" / "lab_hemoglobin_complete.pdf"
    _write_digital_pdf(
        l1,
        "LABORATORY REPORT",
        "ClearPath Diagnostics (Synthetic)",
        [
            "## Specimen & Test Summary",
            "Patient Name: John Smith",
            "Lab ID: LAB-5501",
            "Test Name: Hemoglobin",
            "Test Result: 13.5",
            "Unit: g/dL",
            "Reference Range: 12.0-16.0",
            "Test Date: 2026-10-15",
        ],
    )
    created.append(l1)

    # 9. Laboratory Report — Combined value + unit formatting
    l2 = SAMPLE_DIR / "laboratory_reports" / "lab_glucose_combined_unit.pdf"
    _write_digital_pdf(
        l2,
        "DIAGNOSTIC LABORATORY REPORT",
        "BioCore Clinical Labs (Synthetic)",
        [
            "## Chemistry Panel",
            "Patient Name: Sofia Alvarez",
            "Specimen ID: LAB-5592",
            "Analyte: Fasting Glucose",
            "Test Result: 108 mg/dL",
            "Ref. Range: 70-99",
            "Collection Date: 2026-10-20",
        ],
    )
    created.append(l2)

    # 10. Laboratory Report — Invalid date and non-numeric test result
    l3 = SAMPLE_DIR / "laboratory_reports" / "lab_invalid_date_and_result.pdf"
    _write_digital_pdf(
        l3,
        "LABORATORY REPORT",
        "MetroLab Testing Center (Synthetic)",
        [
            "## Pending Result Record",
            "Patient Name: Owen Harper",
            "Lab ID: LAB-6104",
            "Test Name: Thyroid Stimulating Hormone",
            "Test Result: PENDING",
            "Unit: mIU/L",
            "Reference Range: 0.4-4.0",
            "Test Date: 2026-13-45",
        ],
    )
    created.append(l3)

    # 11. Laboratory Report — Scanned-style PNG image
    l4 = SAMPLE_DIR / "laboratory_reports" / "lab_scanned_cholesterol.png"
    _write_scanned_png(
        l4,
        "LABORATORY REPORT",
        [
            "## Lipid Panel",
            "Patient Name: Nora Lindqvist",
            "Lab ID: LAB-7012",
            "Test Name: Total Cholesterol",
            "Test Result: 184",
            "Unit: mg/dL",
            "Reference Range: 125-200",
            "Test Date: 2026-09-30",
        ],
        seed=303,
    )
    created.append(l4)

    # 12. Insurance Document — Complete digital PDF with currency amount
    i1 = SAMPLE_DIR / "insurance_documents" / "insurance_claim_complete.pdf"
    _write_digital_pdf(
        i1,
        "INSURANCE CLAIM DOCUMENT",
        "BlueHorizon Health Plan (Synthetic)",
        [
            "## Explanation of Benefits",
            "Insurance Provider: BlueHorizon Health Plan",
            "Member ID: MEM-994102",
            "Policy Number: POL-2026-8841",
            "Claim Number: CLM-440219",
            "Patient Name: Elena Martinez",
            "Coverage Details: PPO Gold — 80% outpatient diagnostic coverage",
            "Claim Amount: $1,245.50",
            "Service Date: 2026-09-18",
        ],
    )
    created.append(i1)

    # 13. Insurance Document — Missing required Member ID
    i2 = SAMPLE_DIR / "insurance_documents" / "insurance_missing_member_id.pdf"
    _write_digital_pdf(
        i2,
        "INSURANCE DOCUMENT",
        "CrestLine Medical Assurance (Synthetic)",
        [
            "## Claim Summary",
            "Insurance Provider: CrestLine Medical Assurance",
            "Policy Number: POL-778201",
            "Claim Number: CLM-300912",
            "Patient Name: Marcus Holloway",
            "Coverage Details: Silver HMO — standard clinic visit",
            "Claim Amount: $310.00",
            "Service Date: 2026-10-02",
        ],
    )
    created.append(i2)

    # 14. Insurance Document — Ambiguous/inconsistent formatting, missing optional claim number
    i3 = SAMPLE_DIR / "insurance_documents" / "insurance_ambiguous_formatting.pdf"
    _write_digital_pdf(
        i3,
        "EXPLANATION OF BENEFITS",
        "Pinnacle Care Payer (Synthetic)",
        [
            "## Benefit Record",
            "Payer Name: Pinnacle Care Payer",
            "Subscriber ID: SUB-88210",
            "Plan Number: PLN-55910",
            "Insured Name: David Kim",
            "Benefit Summary: Outpatient physical therapy (12 visits/year)",
            "Billed Amount: $640.75",
            "DOS: 10/15/2026",
        ],
    )
    created.append(i3)

    return created


if __name__ == "__main__":
    files = generate_all()
    print(f"Generated {len(files)} synthetic sample documents:")
    for path in files:
        print(f"  - {path.relative_to(PROJECT_ROOT)}")
