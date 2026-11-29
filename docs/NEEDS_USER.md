# Things that need the user

1. **OpenChargeMap API key** (free, https://openchargemap.org/site/develop/api). The API returns HTTP 403 without one. Not blocking: OSM + TomTom EV Search (457 stations) were used instead. With a key, add a fetch to `scripts/02_*` and cross-check station counts.
2. **Google Earth Engine** (Open Buildings 2.5D Temporal heights, `GOOGLE/Research/open-buildings-temporal/v1`): needs `earthengine authenticate` (interactive) and a registered Cloud project. Not attempted non-interactively. Would improve shading and rooftop-versus-canopy analysis.
3. **Medium-voltage grid data** from the Egyptian distribution companies (EEHC / Cairo Electricity Distribution Co). OSM only has 66 kV and above, so grid-connection cost uses a proxy.
4. **EgyptERA decree text** (Ministerial Decision 101/2025 and Decree 14/2022) to confirm whether AC 3.4 / DC 6.55 EGP/kWh are the retail price an operator may charge or the price the grid charges the operator, and whether third-party resale to EV drivers needs a licence. This is the single largest uncertainty in the business case.
5. Optional: TomTom plan quota confirmation before running a time-of-day traffic series (only one snapshot is used now).
6. Git push: a remote `origin` exists, but I did not push. My brief said not to, and the sandbox denied my first attempt to create a repo. Run `git push -u origin main` yourself if you want it up.
