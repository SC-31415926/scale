"""Build the synthetic fuel-cell durability example of the catalysis domain (all values invented; scale-catal 0.8.6).

    python build_fuel_cell_durability.py

  fuel-cell-durability.json
    One hydrogen-air PEM single cell from one invented paper, run through a potential-cycling accelerated stress test.
    It uses what 0.8.6 adds:
    - the cell's clamping pressure (ElectrochemicalCell clamping_pressure);
    - the test's reactant utilization per side (Experiment reactant_utilization), next to no stoichiometric ratio;
    - results of the new kinds:
      - the operating time and the cycle count of the test (time, count);
      - the gas velocity in the cathode channel (velocity) and the channel's width (length);
      - the catalyst layer's proton resistivity (electric_resistivity);
      - the frequency of the impedance point it is read at (frequency, in at);
      - the hydrogen-underpotential-deposition charge per area and per Pt mass (electric_charge, in mC/cm2 and C/gPt);
      - the double-layer capacitance (capacitance, mF/cm2);
    - an XRD characterization of the catalyst specimen with a diffraction angle (diffraction_angle, °), and the
      specimen's mass and the ink's volume (mass, volume).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis-examples"))
from build_examples import Doc, V, write_canonical  # noqa: E402


def durability() -> dict:
    d = Doc("ex:fcd", "A PEM fuel cell through a potential-cycling stress test: durability quantities (synthetic)")
    d.source("ast", "Pt/C cathode degradation under potential cycling in a PEM fuel cell")
    meth = [d.ev("Experimental, MEA and cell")]
    h2 = d.species("h2", "H2", {"H": 2}, "hydrogen")
    o2 = d.species("o2", "O2", {"O": 2}, "oxygen")
    water = d.species("water", "H2O", {"H": 2, "O": 1}, "water")
    pt = d.material("pt", "platinum", formula="Pt", material_family="metal", evidence=meth)
    carbon = d.material("carbon", "carbon black", material_family="carbon", evidence=meth)

    cat = d.node("catalyst/pt-c", "Catalyst", "Pt/C, 46 wt%", catalyst_family="metal", nominal_formula="Pt",
                 evidence=meth)
    d.link("HAS_COMPONENT", cat, pt, role="active_phase", evidence=meth,
           fraction=V(46, "wt%", basis="mass of the catalyst"))
    d.link("HAS_COMPONENT", cat, carbon, role="support", evidence=meth)
    ptc = d.sample("pt-c", "Pt/C, commercial batch", label="CatalystSample", sample_kind="powder")
    d.link("HAS_FORMULATION", ptc, cat)

    cathode = d.node("electrode/cathode", "Electrode", "Pt/C cathode", sample_kind="electrode",
                     geometric_area=V(25.0, "cm2"), catalyst_loading=V(0.25, "mgPt/cm2", basis="Pt"), evidence=meth)
    d.link("HAS_PART", cathode, ptc, role="catalyst layer", evidence=meth)
    anode = d.node("electrode/anode", "Electrode", "Pt/C anode", sample_kind="electrode",
                   catalyst_loading=V(0.10, "mgPt/cm2", basis="Pt"), evidence=meth)
    d.link("HAS_PART", anode, ptc, role="catalyst layer", evidence=meth)
    nafion = d.material("nafion", "Nafion", material_family="organic", evidence=meth)
    membrane = d.node("electrolyte/membrane", "Electrolyte", "Nafion 212 membrane", evidence=meth)
    d.link("HAS_COMPONENT", membrane, nafion, role="other", role_detail="proton-conducting membrane", evidence=meth)
    cell = d.node("instrument/cell", "ElectrochemicalCell", "25 cm2 single cell, triple serpentine",
                  instrument_kind="electrochemical_cell", cell_kind="membrane_electrode_assembly",
                  active_area=V(25.0, "cm2"), cell_count=1, clamping_pressure=V(1.0, "MPa"), evidence=meth)
    rxn = d.node("reaction/h2-o2", "Reaction", "H2 + 0.5 O2 -> H2O", equation="H2 + 0.5 O2 -> H2O",
                 balance_status="balanced", direction="forward")
    for sp, coef, role in ((h2, 1, "reactant"), (o2, 0.5, "reactant"), (water, 1, "product")):
        d.link("HAS_PARTICIPANT", rxn, sp, coefficient=coef, role=role)

    t = d.variable("t", "operating time", "time", "h", "time under the stress test, from its start")
    n = d.variable("n", "potential cycles", "count", "cycles", "square-wave cycles between 0.6 and 0.95 V completed")
    vel = d.variable("vel", "cathode channel gas velocity", "velocity", "m/s", "mean air velocity at the channel inlet")
    w = d.variable("w", "channel width", "length", "mm", "width of a cathode flow channel")
    rho = d.variable("rho", "cathode proton resistivity", "electric_resistivity", "ohm cm",
                     "proton resistivity of the cathode catalyst layer, from H2/N2 impedance (transmission line)")
    f = d.variable("f", "frequency", "frequency", "Hz", "frequency of the impedance spectrum")
    q = d.variable("q-hupd", "Hupd charge", "electric_charge", "mC/cm2",
                   "hydrogen-underpotential-deposition charge of the cathode per geometric area")
    qm = d.variable("q-hupd-mass", "Hupd charge per Pt mass", "electric_charge", "C/gPt",
                    "hydrogen-underpotential-deposition charge of the cathode per Pt mass")
    cdl = d.variable("cdl", "double-layer capacitance", "capacitance", "mF/cm2",
                     "double-layer capacitance of the cathode from the CV in H2/N2 at 0.4 V")
    two_theta = d.variable("two-theta", "Pt(111) peak position", "diffraction_angle", "°",
                           "2θ of the Pt(111) reflection, Cu Kα")
    m = d.variable("m", "specimen mass", "mass", "mg", "mass of the powder specimen")
    vol = d.variable("vol", "ink volume", "volume", "mL", "volume of the catalyst ink sprayed")

    fig = {"id": "fig", "source": d.paper, "locator": "Figure 4", "kind": "figure"}
    tab = {"id": "tab", "source": d.paper, "locator": "Table 1", "kind": "table"}
    start, end = [{"variable": n, "value": 0, "unit": "cycles"}], [{"variable": n, "value": 30000, "unit": "cycles"}]
    test = d.node("test/ast", "CatalyticTest", "Potential-cycling AST in H2/N2 with H2/air diagnostics", test_kind="stability",
                  experiment_kind="physical", driving_forces=["electro"], cell_operation="galvanic",
                  control_mode="potentiostatic", temperature=V(353, "K"),
                  relative_humidity=[V(100, "%", stream="anode inlet"), V(100, "%", stream="cathode inlet")],
                  reactant_utilization=[V(70, "%", target=h2, stream="anode"), V(40, "%", target=o2, stream="cathode")],
                  result_values=[
                      V(30000, "cycles", id="cycles", variable=n, evidence_ids=["tab"]),
                      V(83, "h", id="duration", variable=t, evidence_ids=["tab"]),
                      V(4.2, "m/s", id="velocity", variable=vel, evidence_ids=["tab"]),
                      V(0.8, "mm", id="channel_width", variable=w, evidence_ids=["tab"]),
                      V(95, "ohm cm", id="rho_start", variable=rho, at=start, evidence_ids=["fig"]),
                      V(140, "ohm cm", id="rho_end", variable=rho, at=end, evidence_ids=["fig"]),
                      V(18, "mC/cm2", id="q_start", variable=q, at=start, evidence_ids=["fig"]),
                      V(10, "mC/cm2", id="q_end", variable=q, at=end, evidence_ids=["fig"]),
                      V(72, "C/gPt", id="qm_start", variable=qm, basis="Pt mass of the cathode", at=start,
                        evidence_ids=["fig"]),
                      V(12, "mF/cm2", id="cdl_start", variable=cdl, at=start, evidence_ids=["fig"]),
                      V(1000, "Hz", id="f_hfr", variable=f, definition="frequency the high-frequency resistance is read at",
                        evidence_ids=["fig"])],
                  evidence=[fig, tab])
    d.link("USES_CATALYST", test, ptc, state="as_prepared")
    d.link("USES_ELECTRODE", test, anode, role="anode")
    d.link("USES_ELECTRODE", test, cathode, role="cathode")
    d.link("IN_ELECTROLYTE", test, membrane)
    d.link("IN_CELL", test, cell)
    d.link("OF_REACTION", test, rxn)
    d.characterization("pt-c-xrd", "XRD of the Pt/C powder", "X-ray diffraction", ptc, "as_prepared", "Figure 2",
                       eid="xrd",
                       results=[V(39.8, "°", id="pt111", variable=two_theta, evidence_ids=["xrd"]),
                                V(50, "mg", id="specimen_mass", variable=m, evidence_ids=["xrd"]),
                                V(2.0, "mL", id="ink_volume", variable=vol, evidence_ids=["xrd"])])
    return d.finish()


if __name__ == "__main__":
    write_canonical(HERE / "fuel-cell-durability.json", durability())
    print("wrote fuel-cell-durability.json")
