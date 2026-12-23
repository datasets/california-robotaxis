Robotaxis gave 1.5 million rides in California in September 2026, up from 350,000 two years earlier. This dataset counts rides, passengers and miles every month since March 2022 in the state programme where companies may charge fares, and free rides in its testing programme since April 2025. The figures come from the reports that Waymo, Cruise and Zoox file with the state regulator.

## What stands out

- **Rides in the paid programme have more than quadrupled in two years**, from 350,000 in September 2024 to 1.5 million. In August 2023 it was 22,000 a month, plus a larger number of free test rides that are not counted here. That was the month the regulator [let Waymo and Cruise charge](https://www.cpuc.ca.gov/news-and-updates/all-news/cpuc-approves-permits-for-cruise-and-waymo-to-charge-fares-for-passenger-service-in-sf-2023) for rides with no driver at any time of day in San Francisco.
- **Nearly all of them are Waymo's.** Cruise gave about 10,000 paid-programme rides in October 2023 and has reported none since: it stopped on 24 October, under a suspended permit. Zoox, whose rides are free, gave about 14,000 with no driver in September 2026, against 1,500 a year earlier.
- **Almost half the miles are driven empty.** In September 2026, 49% of miles had no passenger on board: 35% between trips and 14% on the way to a pick-up. The share had fallen from 64% in August 2023 to 41% in spring 2026.
- **Trips are getting longer**: 4.4 miles on average in September 2026, against 3.0 two years earlier.

## Data

- `data/rides-monthly.csv`: monthly totals for all companies in the programme where fares are allowed (the state calls it Deployment).
- `data/rides-by-company.csv`: the same by company, with a split of empty miles and hours spent waiting. It adds the Pilot programme, where rides must be free.

A passenger mile is one person travelling one mile. A vehicle mile is one car driving one mile, empty or full.

## Caveats

- **Passenger numbers jump in April 2026.** Waymo reports 1.26 passengers a trip in March and 1.56 in April, and its reports do not say why. Use trips, not passengers or passenger miles, to compare across that point.
- **Most robotaxi rides in mid-2023 are missing.** They were free rides in the Pilot programme. The regulator's reports for those months give Pilot passengers and miles by month but not trips, so Pilot figures start in April 2025 here and are never in the monthly totals.
- **Not every early ride was driverless.** In the paid programme, Waymo's rides up to May 2023 had a safety driver on board. It reports none there for June and July 2023.
- **Rides fell by a third in June 2025** and passed their May level again in August. Waymo's report gives no reason.
- Nuro, Tensor, WeRide and Aurora also file Pilot reports. They carry very few passengers and are not included.
- These are the companies' own counts. Some reports were later corrected; this dataset uses the version now on the regulator's page.

For crashes, see [automated vehicle crash reports](https://datahub.io/core/automated-vehicle-crashes).

## Source and licence

California Public Utilities Commission, [Autonomous Vehicle Programs: Quarterly Reporting](https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/autonomous-vehicle-programs/quarterly-reporting). Its [conditions of use](https://www.cpuc.ca.gov/about-cpuc/conditions-of-use) say information on the site is, unless otherwise indicated, "considered in the public domain". Only monthly totals are published here, no individual trips.

## Upkeep

Updated quarterly. New reports appear six to seven weeks after each quarter ends. A job looks for new or corrected ones every week, runs `python3 scripts/build.py` and saves the result if it passes a data check. Figures quoted here use data to September 2026.
