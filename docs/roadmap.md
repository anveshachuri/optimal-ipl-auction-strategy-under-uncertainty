# Roadmap

| Stage | Question it answers | Done when |
| --- | --- | --- |
| 1. Data (done) | Who is available and what have they done? | Every player has stats or a clear "unknown" |
| 2. Skill | How good will each player be in the IPL? | Beats the role average on held out matches |
| 3. Value | How many runs is a player worth to a team? | One number per player, with uncertainty |
| 4. Squad | What is the best squad for a given purse? | Integer program respects every auction rule |
| 5. Bidding | When should a team stop bidding? | Bidding limits beat fixed limits in simulation |
| 6. Backtest | Would this have worked? | Tested on past auctions with no hindsight |

## Stage 2: competition strength

A strike rate of 180 in a state side is not 180 in the IPL. Players who appear in several competitions let us estimate the gap, because the player is the same and only the level changes. Recent matches should also count more.

## Stage 4: retained players

Let `x[i] = 1` if a team buys player `i`. Retained players are not decisions for the team at the auction. They change what is left:

* the purse falls by their salaries,
* the open squad and overseas slots fall,
* their skills fill roles, so the same player is worth different amounts to different teams.

With retained squad `R`, purse `B`, prices `c` and best XI value `f`:

```
maximize    E[ f(R + bought players) ]
subject to  sum c[i] x[i]        <= B - salaries(R)
            18 <= |R| + sum x[i] <= 25
            overseas(R) + sum overseas[i] x[i] <= 8
```

These limits are as reported in the press for 2027 and need checking against the official rules.

`f` should value the best XI plus cover for injuries, not the sum of 25 players, since most of a squad sits out.

Prices are not known in advance and depend on rivals. Stage 4 treats prices as random scenarios. Stage 5 lets rivals bid.

## Stage 6: the backtest

Data needed for each past auction: the auction list, sold prices, retained squads with salaries, and the season that followed.

| Auction | Season to judge it by | Usable now? |
| --- | --- | --- |
| Mega auction, November 2024 | IPL 2025 | Prices, squads and results are in. Unsold players are missing |
| Mini auction, December 2025 | IPL 2026 | Prices, squads and results are in. Unsold players are missing |
| Mini auction, 16 December 2026 | IPL 2027 | Not until the season is played |

Rules that keep it honest:

1. Models see only matches played before that auction. `features.build(..., as_of=...)` already does this.
2. For each team, compare four squads built from the same purse and retained players: optimized, actual, random but legal, and deliberately worst.
3. Judge squads mainly on player performance and on many simulated seasons. Final table position is reported but is weak evidence: there are only ten teams a year, and luck, injuries and captaincy all move it.
4. A squad that never existed has no real table position. Its result is always a simulation and must be labelled that way.
5. An optimized squad must pay realistic prices. If the model wants a player, it has to outbid the team that really bought them.
