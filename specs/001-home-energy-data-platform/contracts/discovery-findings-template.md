# Contract: discovery findings (`docs/discovery/findings.md`)

The findings document MUST contain, for each of the Zappi and the Harvi:

1. Authentication method, credential type, expiry behaviour, and the error seen when access fails.
2. A table of every measurement: name in the API, meaning, unit, phase breakdown, resolution.
3. Whether solar generation, grid import/export and EV charging energy are exposed and how.
4. History: endpoints used, resolution per age of data, earliest available date, day boundary
   and time zone behaviour, revised-after-the-fact behaviour.
5. Live refresh interval and observed rate limits, with the request rate that is safe.
6. Known gaps and quirks (for example fields that are cumulative, signed, or in joules).
7. Which decisions in research.md were confirmed or changed (R1, R3, R4, R8).
8. A reference to anonymised sample excerpts under `docs/discovery/samples/`.

Rules: no credentials, serial numbers, addresses or exact timestamps in the repository;
full raw samples stay outside it.
