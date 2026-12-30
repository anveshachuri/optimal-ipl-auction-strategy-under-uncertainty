# Data dictionary

Blank always means unknown. It never means zero.

## Auction list columns

| Column | Meaning |
| --- | --- |
| `list_no`, `set_no`, `set_code` | Order in the auction |
| `age_on_list` | Age as printed on the list |
| `age_at_auction` | Age on 16 December 2026, from the date of birth |
| `ipl_matches`, `test_caps`, `odi_caps`, `t20i_caps` | Career counts as printed |
| `ipl_2026_team`, `ipl_2026_matches` | Side and appearances in 2026 |
| `reserve_price_lakh` | Lowest opening bid. 100 lakh is 1 crore |
| `overseas` | True if the country is not India |

Dates of birth are on the list but are left out here because age is all the model needs.

## Links

| Column | Meaning |
| --- | --- |
| `link` | `auto`, `manual`, `review` (needs a person) or `none` |
| `evidence` in `identity_links.csv` | Facts that support or weaken the link |
| `margin` | Lead over the second best candidate |

To settle a `review` case, add a row to `data/reference/identity_overrides.csv` and rerun from `identity`.

## Statistics

Each appears twice: `career_` (all matches before the auction) and `recent_` (the 24 months before it). Super overs are excluded.

| Column | Calculation |
| --- | --- |
| `strike_rate` | 100 x runs / balls faced. Wides are not balls faced |
| `bat_average` | Runs / times out |
| `boundary_pct` | 100 x (fours + sixes) / balls faced |
| `bat_dot_pct` | 100 x balls without a run off the bat / balls faced |
| `economy` | 6 x runs conceded / legal balls. Byes and leg byes are not charged |
| `balls_per_wicket` | Legal balls / wickets. Run outs are not credited |
| `bowl_dot_pct` | 100 x legal balls conceding nothing / legal balls |
| `_pp`, `_mid`, `_death` | Overs 1 to 6, 7 to 15, 16 to 20. For The Hundred: balls 1 to 25, 26 to 75, 76 to 100 |
| `evidence` | `none`, `thin`, `fair` or `good`: career balls in the main skill, cut at 120 and 500 |
| `known_gap` | A known hole in the source that affects this player |

## Skill estimates

| Column ending | Meaning |
| --- | --- |
| `_raw` | The player's own career figure |
| `_role_mean` | Estimated average for the role |
| `_est` | Best estimate, between the two |
| `_sd` | Standard deviation of that estimate |
| `_own_weight` | Share of the estimate from the player's own record, 0 to 1 |
| `_ball_sd` | How much a single ball varies, in the same units |
