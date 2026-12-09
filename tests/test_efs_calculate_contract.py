"""Contract tests for POST /efs/calculate and POST /efs/report.

Legacy requests send only the fields the handler uses today: boundary
distance, width, height, and suppression. That response is pinned to the
body main returns for the same JSON.

A non-empty ``regions`` list is unprotected rectangles on that elevation
(the pieces upload-canvas already names start / end / base / top). The
enclosing rectangle is their bounding box, and the unprotected area is the
union of the pieces. Elevation width and height are not the rectangle when
regions are present. The Word report uses that same geometry.
"""

import json
from io import BytesIO

import docx
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)

# Captured from POST /efs/calculate on main before regions were read.
# Elevation 1 is a 20 m × 9 m rectangle at 5 m, commercial, no suppression.
# Elevation 2 is inside 1 m, so the handler blanks the BRE columns.
LEGACY_BODY = (
    '{"elevations":[{"elevation_number":1,"boundary_distance":"5.0",'
    '"er_height":"9.0","er_width":"20.0","bre_height":"9","bre_width":"21",'
    '"bre_percentage":"22.5%","allowable_area":"42.5","actual_area":"180.0",'
    '"actual_protected_area":"137.5","actual_percentage":"76.0%"},'
    '{"elevation_number":2,"boundary_distance":"<1","er_height":"-",'
    '"er_width":"-","bre_height":"-","bre_width":"-","bre_percentage":"0%",'
    '"allowable_area":"-","actual_area":"-","actual_protected_area":"-",'
    '"actual_percentage":"-"}]}'
)

LEGACY_REQUEST = {
    "is_commercial": True,
    "elevations": [
        {
            "boundary_distance": 5,
            "width": 20,
            "height": 9,
            "has_suppression": False,
        },
        {
            "boundary_distance": 0.5,
            "width": 12,
            "height": 6,
            "has_suppression": True,
        },
    ],
}


def test_post_efs_calculate_legacy_width_height_is_byte_identical():
    response = client.post("/efs/calculate", json=LEGACY_REQUEST)
    assert response.status_code == 200
    assert response.content == LEGACY_BODY.encode()
    assert response.json() == json.loads(LEGACY_BODY)


def test_post_efs_calculate_flat_position_keys_match_legacy():
    """upload-canvas currently posts start/end/base/top on each row.

    Those keys are not a regions list. One row is still one width/height
    rectangle, and the position keys must not change the body.
    """
    response = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 20,
                    "height": 9,
                    "has_suppression": False,
                    "start": 10,
                    "end": 30,
                    "base": 0,
                    "top": 9,
                }
            ],
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "elevations": [json.loads(LEGACY_BODY)["elevations"][0]]
    }


def test_post_efs_calculate_regions_use_unprotected_pieces():
    """Two pieces inside a 20 m × 9 m box, with a 1 m protected band between them.

    The elevation's own width/height are the 30 m × 20 m facade. BRE 135 must
    use the pieces: enclosing rectangle 20 m × 9 m, unprotected area 160 m²,
    not the facade and not the solid 180 m² box.
    A second elevation without regions stays on the legacy <1 m branch.
    """
    response = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 30,
                    "height": 20,
                    "has_suppression": False,
                    "regions": [
                        {"start": 0, "end": 20, "base": 0, "top": 6, "width": 20, "height": 6},
                        {"start": 0, "end": 20, "base": 7, "top": 9, "width": 20, "height": 2},
                    ],
                },
                {
                    "boundary_distance": 0.5,
                    "width": 12,
                    "height": 6,
                    "has_suppression": True,
                },
            ],
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "elevations": [
            {
                "elevation_number": 1,
                "boundary_distance": "5.0",
                "er_height": "9.0",
                "er_width": "20.0",
                "bre_height": "9",
                "bre_width": "21",
                "bre_percentage": "22.5%",
                "allowable_area": "42.5",
                "actual_area": "160.0",
                "actual_protected_area": "117.5",
                "actual_percentage": "73.0%",
            },
            json.loads(LEGACY_BODY)["elevations"][1],
        ]
    }


def test_post_efs_calculate_single_region_spanning_width_height_matches_legacy():
    """One piece that fills the width/height rectangle is the legacy rectangle."""
    legacy = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 20,
                    "height": 9,
                    "has_suppression": False,
                }
            ],
        },
    )
    regions = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 20,
                    "height": 9,
                    "has_suppression": False,
                    "regions": [
                        {"start": 0, "end": 20, "base": 0, "top": 9},
                    ],
                }
            ],
        },
    )
    assert legacy.status_code == 200
    assert regions.status_code == 200
    assert regions.json() == legacy.json()
    assert regions.content == legacy.content


def test_post_efs_calculate_overlapping_regions_count_the_union():
    response = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 20,
                    "height": 9,
                    "has_suppression": False,
                    "regions": [
                        {"start": 0, "end": 20, "base": 0, "top": 6},
                        {"start": 0, "end": 20, "base": 4, "top": 9},
                    ],
                }
            ],
        },
    )
    # Union is the full 20 × 9 box (180 m²), not 20×6 + 20×5 = 220 m².
    assert response.status_code == 200
    assert response.json()["elevations"][0]["actual_area"] == "180.0"
    assert response.json()["elevations"][0]["actual_percentage"] == "76.0%"


def test_post_efs_calculate_empty_regions_matches_legacy():
    response = client.post("/efs/calculate", json={
        "is_commercial": True,
        "elevations": [
            {
                "boundary_distance": 5,
                "width": 20,
                "height": 9,
                "has_suppression": False,
                "regions": [],
            }
        ],
    })
    legacy = json.loads(LEGACY_BODY)["elevations"][0]
    assert response.status_code == 200
    assert response.json() == {"elevations": [legacy]}


# Visible Word output for LEGACY_REQUEST before regions were applied to
# /efs/report. python-docx bytes are stable for this builder, but the pin is
# the text a reader sees.
LEGACY_REPORT_PARAGRAPHS = [
    "External Fire Spread Assessment",
    "Building type: Commercial",
    "Results",
    "Commentary",
    (
        "The results of the external fire spread assessment show that elevation 1 "
        "should be designed to achieve 76.0% fire resistance to prevent external "
        "fire spread across the site boundary. Specifically, this elevation should "
        "be designed to achieve a fire resistance period of 60 minutes integrity "
        "and 15 minutes insulation. The remainder of these elevations are not "
        "required to be designed to achieve fire resistance."
    ),
    (
        "Given that the distance to the relevant boundary on elevation 2 is less "
        "than 1m, the whole elevation should be designed to achieve a fire "
        "resistance period of 60 minutes integrity and 60 minutes insulation. It "
        "is permitted to have some small areas of the elevation which do not meet "
        "this requirement as long as their size and spacing is as per Diagram "
        "13.5 of AD-B (extracted below)."
    ),
]
LEGACY_REPORT_ROWS = [
    [
        "Elevation", "Boundary\nDist (m)", "ER Width\n(m)", "ER Height\n(m)",
        "BRE Width\n(m)", "BRE Height\n(m)", "BRE %\nUnprotected",
        "Allowable\nArea (m²)", "Actual\nArea (m²)",
        "Actual Allowable\nArea (m²)", "Actual %\nUnprotected",
    ],
    ["1", "5.0", "20.0", "9.0", "21", "9", "22.5%", "42.5", "180.0", "137.5", "76.0%"],
    ["2", "<1", "-", "-", "-", "-", "0%", "-", "-", "-", "-"],
]

REGIONS_REQUEST = {
    "is_commercial": True,
    "elevations": [
        {
            "boundary_distance": 5,
            "width": 30,
            "height": 20,
            "has_suppression": False,
            "regions": [
                {"start": 0, "end": 20, "base": 0, "top": 6, "width": 20, "height": 6},
                {"start": 0, "end": 20, "base": 7, "top": 9, "width": 20, "height": 2},
            ],
        }
    ],
}


def _report_visible(content: bytes):
    document = docx.Document(BytesIO(content))
    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    rows = [
        [cell.text for cell in row.cells]
        for table in document.tables
        for row in table.rows
    ]
    return paragraphs, rows


def test_post_efs_report_without_regions_matches_current_output():
    response = client.post("/efs/report", json=LEGACY_REQUEST)
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="EFS_Report.docx"'
    paragraphs, rows = _report_visible(response.content)
    assert paragraphs == LEGACY_REPORT_PARAGRAPHS
    assert rows == LEGACY_REPORT_ROWS

    empty = client.post("/efs/report", json={
        "is_commercial": True,
        "elevations": [
            {
                "boundary_distance": 5,
                "width": 20,
                "height": 9,
                "has_suppression": False,
                "regions": [],
            }
        ],
    })
    single = client.post("/efs/report", json={
        "is_commercial": True,
        "elevations": [
            {
                "boundary_distance": 5,
                "width": 20,
                "height": 9,
                "has_suppression": False,
            }
        ],
    })
    assert empty.status_code == 200
    assert _report_visible(empty.content) == _report_visible(single.content)


def test_post_efs_report_regions_match_calculate():
    """The Word table uses the same enclosing rectangle, unprotected area,
    percentage, and boundary distance as POST /efs/calculate.
    """
    calculated = client.post("/efs/calculate", json=REGIONS_REQUEST)
    report = client.post("/efs/report", json=REGIONS_REQUEST)
    assert calculated.status_code == 200
    assert report.status_code == 200
    elevation = calculated.json()["elevations"][0]
    paragraphs, rows = _report_visible(report.content)
    assert len(rows) == 2
    data = rows[1]
    assert data[1] == elevation["boundary_distance"]
    assert data[2] == elevation["er_width"]
    assert data[3] == elevation["er_height"]
    assert data[6] == elevation["bre_percentage"]
    assert data[8] == elevation["actual_area"]
    assert data[10] == elevation["actual_percentage"]
    assert elevation["actual_percentage"] in paragraphs[4]


def test_post_efs_calculate_rejects_non_positive_region():
    response = client.post(
        "/efs/calculate",
        json={
            "is_commercial": True,
            "elevations": [
                {
                    "boundary_distance": 5,
                    "width": 20,
                    "height": 9,
                    "has_suppression": False,
                    "regions": [
                        {"start": 5, "end": 5, "base": 0, "top": 3},
                    ],
                }
            ],
        },
    )
    assert response.status_code == 422
