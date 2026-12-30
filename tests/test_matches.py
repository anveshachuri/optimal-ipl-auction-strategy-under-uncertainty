from ipl_auction.matches import phase, summarise_match


def ball(batter=0, extras=None, wickets=None, non_boundary=False):
    runs = {"batter": batter, "extras": sum((extras or {}).values())}
    if non_boundary:
        runs["non_boundary"] = True
    return {"batter": "A", "bowler": "B", "non_striker": "C", "runs": runs,
            "extras": extras or {}, "wickets": wickets or []}


def run(deliveries, over=0, **innings):
    return summarise_match({
        "info": {"registry": {"people": {"A": "a", "B": "b", "C": "c"}},
                 "players": {"X": ["A", "C"], "Y": ["B"]}},
        "innings": [{"overs": [{"over": over, "deliveries": deliveries}], **innings}],
    })


def test_wide_is_charged_to_bowler_but_not_faced():
    r = run([ball(extras={"wides": 2})])
    assert r["A"]["bat_balls"] == 0
    assert (r["B"]["bowl_runs"], r["B"]["bowl_balls"]) == (2, 0)


def test_no_ball_is_faced_but_is_not_a_legal_ball():
    r = run([ball(4, {"noballs": 1})])
    assert (r["A"]["bat_runs"], r["A"]["bat_balls"], r["A"]["fours"]) == (4, 1, 1)
    assert (r["B"]["bowl_runs"], r["B"]["bowl_balls"]) == (5, 0)


def test_leg_byes_are_not_charged_to_bowler():
    r = run([ball(extras={"legbyes": 4})])
    assert (r["B"]["bowl_runs"], r["B"]["bowl_balls"], r["B"]["bowl_dots"]) == (0, 1, 1)


def test_run_out_counts_as_out_but_not_for_bowler():
    r = run([ball(wickets=[{"kind": "run out", "player_out": "C"}])])
    assert (r["C"]["outs"], r["B"]["wickets"]) == (1, 0)


def test_all_run_four_is_not_a_boundary():
    assert run([ball(4, non_boundary=True)])["A"]["fours"] == 0


def test_super_over_is_ignored():
    assert run([ball(6)], super_over=True)["A"]["bat_runs"] == 0


def test_phases():
    assert [phase(o, False) for o in (0, 5, 6, 14, 15)] == ["pp", "pp", "mid", "mid", "death"]
    assert phase(5, True) == "mid"
