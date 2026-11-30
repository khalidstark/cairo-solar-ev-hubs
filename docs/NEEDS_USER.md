# Things that need the owner

Updated 2026-11-30 after the real-data audit.

1. **A real price quote** for the canopy (USD per kWp installed), a 60 kW and a 90 kW DC charger, and a grid connection in Cairo. All capex in the model is assumed and it is the largest lever on the result (capex +-30% moves the USD 8 M portfolio by +-2.8 M).
2. **Observed utilisation** from any operator (kWh per station per day). Demand, the 10% use of existing chargers and the 22% / 12% deliverable share are all assumed.
3. **Decision 101/2025 text** from EgyptERA or the Official Gazette. The rule (supply at the connection-voltage tariff, retail cap 1.45 x AC and 2.8 x DC) is known through news reports only. The older Decree 14/2022 was read in the original and confirms that the published figures are retail prices to vehicles with the supply price separate, so that part of the earlier question is settled. Still open: whether a third party may resell solar electricity to EV drivers without its own EgyptERA licence.
4. **Grid emission factor: one value for all repos.** This repo now uses 0.563 kg CO2e/kWh (Ember 2025, lifecycle, fetched). The rooftop repo uses 0.381 (EEHC annual report, secondary citation, not verified). Pick one basis.
5. **EV registrations by governorate** (traffic department or CAPMAS). The 60% Greater Cairo share is assumed. The CAPMAS data portal did not resolve on 2026-11-30.
6. **Medium-voltage grid data** from the distribution companies. OSM only has 66 kV and above, so grid-connection cost uses a proxy.
7. **Google Earth Engine login** (Open Buildings 2.5D heights) if shading analysis is wanted. Not needed for the current results.
8. Open Charge Map: no longer needed. The public export was used without a key (4 stations added, 254 confirmed).
