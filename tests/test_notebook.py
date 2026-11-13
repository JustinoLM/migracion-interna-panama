"""Tests del notebook guardado (notebooks/analysis.ipynb): no ejecutan el notebook, lo leen."""
import nbformat

from src.queries import ROOT

NOTEBOOK = ROOT / "notebooks" / "analysis.ipynb"


def load():
    return nbformat.read(NOTEBOOK, as_version=4)


def test_notebook_has_no_error_outputs():
    """Las celdas se guardaron ejecutadas y ninguna terminó en error."""
    errors = [o for c in load().cells if c.cell_type == "code"
              for o in c.get("outputs", []) if o.get("output_type") == "error"]
    assert errors == []


def test_each_question_has_a_chart():
    cells = load().cells
    charts = [c for c in cells if c.cell_type == "code"
              for o in c.get("outputs", []) if "image/png" in o.get("data", {})]
    assert len(charts) >= 4  # al menos uno por pregunta (spec §9)


def test_finding_cells_are_empty():
    """Los hallazgos son de Justin (spec §3 y §9): la celda solo trae el encabezado."""
    findings = [c.source.strip() for c in load().cells
                if c.cell_type == "markdown" and c.source.strip().startswith("### Hallazgo (Justin)")]
    assert len(findings) == 4
    assert all(text == "### Hallazgo (Justin)" for text in findings)
