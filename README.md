# answerer-aware-dispatch

Research code for **answerer-aware evaluation**: testing AI agents that plan physical work
(multi-leg deliveries across transit, couriers and sidewalk robots) not only against a perfect oracle,
but against the people who actually answer them when they are unsure.

When an agent asks for clarification, abstains or hands a task back, its uncertainty moves to a person:
a dispatcher, a delivery manager or a courier, who answers late, sometimes wrongly, and acts on their
own when a result is slow. Current agent benchmarks answer with an idealised stand-in that is always
available and always right. This project asks whether agent rankings and the best thresholds for asking
change once that stand-in is replaced by a behavioural model of real people.

## Components

| Part | Status |
|---|---|
| `archiver/` King County Metro GTFS-Realtime archiver (vehicle positions every minute, trip updates every two minutes, static GTFS daily) | running since December 2026 |
| `analysis/transfers.py` finds same-stop transfers between routes that are missed, and measures whether they still looked feasible when the first bus set out and how early the feed revealed the miss | preliminary results below |
| Dispatch benchmark: multi-leg tasks built from the archive plus simulated robot and courier legs; agents decide to act, ask or abstain | design stage |
| Scoring against an oracle, a language-model stand-in and a behavioural answerer model (delay, error, impatience) | design stage |

Related code by the author:
- [robot-van-cost-model](https://github.com/NikitOS94/robot-van-cost-model): Monte Carlo model of a last-mile zone where robots fail and wait for repair; supplies the robot-leg failure process.
- [agent-governance-panel](https://github.com/NikitOS94/agent-governance-panel): data and code for the working paper "Seats and Interfaces".

## Preliminary result

24 hours of the archive (1 December 2026, 7 a.m. Pacific, to 2 December, 7 a.m.; 716 trip-update snapshots, no gap longer than 5 minutes), scheduled connections between different routes at the same stop, 3 to 10 minutes apart, with 1 minute of slack:

| Measure | Value |
|---|---|
| Connections judged | 186,395 |
| Missed | 14.4% (11.1% with no slack, 18.6% with 2 minutes) |
| Misses that still looked feasible when the first bus set out | 61% (60–61% across slack settings) |
| Median notice before the second bus was due, once the feed showed the miss | 10.4 minutes |

An earlier six-hour run (1 December, 7 a.m. to 1 p.m.) gave 13.1%, 63% and 8.9 minutes. These are counts from predictions in a public feed, not observed passenger transfers; a longer archive will replace them.

## Why transit feeds

GTFS-Realtime feeds publish predictions, not outcomes, and King County Metro publishes no historical archive.
Archiving the feed against the published schedule shows when each leg actually ran, so every plan built
from it has a known moment after which no remaining connection can meet its deadline: a real earliest
point to stop, in tasks that look feasible until the world reveals otherwise.

## Run

```bash
# archive (macOS: bash archiver/install.sh installs a LaunchAgent; Linux: run archive_kcm.sh from cron every minute)
bash archiver/archive_kcm.sh
# analyse
pip install gtfs-realtime-bindings
python3 analysis/transfers.py archiver/data --min-gap 3 --max-gap 10 --slack 1 --out results.json
```

Raw archives are not committed (about 250 MB a day); feeds are public at
`https://s3.amazonaws.com/kcm-alerts-realtime-prod/{tripupdates,vehiclepositions}.pb`.

## Author

Nikita Zhuchkov. MIT licence.
