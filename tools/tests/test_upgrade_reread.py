"""The automated re-reading of an upgraded curation (skills/upgrade-curation/scripts/reread.py): the checks code makes
on each value a model proposes, which hold without a model or an endpoint."""

import importlib.util
import subprocess
import sys

from conftest import REPO

SCRIPT = REPO / "skills/upgrade-curation/scripts/reread.py"
_spec = importlib.util.spec_from_file_location("reread", SCRIPT)
reread = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reread)

DIMLESS = "list[value] [quantity fraction [dimensionless]] - The share of each reactant fed that the current consumes"


def test_a_dimensionless_property_refuses_a_unit_that_is_not_a_fraction():
    assert reread.unit_refusal(DIMLESS, "reactant_utilization", "stoic", "36 stoic at 0.2 A/cm2")
    assert reread.unit_refusal(DIMLESS, "reactant_utilization", "mol/s", "")
    for unit in ("%", "1", "", "fraction", "dimensionless"):
        assert reread.unit_refusal(DIMLESS, "reactant_utilization", unit, "a utilization of 70 %") is None


def test_a_stoichiometric_ratio_is_never_a_utilization():
    why = reread.unit_refusal("", "reactant_utilization", "%", "H2/O2 stoic of 50/50")
    assert why and "stoichiometric" in why
    assert reread.unit_refusal("", "stoichiometric_ratio", "1", "H2/O2 stoic of 1.5/2") is None


def test_a_p_prefixed_unit_goes_to_the_page_image():
    why = reread.unit_refusal("", "result_values", "pF/cm2", "about 20 pF /cm 2 as predicted")
    assert why and "prefix p" in why and "page-image" in why
    for unit in ("uF/cm2", "µF/cm2", "ppm", "psi", "Pa"):
        assert reread.unit_refusal("", "result_values", unit, "") is None


def test_an_answer_is_read_from_a_fenced_or_bare_json_object():
    assert reread.parse_json('```json\n{"ops": []}\n```') == {"ops": []}
    assert reread.parse_json('Here: {"ops": [{"op": "set_kind"}]} done') == {"ops": [{"op": "set_kind"}]}


def test_a_locator_gives_its_page():
    assert reread.page_of("p. 5, Table 2") == "5"
    assert reread.page_of("pp. S3, Fig. S2") == "S3"
    assert reread.page_of("Figure 3") is None


def test_a_locator_in_journal_page_numbers_goes_to_the_page_that_prints_its_table():
    pages = {"1": "Title and abstract", "7": "text\nTable 1. Faradaic efficiencies\nrow", "8": "Table 2. Cells"}
    assert reread.page_of("p. 2931, Table 1, row 1", pages) == "7"
    assert reread.page_of("p. 2932, Table 2", pages) == "8"
    assert reread.page_of("[page 7]", pages) == "7"
    assert reread.page_of("p. 2931", pages) == "2931"


def test_the_script_needs_an_endpoint_and_both_models():
    r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert r.returncode == 0
    for opt in ("--api-base-url", "--model", "--checker", "--api-key-name", "--reuse-ops"):
        assert opt in r.stdout
    r = subprocess.run([sys.executable, str(SCRIPT), "x", "--upgraded", "u.json", "--report", "r.json"],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "--api-base-url" in r.stderr


def test_a_split_exponent_is_joined():
    assert reread.flat_text("a Tafel slope of 72 mV\ndec− 1 here") == "a Tafel slope of 72 mV dec−1 here"


def test_a_number_at_one_end_of_a_printed_range_becomes_the_range():
    assert reread.as_range({"value": 5, "unit": "um"}, "a carbon top layer of 5–7 um") == \
        {"unit": "um", "lower": 5.0, "upper": 7.0}
    assert reread.as_range({"value": 6, "unit": "um"}, "a layer of 5–7 um") == {"value": 6, "unit": "um"}
    assert reread.as_range({"lower": 5, "upper": 7}, "5-7 um") == {"lower": 5, "upper": 7}


def test_value_hits_list_numbers_whose_unit_fits_an_added_kind_and_the_graph_lacks():
    dims = {"cm-1": "wavenumber", "mV dec-1": "slope", "mV": "potential"}
    read_unit = lambda u: dims.get(u.replace("−", "-"))  # noqa: E731
    wanted = {"wavenumber": {"kind wavenumber"}, "slope": {"kind tafel_slope"}}
    pages = {"3": "Bands at 1540 cm−1 and 2050 cm−1; Tafel slope 72 mV dec− 1 at −0.9 V; onset 300 mV.",
             "4": "Contact angle of 140 ° on the GDE."}
    hits = reread.number_unit_hits(pages, read_unit, wanted, held={(2050.0, ("u", "cm-1"))},
                                   tokens={"°": {"kind contact_angle"}})
    got = {(h["page"], tuple(h["nums"]), h["unit"]) for h in hits}
    assert ("3", (1540.0,), "cm−1") in got and ("3", (72.0,), "mV dec−1") in got and ("4", (140.0,), "°") in got
    assert not any(h["nums"] == [2050.0] or h["nums"] == [300.0] for h in hits)


def test_a_value_counts_as_held_only_in_the_same_unit():
    assert reread.unit_key("mV dec−1") == reread.unit_key("mV/dec") == "mvdec-1"
    assert reread.unit_key("kHz") != reread.unit_key("Hz")
    read_unit = lambda u: "frequency" if u.lower().endswith("hz") else None  # noqa: E731
    hits = reread.number_unit_hits({"4": "EIS from 1 kHz to 0.1 Hz."}, read_unit, {"frequency": {"kind frequency"}},
                                   held={(1.0, ("u", "hz"))})
    assert [(h["nums"], h["unit"]) for h in hits] == [([1.0], "kHz"), ([0.1], "Hz")]


def test_page_text_drops_soft_hyphens_and_reads_an_en_dash_exponent_as_a_minus():
    assert reread.flat_text("peaks at 2920 cm–1 and 0.045 Ω \u00adcm−2") == "peaks at 2920 cm−1 and 0.045 Ω cm−2"
    assert reread.flat_text("60–80 % CO2") == "60–80 % CO2"


def test_numbers_listed_before_one_unit_are_hits_of_that_unit():
    read_unit = lambda u: {"cm−1": "wavenumber", "nm": "length"}.get(u)  # noqa: E731
    wanted = {"wavenumber": {"wavenumber"}, "length": {"pore_size"}}
    pages = {"3": "sharp peaks at 690, 1023, 1183, 1462, and 2920 cm–1. Bands at 1016 and 1350 cm−1 here.",
             "4": "as shown (Figure 3, 50 nm)"}
    hits = reread.number_unit_hits(pages, read_unit, wanted, held=set())
    got = [(h["page"], h["nums"]) for h in hits]
    assert ("3", [690.0, 1023.0, 1183.0, 1462.0, 2920.0]) in got and ("3", [1016.0, 1350.0]) in got
    assert ("4", [50.0]) in got                                  # a figure's number is not listed with the value


def test_a_number_with_an_uncertainty_pairs_with_the_unit_and_an_english_word_ends_a_unit():
    read_unit = lambda u: {"cm−1": "wavenumber", "%": None, "% at": "pressure"}.get(u)  # noqa: E731
    pages = {"7": "the G band (1580 ± 2 cm− 1 ) and an FE of 95.6 % at 4 V"}
    hits = reread.number_unit_hits(pages, read_unit, {"wavenumber": {"wavenumber"}, "pressure": {"back_pressure"}},
                                   held=set())
    assert [(h["nums"], h["unit"]) for h in hits] == [([1580.0], "cm−1")]


def test_a_value_held_on_another_page_does_not_hide_a_hit():
    read_unit = lambda u: "length" if u in ("µm", "um") else None  # noqa: E731
    pages = {"2": "a 50 µm carbon layer", "7": "the membrane is thin (50 µm)"}
    hits = reread.number_unit_hits(pages, read_unit, {"length": {"thickness"}}, held={(50.0, ("u", "um"), "2")})
    assert [h["page"] for h in hits] == ["7"]


def test_a_number_glued_to_a_word_is_no_end_of_a_range():
    assert reread.as_range({"value": 1270, "unit": "cm-1"}, "the *CO2−-1270 cm−1 band") == {"value": 1270, "unit": "cm-1"}
