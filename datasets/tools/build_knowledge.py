"""Writes the sample knowledge library. Products, prices and policies are invented for testing and demonstration.
Replace them with AstroLaabh's real, approved documents before using the app for real decisions."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HEADER = ["SKU", "Product name", "Gemstone", "Weight (ratti)", "Origin", "Treatment", "Certificate", "Price (INR)", "Unit", "Availability"]
LAB = "Independent gem laboratory certificate"
PRODUCTS = [
    ["SAMPLE-YS-525", "Yellow Sapphire 5.25 ratti (Sample)", "Yellow Sapphire", "5.25", "Sri Lanka", "Natural, heated", LAB, "28500", "piece", "In stock"],
    ["SAMPLE-YS-425", "Yellow Sapphire 4.25 ratti (Sample)", "Yellow Sapphire", "4.25", "Sri Lanka", "Natural, heated", LAB, "21000", "piece", "In stock"],
    ["SAMPLE-BS-425", "Blue Sapphire 4.25 ratti (Sample)", "Blue Sapphire", "4.25", "Sri Lanka", "Natural, heated", LAB, "34000", "piece", "In stock"],
    ["SAMPLE-EM-525", "Emerald 5.25 ratti (Sample)", "Emerald", "5.25", "Zambia", "Natural, minor oil", LAB, "24000", "piece", "In stock"],
    ["SAMPLE-EM-425", "Emerald 4.25 ratti (Sample)", "Emerald", "4.25", "Zambia", "Natural, minor oil", LAB, "18000", "piece", "In stock"],
    ["SAMPLE-RB-325", "Ruby 3.25 ratti (Sample)", "Ruby", "3.25", "Mozambique", "Natural, heated", LAB, "18500", "piece", "In stock"],
    ["SAMPLE-PL-725", "Pearl 7.25 ratti (Sample)", "Pearl", "7.25", "South Sea", "Cultured", "Not included", "4200", "piece", "In stock"],
    ["SAMPLE-RC-625", "Red Coral 6.25 ratti (Sample)", "Red Coral", "6.25", "Italy", "Natural, untreated", LAB, "6800", "piece", "In stock"],
    ["SAMPLE-HS-625", "Hessonite 6.25 ratti (Sample)", "Hessonite", "6.25", "Sri Lanka", "Natural, untreated", LAB, "5400", "piece", "Limited stock"],
    ["SAMPLE-CE-525", "Cat's Eye 5.25 ratti (Sample)", "Cat's Eye", "5.25", "India", "Natural, untreated", LAB, "5900", "piece", "In stock"],
    ["SAMPLE-RD-05M", "5 Mukhi Rudraksha Mala (Sample)", "Rudraksha", "", "Nepal", "Natural", "Not included", "1100", "piece", "In stock"],
    ["SAMPLE-CON-30", "Astrology consultation, 30 minutes (Sample)", "Consultation", "", "", "", "", "999", "session", "By appointment"],
]
GUIDE_HEADER = ["Gemstone", "Planet", "Finger", "Hand", "Metal", "Day", "Time", "Minimum weight (ratti)", "Mantra", "Mantra count", "Caution"]
GUIDE = [
    ["Yellow Sapphire", "Jupiter", "Index finger", "Right hand", "Gold or panchdhatu", "Thursday", "Morning, after a bath", "3.25", "Om Brim Brihaspataye Namah", "108", "An astrologer should confirm suitability first."],
    ["Blue Sapphire", "Saturn", "Middle finger", "Right hand", "Silver or panchdhatu", "Saturday", "Evening", "3.25", "Om Sham Shanaishcharaya Namah", "108", "Only after an astrologer has studied the birth chart, and after a three-day trial."],
    ["Emerald", "Mercury", "Little finger", "Right hand", "Gold or silver", "Wednesday", "Morning, after a bath", "3.25", "Om Bum Budhaya Namah", "108", "An astrologer should confirm suitability first."],
    ["Ruby", "Sun", "Ring finger", "Right hand", "Gold or copper", "Sunday", "Morning, after a bath", "3.25", "Om Ghrini Suryaya Namah", "108", "Not usually combined with blue sapphire."],
    ["Pearl", "Moon", "Little finger", "Right hand", "Silver", "Monday", "Evening", "5.25", "Om Som Somaya Namah", "108", "An astrologer should confirm suitability first."],
    ["Red Coral", "Mars", "Ring finger", "Right hand", "Gold, silver or copper", "Tuesday", "Morning, after a bath", "5.25", "Om Bhaum Bhaumaya Namah", "108", "An astrologer should confirm suitability first."],
    ["Hessonite", "Rahu", "Middle finger", "Right hand", "Silver or panchdhatu", "Saturday", "Evening", "5.25", "Om Ram Rahave Namah", "108", "Only after an astrologer has studied the birth chart."],
    ["Cat's Eye", "Ketu", "Middle finger", "Right hand", "Silver or panchdhatu", "Tuesday", "Evening", "5.25", "Om Kem Ketave Namah", "108", "Only after an astrologer has studied the birth chart."],
]
POLICIES = """# Delivery, returns and payment (SAMPLE DATA, invented for testing)

## Delivery
Orders are delivered within 5 to 7 working days anywhere in India.
A tracking link is sent on WhatsApp when the parcel leaves the warehouse.
The delivery address can be changed until the parcel is out for delivery.

## Returns and refunds
Gemstones can be returned within 7 days of delivery if they are unworn and in their original packing.
If a parcel arrives damaged, the customer should share photos within 48 hours. AstroLaabh then arranges a free replacement or a full refund.
Consultation fees are not refundable once the session has taken place.

## Payment
Payments are accepted only through the official AstroLaabh payment link or company bank account.
Team members must never ask for payment to a personal account or personal phone number.
Prepaid orders get a discount of 5 percent.

## Certificates
Every gemstone priced above 5,000 rupees comes with a certificate from an independent gem laboratory.
The customer can check the certificate number with the laboratory.

## Reply time
Customer messages should receive a first reply within 4 working hours.
"""
CLAIMS = """# Approved claims and wording (SAMPLE DATA, invented for testing)

## What may be said
Yellow sapphire is traditionally associated with Jupiter, learning and growth.
Blue sapphire is traditionally associated with Saturn, discipline and focus. Its effects are believed to be strong, so a trial is advised.
Emerald is traditionally associated with Mercury, communication and business.
Ruby is traditionally associated with the Sun and confidence.
Pearl is traditionally associated with the Moon and calmness.
Red coral is traditionally associated with Mars, courage and energy.
Hessonite is traditionally associated with Rahu and clarity of mind.
Rudraksha is traditionally worn for prayer and peace of mind.

## What must not be said
Never guarantee or promise a result from a gemstone, ritual or remedy.
Do not claim that a gemstone, rudraksha or ritual can cure an illness, and never advise a customer to stop medical treatment.
Do not promise financial profit, loan approval, marriage or a job.
Do not use fear or false urgency to push a customer to buy.
Do not say that a gemstone has no risk or no side effects. Say that an astrologer should confirm suitability first.

## Common customer questions
Question: Is the stone natural? Answer: Tell the customer the origin and treatment written on the certificate.
Question: Can two stones be worn together? Answer: An astrologer must check the birth chart before advising a combination.
"""
ARRIVALS = [
    ["SAMPLE-OP-725", "Opal 7.25 ratti (Sample)", "Opal", "7.25", "Australia", "Natural, untreated", LAB, "9500", "piece", "In stock"],
    ["SAMPLE-WS-525", "White Sapphire 5.25 ratti (Sample)", "White Sapphire", "5.25", "Sri Lanka", "Natural, untreated", LAB, "19500", "piece", "In stock"],
]
ARRIVALS_GUIDE = ["Opal is worn on the ring finger of the right hand, set in silver, on a Friday morning.", "Opal is traditionally associated with Venus, creativity and relationships.",
                  "White sapphire is worn on the middle finger, set in silver or platinum, on a Friday morning.", "White sapphire is traditionally associated with Venus and comfort."]


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sample_catalogue.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh).writerows([HEADER, *PRODUCTS])

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    book = Workbook()
    sheet = book.active
    sheet.title = "New arrivals (sample)"
    for row in [HEADER, *ARRIVALS]:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0E3B43")
    for i, width in enumerate((18, 36, 18, 14, 14, 20, 40, 12, 9, 14), 1):
        sheet.column_dimensions[chr(64 + i)].width = width
    book.save(out / "sample_new_arrivals.xlsx")

    from docx import Document

    doc = Document()
    doc.add_heading("Gemstone wearing guide (SAMPLE DATA)", 0)
    doc.add_paragraph("Invented for testing. A senior astrologer must replace this with AstroLaabh's approved guide.")
    table = doc.add_table(rows=1, cols=len(GUIDE_HEADER))
    table.style = "Light Grid Accent 1"
    for cell, title in zip(table.rows[0].cells, GUIDE_HEADER, strict=True):
        cell.text = title
    for row in GUIDE:
        for cell, value in zip(table.add_row().cells, row, strict=True):
            cell.text = value
    doc.save(out / "sample_wearing_guide.docx")

    (out / "sample_policies.txt").write_text(POLICIES, encoding="utf-8")
    (out / "sample_approved_claims.md").write_text(CLAIMS, encoding="utf-8")

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    page = canvas.Canvas(str(out / "sample_new_arrivals_guide.pdf"), pagesize=A4, invariant=1)
    page.setTitle("New arrivals wearing guide (SAMPLE DATA)")
    page.setFont("Helvetica-Bold", 15)
    page.drawString(56, 780, "New arrivals wearing guide (SAMPLE DATA, invented)")
    page.setFont("Helvetica", 11)
    for i, line in enumerate(ARRIVALS_GUIDE):
        page.drawString(56, 745 - i * 24, line)
    page.save()


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "knowledge")
