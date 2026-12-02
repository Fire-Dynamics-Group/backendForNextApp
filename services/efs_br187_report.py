"""Composable DOCX section builder for BR 187 External Fire Spread reports.

Uses the Fire Dynamics Group house template (``templates/structural_fire_report_template.docx``)
styles (``Numbered Heading``, ``Numbered Sub-Heading``, ``Numbered Text``, ``Image / Figure``,
``Caption``) so the External Fire Spread section can be generated standalone today and
embedded directly into a full Fire Strategy / Structural Fire report later.
"""

from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
from typing import Optional

from docx import Document
from docx.shared import Inches

from models.efs_models import EfsBr187ReportRequest

TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent / "templates" / "structural_fire_report_template.docx"
)
ASSETS_DIR = Path(__file__).resolve().parent.parent / "templates" / "assets" / "efs"

DEFAULT_OVERVIEW_INTRO = (
    "The external fire spread design has been carried out using the radiation intensity "
    "method described in BR 187. An assessment has been carried out for each elevation "
    "to determine the external fire resistance requirements necessary to limit thermal "
    "radiation at the relevant / notional boundary to 12.6 kW/m²."
)

DEFAULT_COMPARTMENT_NOTE = (
    "It is assumed within guidance and fire design that a fire will occur in only one "
    "compartment at a time. Where a portion of the external wall is required to achieve "
    "fire resistance, it should achieve at least {fire_resistance} fire resistance."
)


def _decode_b64_image(b64_str: Optional[str]) -> Optional[bytes]:
    if not b64_str or not isinstance(b64_str, str):
        return None
    if "base64," in b64_str:
        b64_str = b64_str.split("base64,", 1)[1]
    try:
        raw = base64.b64decode(b64_str)
        return raw if len(raw) >= 8 else None
    except Exception:
        return None


def _add_styled_paragraph(doc: Document, text: str, style_name: str):
    p = doc.add_paragraph()
    try:
        p.style = style_name
    except KeyError:
        pass
    if text:
        p.add_run(text)
    return p


def _add_figure(doc: Document, image_bytes: bytes, caption_text: str, width_inches: float = 6.2) -> None:
    p_img = doc.add_paragraph()
    try:
        p_img.style = "Image / Figure"
    except KeyError:
        pass
    run = p_img.add_run()
    run.add_picture(BytesIO(image_bytes), width=Inches(width_inches))
    _add_styled_paragraph(doc, caption_text, "Caption")


def _clear_body_preserving_sections(doc: Document) -> None:
    """Remove all body paragraphs and tables from the template while keeping sectPr, headers, footers, and styles."""
    body = doc._body._element
    for child in list(body):
        if not child.tag.endswith("}sectPr"):
            body.remove(child)


def append_external_fire_spread_section(
    doc: Document,
    data: EfsBr187ReportRequest,
    figure_start: Optional[int] = None,
) -> int:
    """Append the External Fire Spread section to ``doc`` and return the next figure number."""
    fig_num = figure_start if figure_start is not None else (data.figure_start or 1)
    fire_res = (data.fire_resistance or "60/15 minutes").strip()

    _add_styled_paragraph(doc, "External Fire Spread", "Numbered Heading")
    _add_styled_paragraph(doc, "Space Separation - Overview", "Numbered Sub-Heading")

    rad_img_path = ASSETS_DIR / "br187_radiation_intensity.png"
    vf_diag_path = ASSETS_DIR / "br187_view_factor_diagram.png"
    vf_eq_path = ASSETS_DIR / "br187_view_factor_equation.png"
    has_rad = rad_img_path.exists()
    has_vf = vf_diag_path.exists() and vf_eq_path.exists()

    intro = (data.overview_text or "").strip() or DEFAULT_OVERVIEW_INTRO
    if not (data.overview_text or "").strip() and has_rad and has_vf:
        intro = (
            f"{intro} The equations to calculate the radiation intensity and the view factor "
            f"are shown in Figure {fig_num} and Figure {fig_num + 1}."
        )
    _add_styled_paragraph(doc, intro, "Numbered Text")

    if has_rad:
        _add_figure(
            doc,
            rad_img_path.read_bytes(),
            f"Figure {fig_num}: Radiation Intensity Calculation as Described in BR 187",
            width_inches=4.2,
        )
        fig_num += 1

    if has_vf:
        p_diag = doc.add_paragraph()
        try:
            p_diag.style = "Image / Figure"
        except KeyError:
            pass
        p_diag.add_run().add_picture(BytesIO(vf_diag_path.read_bytes()), width=Inches(4.2))
        _add_figure(
            doc,
            vf_eq_path.read_bytes(),
            f"Figure {fig_num}: View Factor Calculation as Described in BR 187",
            width_inches=3.4,
        )
        fig_num += 1

    _add_styled_paragraph(
        doc,
        DEFAULT_COMPARTMENT_NOTE.format(fire_resistance=fire_res),
        "Numbered Text",
    )

    overview_bytes = _decode_b64_image(data.overview_image_b64)
    if overview_bytes:
        _add_styled_paragraph(
            doc,
            f"The site plan showing the elevations and notional boundary is provided in Figure {fig_num}.",
            "Numbered Text",
        )
        _add_figure(
            doc,
            overview_bytes,
            f"Figure {fig_num}: Site Plan with Notional Boundary Lines",
        )
        fig_num += 1

    for elev in data.elevations:
        raw_label = (elev.label or "Elevation").strip()
        heading = raw_label if raw_label.lower().endswith("elevation") else f"{raw_label} Elevation"
        _add_styled_paragraph(doc, heading, "Numbered Sub-Heading")

        if (elev.assumption or "").strip():
            _add_styled_paragraph(doc, elev.assumption.strip(), "Numbered Text")

        narrative = (elev.narrative or "").strip()
        if narrative:
            _add_styled_paragraph(doc, narrative, "Numbered Text")

        elev_bytes = _decode_b64_image(elev.image_b64)
        if elev_bytes:
            if elev.has_protection:
                caption = (
                    f"Figure {fig_num}: Diagram of the {heading} Showing the Notional Boundary (Orange), "
                    "the Required Part of the Elevation Which Requires Protection (Blue), "
                    "and the Distance Required to Prevent External Fire Spread (Dashed Green)"
                )
            else:
                caption = (
                    f"Figure {fig_num}: Diagram of the {heading} Showing the Notional Boundary (Orange) "
                    "and the Distance Required to Prevent External Fire Spread (Dashed Green)"
                )
            _add_figure(doc, elev_bytes, caption)
            fig_num += 1

    return fig_num


def generate_efs_br187_report(data: EfsBr187ReportRequest) -> BytesIO:
    """Generate a standalone house-styled Word document containing the External Fire Spread section."""
    doc = Document(str(TEMPLATE_PATH)) if TEMPLATE_PATH.exists() else Document()
    if TEMPLATE_PATH.exists():
        _clear_body_preserving_sections(doc)

    append_external_fire_spread_section(doc, data)

    out = BytesIO()
    doc.save(out)
    out.seek(0)
    return out
