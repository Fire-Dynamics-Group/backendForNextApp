import base64
from io import BytesIO

import docx

from models.efs_models import EfsBr187ElevationIn, EfsBr187ReportRequest
from services.efs_br187_report import (
    append_external_fire_spread_section,
    generate_efs_br187_report,
)

# Valid 1x1 PNG bytes
PNG_1X1_B64 = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_generate_efs_br187_report_builds_house_styled_docx():
    req = EfsBr187ReportRequest(
        project_name="Northampton Gateway Plot 6",
        fire_resistance="60/15 minutes",
        overview_image_b64=PNG_1X1_B64,
        elevations=[
            EfsBr187ElevationIn(
                label="North-West",
                narrative="With the assumptions stated above, the north-west elevation can be left 100% unprotected.",
                has_protection=False,
                image_b64=PNG_1X1_B64,
            ),
            EfsBr187ElevationIn(
                label="South-East Elevation",
                narrative="The south-east elevation requires protection on bays 2 to 5.",
                assumption="Office compartment assessed at warehouse radiation intensity.",
                has_protection=True,
                image_b64=PNG_1X1_B64,
            ),
        ],
    )

    buf = generate_efs_br187_report(req)
    doc = docx.Document(buf)

    texts = [p.text for p in doc.paragraphs if p.text.strip()]
    assert "External Fire Spread" in texts
    assert "Space Separation - Overview" in texts
    assert "North-West Elevation" in texts
    # Does not duplicate "Elevation" when label already ends with it
    assert "South-East Elevation" in texts
    assert "South-East Elevation Elevation" not in texts
    assert "Office compartment assessed at warehouse radiation intensity." in texts

    captions = [p.text for p in doc.paragraphs if p.style.name == "Caption"]
    assert captions[0] == "Figure 1: Radiation Intensity Calculation as Described in BR 187"
    assert captions[1] == "Figure 2: View Factor Calculation as Described in BR 187"
    assert captions[2] == "Figure 3: Site Plan with Notional Boundary Lines"
    assert "Requires Protection (Blue)" not in captions[3]
    assert captions[3].startswith("Figure 4: Diagram of the North-West Elevation")
    assert "Requires Protection (Blue)" in captions[4]
    assert captions[4].startswith("Figure 5: Diagram of the South-East Elevation")

    assert len(doc.inline_shapes) == 6


def test_append_external_fire_spread_section_supports_figure_start_for_full_report():
    doc = docx.Document()
    req = EfsBr187ReportRequest(
        overview_image_b64=PNG_1X1_B64,
        elevations=[
            EfsBr187ElevationIn(label="North", narrative="100% unprotected.", image_b64=PNG_1X1_B64),
        ],
        figure_start=4,
    )
    next_fig = append_external_fire_spread_section(doc, req)
    assert next_fig == 8
    captions = [p.text for p in doc.paragraphs if p.text.startswith("Figure ")]
    assert captions[0].startswith("Figure 4: Radiation Intensity")
    assert captions[1].startswith("Figure 5: View Factor")
    assert captions[2].startswith("Figure 6: Site Plan")
    assert captions[3].startswith("Figure 7: Diagram of the North")
