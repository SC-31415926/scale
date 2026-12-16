- **Schema 0.8.5: membrane electrode assemblies and points on a curve (additive, provisional; no migration rule).**
  From a gap report of 71 curated MEA papers (fuel cells, electrolyzers). Kernel: a value says where on a series it
  lies (`at`, a list of `coordinate`: the independent variable, its number or range and unit), so that the cell voltage
  at 0.2 and at 1.0 A/cm2 of one polarization curve are two results, not an ambiguous repetition (`at` joins what tells
  results apart); 31 quantity kinds (power_density (per area, mass or volume), power, electric_resistance, area_specific_resistance,
  mass_transport_resistance, ionic_conductivity, electronic_conductivity, ion_exchange_capacity, water_uptake,
  swelling_ratio, porosity, tortuosity, pore_size, contact_angle, tafel_slope, overpotential, voltage_decay_rate,
  electron_transfer_number, diffusion_coefficient, relative_humidity, stoichiometric_ratio, electron_binding_energy,
  interplanar_spacing, lattice_parameter, wavenumber, chemical_shift, mechanical_stress, elastic_modulus, strain,
  viscosity, molar_mass) with 11 dimensions; units Ω, ohm, S, rad, °, deg, dec and cycle are read, a mass, amount or
  area joined to an element (mgPt/cm2, m2/gPt, A/mgPt) is read as the unit, and a hyphen between symbols (ohm-cm2) is
  a product. Catalysis: USES_ELECTRODE.role gains anode and cathode; Electrode gains thickness and porosity,
  Electrolyte thickness, ElectrochemicalCell active_area and cell_count; FED_WITH.electrode_side; Experiment gains
  cell_operation (electrolytic, galvanic), relative_humidity, stoichiometric_ratio and back_pressure, and the checklist a
  provisional case for galvanic electro tests; preparation_methods gains sulfonation, and coating names sprayed inks.
  QUDT mappings for seven of the kinds. Example mea-examples/fuel-cell-mea.json; counterexamples
  coordinate-without-value, coordinate-in-another-dimension and area-specific-resistance-in-ohm.
