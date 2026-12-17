"""Build the synthetic fuel-cell example of the catalysis domain (all values invented; scale-catal 0.8.5).

    python build_fuel_cell.py

  fuel-cell-mea.json
    One hydrogen-air PEM fuel cell from one invented paper: a membrane electrode assembly whose cathode carries a Pt/C
    catalyst specimen (HAS_PART) and Nafion ionomer (HAS_COMPONENT, a mass ratio to the carbon), an anode and a cathode
    (USES_ELECTRODE role anode and cathode), their thickness and porosity, the membrane's thickness, the cell's active
    area and cell count, and a galvanic test (cell_operation galvanic) with the conditions a fuel cell is defined by:
    the relative humidity, the stoichiometry and the back pressure of each side, one value per stream, and a feed to
    each electrode (FED_WITH electrode_side). Its results are points read from its polarization and power curves, each
    told apart from the others of its variable by where it lies on the curve (at): the cell voltage at two current
    densities, the peak power density, the high-frequency resistance (an area-specific resistance) at one current
    density, and the mass activity (a current density per Pt mass, A/mgPt) at 0.9 V.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis-examples"))
from build_examples import Doc, V, write_canonical  # noqa: E402


def fuel_cell() -> dict:
    d = Doc("ex:fc", "A hydrogen-air PEM fuel cell: electrode roles, cell conditions and points on its curves "
                     "(synthetic)")
    d.source("pem", "A Pt/C cathode for a hydrogen-air PEM fuel cell")
    meth = [d.ev("Experimental, MEA fabrication")]
    h2 = d.species("h2", "H2", {"H": 2}, "hydrogen")
    o2 = d.species("o2", "O2", {"O": 2}, "oxygen")
    n2 = d.species("n2", "N2", {"N": 2}, "nitrogen")
    water = d.species("water", "H2O", {"H": 2, "O": 1}, "water")
    pt = d.material("pt", "platinum", formula="Pt", material_family="metal", evidence=meth)
    carbon = d.material("carbon", "carbon black", material_family="carbon", evidence=meth)
    nafion = d.material("nafion", "Nafion ionomer", material_family="organic", evidence=meth)

    cat = d.node("catalyst/pt-c", "Catalyst", "Pt/C, 40 wt%", catalyst_family="metal", nominal_formula="Pt",
                 evidence=meth)
    d.link("HAS_COMPONENT", cat, pt, role="active_phase", evidence=meth,
           fraction=V(40, "wt%", basis="mass of the catalyst"))
    d.link("HAS_COMPONENT", cat, carbon, role="support", evidence=meth)
    ptc = d.sample("pt-c", "Pt/C, commercial batch", label="CatalystSample", sample_kind="powder")
    d.link("HAS_FORMULATION", ptc, cat)

    cathode = d.node("electrode/cathode", "Electrode", "Pt/C cathode on a gas-diffusion layer", sample_kind="electrode",
                     substrate="carbon paper gas-diffusion layer with a microporous layer",
                     geometric_area=V(5.0, "cm2"),
                     catalyst_loading=V(0.20, "mgPt/cm2", basis="Pt"),
                     thickness=V(8.0, "µm", definition="catalyst layer, from a cross-section SEM"),
                     porosity=V(55, "%", definition="catalyst layer, from its thickness, loading and densities"),
                     evidence=meth)
    d.link("HAS_PART", cathode, ptc, role="catalyst layer", evidence=meth)
    d.link("HAS_COMPONENT", cathode, nafion, role="binder", evidence=meth, relative_to=carbon,
           ratio=[V(0.8, "1", basis="mass", definition="ionomer to carbon (I/C)")])
    anode = d.node("electrode/anode", "Electrode", "Pt/C anode on a gas-diffusion layer", sample_kind="electrode",
                   substrate="carbon paper gas-diffusion layer", catalyst_loading=V(0.10, "mgPt/cm2", basis="Pt"),
                   evidence=meth)
    d.link("HAS_PART", anode, ptc, role="catalyst layer", evidence=meth)
    membrane = d.node("electrolyte/membrane", "Electrolyte", "Nafion 211 membrane",
                      thickness=V(25, "µm", definition="dry"), evidence=meth)
    d.link("HAS_COMPONENT", membrane, nafion, role="other", role_detail="proton-conducting membrane", evidence=meth)
    cell = d.node("instrument/cell", "ElectrochemicalCell", "Single cell with serpentine flow fields",
                  instrument_kind="electrochemical_cell", cell_kind="membrane_electrode_assembly",
                  separator="Nafion 211", active_area=V(5.0, "cm2"), cell_count=1,
                  settings={"flow_field": {"status": "present", "text_value": "single serpentine"}}, evidence=meth)

    h2_feed = d.node("feed/h2", "Feed", "Hydrogen, humidified", evidence=meth)
    d.link("HAS_COMPONENT", h2_feed, h2, role="reactant", evidence=meth)
    air = d.node("feed/air", "Feed", "Air, humidified", evidence=meth)
    d.link("HAS_COMPONENT", air, o2, role="reactant", fraction=V(21, "vol%"), evidence=meth)
    d.link("HAS_COMPONENT", air, n2, role="diluent", fraction=V(79, "vol%"), evidence=meth)

    rxn = d.node("reaction/h2-o2", "Reaction", "H2 + 0.5 O2 -> H2O", equation="H2 + 0.5 O2 -> H2O",
                 balance_status="balanced", direction="forward")
    for sp, coef, role in ((h2, 1, "reactant"), (o2, 0.5, "reactant"), (water, 1, "product")):
        d.link("HAS_PARTICIPANT", rxn, sp, coefficient=coef, role=role)

    j = d.variable("j", "current density", "current_density", "A/cm2", "cell current over the active area")
    ucell = d.variable("u-cell", "cell voltage", "electric_potential", "V", "voltage between anode and cathode")
    p = d.variable("p", "power density", "power_density", "W/cm2", "cell power over the active area")
    hfr = d.variable("hfr", "high-frequency resistance", "area_specific_resistance", "mΩ cm2",
                     "the real-axis intercept of the impedance at high frequency, times the active area")
    ui = d.variable("u-ir-free", "iR-free cell voltage", "electric_potential", "V", "cell voltage corrected for the HFR")
    ma = d.variable("ma", "mass activity", "current_density", "A/mgPt",
                    "the current at 0.9 V iR-free in H2/O2 per Pt mass of the cathode")
    pol = {"id": "pol", "source": d.paper, "locator": "Figure 3a", "kind": "figure"}
    tab = {"id": "tab", "source": d.paper, "locator": "Table 2", "kind": "table"}
    at_j = lambda x: [{"variable": j, "value": x, "unit": "A/cm2", "qualifier": "approximate"}]  # noqa: E731
    test = d.node("test/h2-air", "CatalyticTest", "H2/air polarization at 80 °C and 100 % RH", test_kind="activity",
                  experiment_kind="physical", driving_forces=["electro"], cell_operation="galvanic",
                  control_mode="galvanostatic", temperature=V(353, "K"),
                  relative_humidity=[V(100, "%", stream="anode inlet"), V(100, "%", stream="cathode inlet")],
                  stoichiometric_ratio=[V(1.5, "1", target=h2, stream="anode"), V(2.0, "1", target=o2, stream="cathode")],
                  back_pressure=[V(150, "kPa", stream="anode outlet", definition="absolute"),
                                 V(150, "kPa", stream="cathode outlet", definition="absolute")],
                  current_normalization="geometric_area",
                  result_values=[
                      V(0.80, "V", id="u_at_0_2", variable=ucell, at=at_j(0.2), qualifier="approximate",
                        evidence_ids=["pol"]),
                      V(0.66, "V", id="u_at_1_0", variable=ucell, at=at_j(1.0), qualifier="approximate",
                        evidence_ids=["pol"]),
                      V(0.92, "W/cm2", id="peak_power", variable=p, definition="peak (maximum) power density",
                        at=at_j(1.6), evidence_ids=["tab"]),
                      V(45, "mΩ cm2", id="hfr_at_1_0", variable=hfr, at=at_j(1.0), evidence_ids=["tab"]),
                      V(0.45, "A/mgPt", id="mass_activity", variable=ma, basis="Pt mass of the cathode",
                        at=[{"variable": ui, "value": 0.9, "unit": "V"}], evidence_ids=["tab"])],
                  evidence=[pol, tab])
    d.link("USES_CATALYST", test, ptc, state="as_prepared")
    d.link("USES_ELECTRODE", test, anode, role="anode")
    d.link("USES_ELECTRODE", test, cathode, role="cathode")
    d.link("IN_ELECTROLYTE", test, membrane)
    d.link("IN_CELL", test, cell)
    d.link("FED_WITH", test, h2_feed, electrode_side="anode")
    d.link("FED_WITH", test, air, electrode_side="cathode")
    d.link("OF_REACTION", test, rxn)
    return d.finish()


if __name__ == "__main__":
    write_canonical(HERE / "fuel-cell-mea.json", fuel_cell())
    print("wrote fuel-cell-mea.json")
