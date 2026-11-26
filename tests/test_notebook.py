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


def test_finding_cells_are_written():
    """Los hallazgos son de Justin (spec §3 y §9). En la Fase 4 las celdas estaban vacías;
    en la Fase 6 él las escribió: debe haber una por pregunta y cada una con al menos un punto."""
    findings = [c.source.strip() for c in load().cells
                if c.cell_type == "markdown" and c.source.strip().startswith("### Hallazgos")]
    assert len(findings) == 4
    assert all("\n- " in text for text in findings)
