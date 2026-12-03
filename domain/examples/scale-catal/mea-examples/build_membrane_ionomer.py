"""Build the synthetic membrane and ionomer example of the catalysis domain (all values invented; scale-catal 0.8.7).

    python build_membrane_ionomer.py

  membrane-ionomer.json
    One PEM fuel cell paper whose membrane, ionomer and catalyst are characterized and whose cell runs an open-circuit
    durability test. It uses what 0.8.7 adds:
    - the membrane's hydration number (hydration_number), its density (density) and the position of its ionomer peak
      in small-angle X-ray scattering (scattering_vector);
    - the Pt-Pt coordination number and bond length from an EXAFS fit of the catalyst (coordination_number,
      bond_length);
    - the cathode's electrochemically active area from the Hupd charge (area), read at the CV's scan rate (scan_rate,
      in at);
    - the fluoride emission rate of the open-circuit test (production_rate in µg/(cm2 h), a mass per area and time,
      of the fluoride ion) and the cathode's volumetric current density at 0.9 V (volumetric_current_density).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "synthesis-examples"))
from build_examples import Doc, V, write_canonical  # noqa: E402


def membrane_ionomer() -> dict:
    d = Doc("ex:mi", "A PEM fuel cell's membrane, ionomer and catalyst: hydration, structure and emission (synthetic)")
    d.source("ocv", "Membrane chemical degradation under open-circuit voltage in a PEM fuel cell")
    meth = [d.ev("Experimental, materials and cell")]
    h2 = d.species("h2", "H2", {"H": 2}, "hydrogen")
    o2 = d.species("o2", "O2", {"O": 2}, "oxygen")
    water = d.species("water", "H2O", {"H": 2, "O": 1}, "water")
    fluoride = d.species("fluoride", "F-", {"F": 1}, "fluoride", charge=-1)
    pt = d.material("pt", "platinum", formula="Pt", material_family="metal", evidence=meth)
    carbon = d.material("carbon", "carbon black", material_family="carbon", evidence=meth)
    nafion = d.material("nafion", "Nafion", material_family="organic", evidence=meth)

    cat = d.node("catalyst/pt-c", "Catalyst", "Pt/C, 40 wt%", catalyst_family="metal", nominal_formula="Pt",
                 evidence=meth)
    d.link("HAS_COMPONENT", cat, pt, role="active_phase", evidence=meth,
           fraction=V(40, "wt%", basis="mass of the catalyst"))
    d.link("HAS_COMPONENT", cat, carbon, role="support", evidence=meth)
    ptc = d.sample("pt-c", "Pt/C, commercial batch", label="CatalystSample", sample_kind="powder")
    d.link("HAS_FORMULATION", ptc, cat)

    cathode = d.node("electrode/cathode", "Electrode", "Pt/C cathode", sample_kind="electrode",
                     geometric_area=V(25.0, "cm2"), catalyst_loading=V(0.20, "mgPt/cm2", basis="Pt"), evidence=meth)
    d.link("HAS_PART", cathode, ptc, role="catalyst layer", evidence=meth)
    anode = d.node("electrode/anode", "Electrode", "Pt/C anode", sample_kind="electrode",
                   catalyst_loading=V(0.10, "mgPt/cm2", basis="Pt"), evidence=meth)
    d.link("HAS_PART", anode, ptc, role="catalyst layer", evidence=meth)
    membrane = d.node("electrolyte/membrane", "Electrolyte", "Nafion 211 membrane", evidence=meth)
    d.link("HAS_COMPONENT", membrane, nafion, role="other", role_detail="proton-conducting membrane", evidence=meth)
    film = d.sample("membrane", "Nafion 211 membrane, as received", sample_kind="other")
    cell = d.node("instrument/cell", "ElectrochemicalCell", "25 cm2 single cell", instrument_kind="electrochemical_cell",
                  cell_kind="membrane_electrode_assembly", active_area=V(25.0, "cm2"), cell_count=1, evidence=meth)
    rxn = d.node("reaction/h2-o2", "Reaction", "H2 + 0.5 O2 -> H2O", equation="H2 + 0.5 O2 -> H2O",
                 balance_status="balanced", direction="forward")
    for sp, coef, role in ((h2, 1, "reactant"), (o2, 0.5, "reactant"), (water, 1, "product")):
        d.link("HAS_PARTICIPANT", rxn, sp, coefficient=coef, role=role)

    lam = d.variable("lambda", "hydration number", "hydration_number", "1",
                     "water molecules per sulfonic acid group of the membrane, equilibrated in liquid water")
    rho = d.variable("rho", "membrane density", "density", "g/cm3", "dry density of the membrane, by pycnometry")
    q = d.variable("q", "ionomer peak position", "scattering_vector", "nm-1",
                   "magnitude of the scattering vector at the ionomer peak of the hydrated membrane (SAXS)")
    cn = d.variable("cn", "Pt-Pt coordination number", "coordination_number", "1", "Pt-Pt first shell, EXAFS fit")
    r = d.variable("r", "Pt-Pt bond length", "bond_length", "Å", "Pt-Pt first shell distance, EXAFS fit")
    ecsa = d.variable("ecsa", "electrochemically active area", "area", "cm2",
                      "Pt area of the cathode from the Hupd charge, 210 µC per cm2 of Pt")
    nu = d.variable("nu", "scan rate", "scan_rate", "mV/s", "potential sweep rate of the cyclic voltammetry")
    fer = d.variable("fer", "fluoride emission rate", "production_rate", "µg/(cm2 h)",
                     "fluoride released into the effluent water of both sides per active area and hour (ion chromatography)")
    jv = d.variable("jv", "volumetric current density", "volumetric_current_density", "A/cm3",
                    "cell current at 0.9 V iR-free over the cathode catalyst layer's volume")
    u = d.variable("u-ir-free", "iR-free cell voltage", "electric_potential", "V", "cell voltage corrected for the HFR")

    fig = {"id": "fig", "source": d.paper, "locator": "Figure 5", "kind": "figure"}
    tab = {"id": "tab", "source": d.paper, "locator": "Table 2", "kind": "table"}
    test = d.node("test/ocv", "CatalyticTest", "Open-circuit hold in H2/air at 90 °C and 30 % RH", test_kind="stability",
                  experiment_kind="physical", driving_forces=["electro"], cell_operation="galvanic",
                  control_mode="other", temperature=V(363, "K"),
                  relative_humidity=[V(30, "%", stream="anode inlet"), V(30, "%", stream="cathode inlet")],
                  result_values=[
                      V(0.85, "µg/(cm2 h)", id="fer", variable=fer, target=fluoride, evidence_ids=["fig"]),
                      V(120, "cm2", id="ecsa", variable=ecsa, at=[{"variable": nu, "value": 50, "unit": "mV/s"}],
                        evidence_ids=["tab"]),
                      V(14, "A/cm3", id="jv", variable=jv, at=[{"variable": u, "value": 0.9, "unit": "V"}],
                        evidence_ids=["tab"])],
                  evidence=[fig, tab])
    d.link("USES_CATALYST", test, ptc, state="as_prepared")
    d.link("USES_ELECTRODE", test, anode, role="anode")
    d.link("USES_ELECTRODE", test, cathode, role="cathode")
    d.link("IN_ELECTROLYTE", test, membrane)
    d.link("IN_CELL", test, cell)
    d.link("OF_REACTION", test, rxn)
    d.characterization("membrane-props", "Water uptake, density and SAXS of the membrane", "small-angle X-ray scattering",
                       film, "as_prepared", "Figure 2", eid="saxs",
                       results=[V(22, "1", id="lambda", variable=lam, evidence_ids=["saxs"]),
                                V(1.98, "g/cm3", id="density", variable=rho, evidence_ids=["saxs"]),
                                V(1.6, "nm-1", id="ionomer_peak", variable=q, evidence_ids=["saxs"])])
    d.characterization("pt-c-exafs", "Pt L3-edge EXAFS of the Pt/C powder", "X-ray absorption spectroscopy", ptc,
                       "as_prepared", "Figure 3", eid="exafs",
                       results=[V(9.1, "1", id="cn_pt_pt", variable=cn, evidence_ids=["exafs"]),
                                V(2.75, "Å", id="r_pt_pt", variable=r, evidence_ids=["exafs"])])
    return d.finish()


if __name__ == "__main__":
    write_canonical(HERE / "membrane-ionomer.json", membrane_ionomer())
    print("wrote membrane-ionomer.json")
