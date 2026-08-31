"""
acord_filler/main.py

Fills an ACORD 125 PDF template with randomly generated but realistic US data.
Uses:
  - faker   → random names, addresses, companies, phone numbers
  - pypdf   → reads and writes PDF form fields
"""

from __future__ import annotations

import argparse
import io
import random
import sys
import warnings
from datetime import date
from pathlib import Path

# Suppress pypdf's noisy Helvetica font warning (cosmetic only)
warnings.filterwarnings("ignore", message="Font dictionary.*not found")

from faker import Faker
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

fake = Faker("en_US")
Faker.seed()  # fully random each run


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def random_fein() -> str:
    """Return a plausible FEIN in XX-XXXXXXX format (not a real tax ID)."""
    part1 = random.randint(10, 99)
    part2 = random.randint(1_000_000, 9_999_999)
    return f"{part1}-{part2}"


def fake_agency() -> dict:
    base = fake.company().split(",")[0].split(" LLC")[0].split(" Inc")[0]
    suffix = random.choice(["Insurance", "Risk Advisors", "Insurance Group", "Insurance Services"])
    name = f"{base} {suffix}"
    street = fake.street_address()
    city = fake.city()
    state = fake.state_abbr()
    zipcode = fake.zipcode()
    address = f"{street}\n{city}, {state} {zipcode}"
    return {"name": name, "address": address}


def fake_us_address(state: str | None = None) -> dict:
    st = (state or fake.state_abbr(include_territories=False)).upper()
    return {
        "street": fake.street_address(),
        "city": fake.city(),
        "state": st,
        "zip": fake.zipcode_in_state(st),  # zip actually matches the state
    }


def fake_mailing_address(state: str | None = None) -> str:
    a = fake_us_address(state)
    return f"{a['street']}, {a['city']}, {a['state']} {a['zip']}"


# ---------------------------------------------------------------------------
# PDF form filling
# ---------------------------------------------------------------------------

FONT = "Helvetica"
FONT_SIZE = 8
LINE_HEIGHT = 9


def fill_pdf(template_path: Path, output_path: Path, data: dict[str, str]) -> None:
    """
    Flatten values into the PDF: draw each value as real page text at its
    form field's rectangle, then drop the AcroForm.

    This makes the output renderer-independent — any viewer, text extractor,
    or downstream ingestion system sees the values as ordinary page content,
    rather than relying on the viewer to regenerate form-field appearances.
    """
    reader = PdfReader(str(template_path))
    writer = PdfWriter()

    for page in reader.pages:
        mb = page.mediabox
        pw, ph = float(mb.width), float(mb.height)

        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(pw, ph))
        c.setFont(FONT, FONT_SIZE)

        if "/Annots" in page:
            for annot_ref in page["/Annots"]:
                annot = annot_ref.get_object()
                field_name = str(annot.get("/T", ""))
                if field_name in data and "/Rect" in annot:
                    x0, y0, x1, y1 = [float(v) for v in annot["/Rect"]]
                    x = min(x0, x1) + 2
                    lines = data[field_name].split("\n")
                    if len(lines) == 1:
                        # vertically center single-line values in the field box
                        y = min(y0, y1) + (abs(y1 - y0) - FONT_SIZE) / 2 + 1
                        c.drawString(x, y, lines[0])
                    else:
                        # stack multi-line values from the top of the box
                        y = max(y0, y1) - LINE_HEIGHT
                        for line in lines:
                            c.drawString(x, y, line)
                            y -= LINE_HEIGHT

        c.save()
        buf.seek(0)
        overlay = PdfReader(buf).pages[0]
        page.merge_page(overlay)
        writer.add_page(page)

    # Remove the interactive form so no empty widgets remain
    root = writer._root_object
    if "/AcroForm" in root:
        del root["/AcroForm"]

    with open(output_path, "wb") as f:
        writer.write(f)


# ---------------------------------------------------------------------------
# Data generation
# ---------------------------------------------------------------------------

def build_data(state: str | None = None) -> tuple:
    agency = fake_agency()
    today = date.today().strftime("%m/%d/%Y")

    applicant_name = fake.company()
    applicant_address = fake_mailing_address(state)
    fein = random_fein()

    num_locations = random.randint(1, 4)
    locations = [fake_us_address(state) for _ in range(num_locations)]

    fields: dict[str, str] = {
        # Agency — name + full address packed into one field (no separate address field in this form)
        "ACORD_AgencyName": f"{agency['name']}\n{agency['address']}",

        # Dates
        "ACORD_CurrentDate": today,
        "ACORD_Transaction_Date": today,

        # Primary insured / applicant
        "ACORD_Policy_Insured1_Name": applicant_name,
        "ACORD_Policy_Insured1_MailingAddress": applicant_address,
        "ACORD_Policy_Insured1_FEINSSN": fein,
    }

    for i, loc in enumerate(locations, start=1):
        prefix = f"ACORD_Location{i}_"
        fields[f"{prefix}LocationNumber"] = str(i)
        fields[f"{prefix}BuildingNumber"] = "1"
        fields[f"{prefix}Street"] = loc["street"]
        fields[f"{prefix}City"] = loc["city"]
        fields[f"{prefix}State"] = loc["state"]
        fields[f"{prefix}ZIP"] = loc["zip"]

    return fields, num_locations, agency, applicant_name, fein, locations


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fill an ACORD 125 PDF template with random US data."
    )
    parser.add_argument(
        "template",
        nargs="?",
        default="acord-template.pdf",
        help="Path to the blank ACORD PDF template (default: acord-template.pdf)",
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output file path (default: acord-filled-<date>.pdf)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible output",
    )
    parser.add_argument(
        "--state",
        default=None,
        help="Two-letter state code (e.g. CA, TX) — all addresses will be in this state",
    )
    args = parser.parse_args()

    if args.seed is not None:
        Faker.seed(args.seed)
        random.seed(args.seed)

    template = Path(args.template)
    if not template.exists():
        print(f"ERROR: template not found: {template}", file=sys.stderr)
        sys.exit(1)

    from datetime import datetime
    output_name = args.output or f"acord-filled-{datetime.now().strftime('%Y%m%d-%H%M%S')}.pdf"
    output = Path(output_name)

    print("Generating random data...")
    fields, num_locations, agency, applicant, fein, locations = build_data(args.state)

    print(f"  Agency    : {agency['name']}")
    print(f"             {agency['address']}")
    print(f"  Applicant : {applicant}")
    print(f"  FEIN      : {fein}")
    print(f"  Locations : {num_locations}")
    for i, loc in enumerate(locations, 1):
        print(f"    [{i}] {loc['street']}, {loc['city']}, {loc['state']} {loc['zip']}")

    print(f"\nFilling PDF: {template} → {output}")
    fill_pdf(template, output, fields)
    print(f"Done! Saved to: {output.resolve()}")


if __name__ == "__main__":
    main()
