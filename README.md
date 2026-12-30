# Optimal IPL Auction Strategy Under Uncertainty

Which players should an IPL franchise buy, and how high should it bid, when player skill is uncertain and nine rivals want the same people?

**Status: stage 1 of 6 is done.** The repo has a clean player database for the 2027 auction and a first model of uncertain skill. There is no squad optimizer or bidding strategy yet. See [the roadmap](docs/roadmap.md).

## What is here

| File in `data/processed` | Contents |
| --- | --- |
| `auction_2027_players.csv` | All 282 players on the 3 December 2026 auction list |
| `identity_links.csv` | Which Cricsheet person each player is, with the evidence |
| `player_stats_2027.csv` | Career and last 24 months T20 stats as of auction day |
| `skill_estimates_2027.csv` | Estimated strike rate and economy, each with a standard deviation |
| `shrinkage_holdout.csv` | How well those estimates predicted later 2026 matches |

Every column is explained in [the data dictionary](docs/data_dictionary.md).

## How much do we know about each player?

Stats come from 10,300 men's T20 matches in 14 competitions.

| Evidence (balls in main skill) | Capped or associate | Uncapped |
| --- | --- | --- |
| Good (500 or more) | 71 | 25 |
| Fair (120 to 499) | 6 | 59 |
| Thin (1 to 119) | 1 | 47 |
| None | 0 | 73 |

So missing data is almost entirely an uncapped player problem. No record is stored as "unknown", never as zero.

## Matching names

The auction list says "Karun Nair" and Cricsheet says "KK Nair". A name alone is never enough: a link also needs support such as the state side, country, home league or number of IPL matches. The result is 206 automatic links, 3 manual ones, 28 left for a person to check and 45 with no plausible match.

As a check, 199 of the 209 linked players have exactly the IPL match count printed on the auction list, and 207 are within one. For the 89 who have played in the IPL, 79 agree exactly. The match count is also one of the matching signals, so this check is not fully independent.

## Handling thin records

Each estimate is a weighted average of the player's own record and the average for their role. The more balls behind a record, the more it counts. A player with no record gets the role average and a wide standard deviation.

Test: fit on matches before 2026, then predict each player's 2026 numbers (60 or more balls). Lower error is better.

| Error (RMSE) | Players | Role average | Raw record | This model | Unavoidable luck |
| --- | --- | --- | --- | --- | --- |
| Strike rate | 67 | **21.12** | 32.78 | 21.85 | 13.32 |
| Economy | 82 | 1.22 | 2.20 | **1.11** | 0.71 |

**The model is far better than raw records, but it does not beat simply guessing the role average for strike rate**, and for players with under 300 earlier balls it loses to that guess on both skills. The likely causes are that competitions of very different strength are pooled and old matches count as much as new ones. Fixing this is stage 2, and these are the numbers to beat.

## Known limits of the data

* Cricsheet withholds all Afghanistan matches, so Afghan players look less experienced than they are.
* The Syed Mushtaq Ali Trophy has 8 matches for 2024/25 and none for 2025/26, which hides two seasons of domestic form.
* Strike rates are not yet adjusted for the strength of the competition.
* Players with no record are probably weaker on average than those with one, so the role average is likely too kind to them.
* Fielding and wicketkeeping skill are not measured.

## Run it

```
pip install -e ".[dev]"
python -m ipl_auction.download         # about 53 MB from cricsheet.org
python -m ipl_auction.parse_auction    # needs the auction list PDF in data/raw/auction
python -m ipl_auction.matches
python -m ipl_auction.identity
python -m ipl_auction.features
python -m ipl_auction.shrinkage
pytest
```

The PDF is not redistributed here. Without it, skip `parse_auction` and use the CSV already in the repo.

## Data credit

Match data and the people register are from [Cricsheet](https://cricsheet.org), under the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/). The tables derived from them here carry the same attribution requirement. Player details come from the published TATA IPL 2027 auction list. This project is not affiliated with the IPL, the BCCI or Cricsheet.
