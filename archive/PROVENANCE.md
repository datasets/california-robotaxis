# Provenance

Source page: https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting (page last updated 17 November 2026; read 23 December 2026).

Terms: https://www.cpuc.ca.gov/about-cpuc/conditions-of-use, read 23 December 2026. Under "Ownership" the page says: "In general, information presented on this web site, unless otherwise indicated, is considered in the public domain. It may be distributed or copied as permitted by law. However, the State does make use of copyrighted data (e.g., photographs) which may require additional permissions prior to your use." The page has no rule against scripts, and https://www.cpuc.ca.gov/robots.txt returns 404. The reports are written by the companies and published by the regulator; companies claim confidentiality for some trip-level fields, which are redacted in the public files. The month-level tables used here carry no redactions.

What is kept: `monthly-tables/` holds the month-level table of every report as filed, one CSV each, with its path inside the ZIP on the first line (tables inside Excel files are saved as CSV). `source-files.csv` lists every ZIP with its address, size, Last-Modified date, sha256 and retrieval date. The ZIPs themselves (25 files, 401 MB) hold trip-level rows and are deleted after reading.

Checks on 23 December 2026: completed trips and passengers in Waymo's trip-level files for April to June 2025 and October 2025 to September 2026 add up exactly to its month-level totals for each quarter. Passenger-kilometres match Our World in Data's series from the same filings in all 55 months, to within 0.005%.

The build updates `source-files.csv` on every refresh.
