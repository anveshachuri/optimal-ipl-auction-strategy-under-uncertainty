"""Estimate true skill from uneven evidence (empirical Bayes, normal model).

For player i with n_i balls and observed runs per ball y_i:
    skill_i ~ Normal(mu_role, tau_role^2)         how much players differ
    y_i | skill_i ~ Normal(skill_i, s_role^2/n_i)  luck, which fades with n_i
The estimate is a weighted average of y_i and mu_role. The weight on the player's
own record is tau^2 / (tau^2 + s^2/n_i): near 0 for 5 balls, near 1 for 2,000.
A player with no record gets mu_role and the full spread tau_role.
"""
import numpy as np
import pandas as pd

from .config import AUCTION_DATE, INTERIM, PROCESSED

SKILLS = {  # name: (runs, balls, squared runs, scale to familiar units)
    "strike_rate": ("bat_runs", "bat_balls", "bat_runs_sq", 100),
    "economy": ("bowl_runs", "bowl_balls", "bowl_runs_sq", 6),
}


def fit_prior(runs, balls, squares) -> tuple[float, float, float]:
    """Return mu, tau^2 (DerSimonian-Laird) and per-ball variance s^2."""
    runs, balls, squares = (np.asarray(a, float) for a in (runs, balls, squares))
    y = runs / balls
    s2 = (squares - balls * y**2).sum() / (balls.sum() - len(balls))
    w = balls / s2
    fixed = (w * y).sum() / w.sum()
    q = (w * (y - fixed) ** 2).sum()
    tau2 = max(0.0, (q - (len(y) - 1)) / (w.sum() - (w**2).sum() / w.sum()))
    w = 1 / (tau2 + s2 / balls)
    return (w * y).sum() / w.sum(), tau2, s2


def estimate(roles: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """roles needs player_id (may be missing) and specialism."""
    out = roles.copy()
    totals = matches.groupby("player_id")[[c for s in SKILLS.values() for c in s[:3]]].sum()
    data = roles.join(totals, on="player_id")
    for skill, (runs, balls, squares, scale) in SKILLS.items():
        for role, d in data.groupby("specialism"):
            if skill == "economy" and role not in ("BOWLER", "ALL-ROUNDER"):
                continue
            seen = d[d[balls] > 0]
            mu, tau2, s2 = fit_prior(seen[runs], seen[balls], seen[squares])
            n = d[balls].fillna(0)
            weight = tau2 / (tau2 + s2 / n.where(n > 0)) if tau2 else n * 0.0
            weight = weight.fillna(0.0)
            raw = (d[runs] / n.where(n > 0)).fillna(mu)
            out.loc[d.index, f"{skill}_role_mean"] = scale * mu
            out.loc[d.index, f"{skill}_ball_sd"] = scale * np.sqrt(s2)
            out.loc[d.index, f"{skill}_raw"] = scale * raw.where(n > 0)
            out.loc[d.index, f"{skill}_est"] = scale * (weight * raw + (1 - weight) * mu)
            out.loc[d.index, f"{skill}_sd"] = scale * np.sqrt(tau2 * (1 - weight))
            out.loc[d.index, f"{skill}_own_weight"] = weight
    return out


def holdout(roles, matches, split="2026-01-01", end=AUCTION_DATE, min_balls=60) -> pd.DataFrame:
    """Fit before `split`, then predict what the same players did up to `end`."""
    known = roles.dropna(subset=["player_id"]).reset_index(drop=True)
    before = matches[matches["date"] < split]
    after = matches[(matches["date"] >= split) & (matches["date"] < end)]
    est = estimate(known, before).set_index("player_id")
    later = after.groupby("player_id")[[c for s in SKILLS.values() for c in s[:2]]].sum()
    rows = []
    for skill, (runs, balls, _, scale) in SKILLS.items():
        d = est.join(later[later[balls] >= min_balls], how="inner").dropna(subset=[f"{skill}_raw"])
        n = before.groupby("player_id")[balls].sum().reindex(d.index)
        actual = scale * d[runs] / d[balls]
        for label, mask in (("all", n > 0), ("under 300 balls before", n < 300)):
            err = lambda col: float(np.sqrt(((d[col] - actual)[mask] ** 2).mean()))
            # Error a perfect forecaster would still make, because the later sample is small.
            luck = float(np.sqrt((d[f"{skill}_ball_sd"] ** 2 / d[balls])[mask].mean()))
            rows.append({"skill": skill, "players": label, "n": int(mask.sum()),
                         "rmse_role_mean": err(f"{skill}_role_mean"),
                         "rmse_raw": err(f"{skill}_raw"), "rmse_shrunk": err(f"{skill}_est"),
                         "luck_floor": luck})
    return pd.DataFrame(rows).round(2)


def main() -> None:
    stats = pd.read_csv(PROCESSED / "player_stats_2027.csv")
    matches = pd.read_parquet(INTERIM / "player_match.parquet")
    roles = stats[["list_no", "player", "player_id", "specialism", "evidence"]]
    est = estimate(roles, matches[matches["date"] < AUCTION_DATE])
    est.round(3).to_csv(PROCESSED / "skill_estimates_2027.csv", index=False)
    check = holdout(roles, matches)
    check.to_csv(PROCESSED / "shrinkage_holdout.csv", index=False)
    print(check.to_string(index=False))


if __name__ == "__main__":
    main()
