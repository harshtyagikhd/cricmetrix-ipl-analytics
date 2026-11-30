-- ============================================================================
-- File:        03_analytical_views.sql
-- Purpose:     Oracle Analytical Views for Batting, Bowling, and Phase Splits
-- Notes:       - Explicitly handles non-striker run-outs (counts as dismissal & innings
--                even if batter faced 0 balls).
--              - Explicitly guards division by zero with NULLIF(..., 0).
--              - 'retired hurt' does NOT count as a dismissal; 'retired out' DOES.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Match-Innings Batting Grain (Handles diamond ducks / non-striker dismissals)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_match_innings AS
WITH batter_balls AS (
    SELECT
        f.match_id,
        f.season_key,
        f.innings_num,
        f.batting_team_id AS team_id,
        f.striker_id      AS player_id,
        SUM(f.runs_off_bat) AS runs_scored,
        SUM(f.is_batter_ball) AS balls_faced,
        SUM(CASE WHEN f.runs_off_bat = 4 AND f.is_non_boundary = 0 THEN 1 ELSE 0 END) AS fours,
        SUM(CASE WHEN f.runs_off_bat = 6 AND f.is_non_boundary = 0 THEN 1 ELSE 0 END) AS sixes,
        SUM(CASE WHEN f.runs_off_bat = 0 AND f.is_batter_ball = 1 THEN 1 ELSE 0 END) AS dot_balls
    FROM fact_deliveries f
    GROUP BY f.match_id, f.season_key, f.innings_num, f.batting_team_id, f.striker_id
),
dismissals AS (
    SELECT
        f.match_id,
        f.season_key,
        f.innings_num,
        f.batting_team_id AS team_id,
        f.player_dismissed_id AS player_id,
        MAX(CASE WHEN f.wicket_type <> 'retired hurt' THEN 1 ELSE 0 END) AS is_dismissed,
        MAX(f.wicket_type) AS dismissal_kind
    FROM fact_deliveries f
    WHERE f.player_dismissed_id IS NOT NULL
    GROUP BY f.match_id, f.season_key, f.innings_num, f.batting_team_id, f.player_dismissed_id
),
all_innings_participants AS (
    SELECT match_id, season_key, innings_num, team_id, player_id FROM batter_balls
    UNION
    SELECT match_id, season_key, innings_num, team_id, player_id FROM dismissals
)
SELECT
    p.match_id,
    p.season_key,
    p.innings_num,
    p.team_id,
    p.player_id,
    NVL(b.runs_scored, 0) AS runs_scored,
    NVL(b.balls_faced, 0) AS balls_faced,
    NVL(b.fours, 0)       AS fours,
    NVL(b.sixes, 0)       AS sixes,
    NVL(b.dot_balls, 0)   AS dot_balls,
    NVL(d.is_dismissed, 0) AS is_dismissed,
    CASE WHEN NVL(d.is_dismissed, 0) = 0 THEN 1 ELSE 0 END AS is_not_out,
    d.dismissal_kind
FROM all_innings_participants p
LEFT JOIN batter_balls b
    ON p.match_id = b.match_id AND p.innings_num = b.innings_num AND p.player_id = b.player_id
LEFT JOIN dismissals d
    ON p.match_id = d.match_id AND p.innings_num = d.innings_num AND p.player_id = d.player_id;

-- ----------------------------------------------------------------------------
-- 2. Player-Season Batting Aggregates
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_season AS
WITH matches_per_season AS (
    SELECT player_id, season_key, COUNT(DISTINCT match_id) AS matches_played
    FROM fact_match_appearances
    GROUP BY player_id, season_key
)
SELECT
    b.player_id,
    dp.player_name,
    b.season_key,
    ds.season_year,
    NVL(m.matches_played, COUNT(DISTINCT b.match_id)) AS matches_played,
    COUNT(*)                                          AS innings_batted,
    SUM(b.is_not_out)                                 AS not_outs,
    SUM(b.is_dismissed)                               AS dismissals,
    SUM(b.runs_scored)                                AS runs,
    SUM(b.balls_faced)                                AS balls_faced,
    MAX(b.runs_scored)                                AS highest_score,
    ROUND(SUM(b.runs_scored) / NULLIF(SUM(b.is_dismissed), 0), 2) AS batting_avg,
    ROUND((SUM(b.runs_scored) * 100.0) / NULLIF(SUM(b.balls_faced), 0), 2) AS strike_rate,
    SUM(CASE WHEN b.runs_scored >= 100 THEN 1 ELSE 0 END) AS hundreds,
    SUM(CASE WHEN b.runs_scored BETWEEN 50 AND 99 THEN 1 ELSE 0 END) AS fifties,
    SUM(b.fours)                                      AS fours,
    SUM(b.sixes)                                      AS sixes,
    SUM(b.dot_balls)                                  AS dot_balls,
    ROUND(((SUM(b.fours) * 4 + SUM(b.sixes) * 6) * 100.0) / NULLIF(SUM(b.runs_scored), 0), 2) AS boundary_pct
FROM vw_batting_match_innings b
JOIN dim_player dp ON b.player_id = dp.player_id
JOIN dim_season ds ON b.season_key = ds.season_key
LEFT JOIN matches_per_season m ON b.player_id = m.player_id AND b.season_key = m.season_key
GROUP BY b.player_id, dp.player_name, b.season_key, ds.season_year, m.matches_played;

-- ----------------------------------------------------------------------------
-- 3. Career Batting Summary View
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_batting_career AS
WITH total_matches AS (
    SELECT player_id, COUNT(DISTINCT match_id) AS matches_played
    FROM fact_match_appearances
    GROUP BY player_id
)
SELECT
    b.player_id,
    dp.player_name,
    NVL(tm.matches_played, COUNT(DISTINCT b.match_id)) AS matches_played,
    COUNT(*)                                           AS innings_batted,
    SUM(b.is_not_out)                                  AS not_outs,
    SUM(b.is_dismissed)                                AS dismissals,
    SUM(b.runs_scored)                                 AS runs,
    SUM(b.balls_faced)                                 AS balls_faced,
    MAX(b.runs_scored)                                 AS highest_score,
    ROUND(SUM(b.runs_scored) / NULLIF(SUM(b.is_dismissed), 0), 2) AS batting_avg,
    ROUND((SUM(b.runs_scored) * 100.0) / NULLIF(SUM(b.balls_faced), 0), 2) AS strike_rate,
    SUM(CASE WHEN b.runs_scored >= 100 THEN 1 ELSE 0 END) AS hundreds,
    SUM(CASE WHEN b.runs_scored BETWEEN 50 AND 99 THEN 1 ELSE 0 END) AS fifties,
    SUM(b.fours)                                       AS fours,
    SUM(b.sixes)                                       AS sixes
FROM vw_batting_match_innings b
JOIN dim_player dp ON b.player_id = dp.player_id
LEFT JOIN total_matches tm ON b.player_id = tm.player_id
GROUP BY b.player_id, dp.player_name, tm.matches_played;

-- ----------------------------------------------------------------------------
-- 4. Player-Season Bowling Aggregates
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bowling_season AS
WITH bowling_match AS (
    SELECT
        f.match_id,
        f.season_key,
        f.innings_num,
        f.bowler_id AS player_id,
        SUM(f.is_legal_ball) AS legal_balls,
        SUM(f.runs_off_bat + f.wides + f.noballs) AS runs_conceded,
        SUM(f.is_bowler_wicket) AS wickets,
        SUM(CASE WHEN f.runs_off_bat = 0 AND f.wides = 0 AND f.noballs = 0 THEN 1 ELSE 0 END) AS dot_balls
    FROM fact_deliveries f
    GROUP BY f.match_id, f.season_key, f.innings_num, f.bowler_id
)
SELECT
    bm.player_id,
    dp.player_name,
    bm.season_key,
    ds.season_year,
    COUNT(*)                                                AS bowling_innings,
    SUM(bm.legal_balls)                                     AS legal_balls,
    TRUNC(SUM(bm.legal_balls) / 6) || '.' || MOD(SUM(bm.legal_balls), 6) AS overs_display,
    SUM(bm.runs_conceded)                                   AS runs_conceded,
    SUM(bm.wickets)                                         AS wickets,
    ROUND(SUM(bm.runs_conceded) / NULLIF(SUM(bm.legal_balls) / 6.0, 0), 2) AS economy_rate,
    ROUND(SUM(bm.runs_conceded) / NULLIF(SUM(bm.wickets), 0), 2)           AS bowling_avg,
    ROUND(SUM(bm.legal_balls) / NULLIF(SUM(bm.wickets), 0), 2)             AS bowling_sr,
    SUM(CASE WHEN bm.wickets >= 4 THEN 1 ELSE 0 END)                       AS four_wkt_hauls,
    SUM(bm.dot_balls)                                                      AS dot_balls
FROM bowling_match bm
JOIN dim_player dp ON bm.player_id = dp.player_id
JOIN dim_season ds ON bm.season_key = ds.season_key
GROUP BY bm.player_id, dp.player_name, bm.season_key, ds.season_year;

-- ----------------------------------------------------------------------------
-- 5. Career Bowling Summary View
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bowling_career AS
SELECT
    player_id,
    player_name,
    SUM(bowling_innings)                                         AS bowling_innings,
    SUM(legal_balls)                                             AS legal_balls,
    TRUNC(SUM(legal_balls) / 6) || '.' || MOD(SUM(legal_balls), 6) AS overs_display,
    SUM(runs_conceded)                                           AS runs_conceded,
    SUM(wickets)                                                 AS wickets,
    ROUND(SUM(runs_conceded) / NULLIF(SUM(legal_balls) / 6.0, 0), 2) AS economy_rate,
    ROUND(SUM(runs_conceded) / NULLIF(SUM(wickets), 0), 2)           AS bowling_avg,
    ROUND(SUM(legal_balls) / NULLIF(SUM(wickets), 0), 2)             AS bowling_sr,
    SUM(four_wkt_hauls)                                              AS four_wkt_hauls
FROM vw_bowling_season
GROUP BY player_id, player_name;

-- ----------------------------------------------------------------------------
-- 6. Phase-Wise Batting & Bowling Splits (Powerplay / Middle / Death)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_phase_splits AS
SELECT
    f.season_key,
    f.phase_name,
    f.striker_id AS player_id,
    'BATTING'    AS discipline,
    SUM(f.runs_off_bat) AS runs,
    SUM(f.is_batter_ball) AS balls,
    SUM(CASE WHEN f.player_dismissed_id = f.striker_id AND f.wicket_type <> 'retired hurt' THEN 1 ELSE 0 END) AS dismissals,
    ROUND((SUM(f.runs_off_bat) * 100.0) / NULLIF(SUM(f.is_batter_ball), 0), 2) AS strike_rate,
    CAST(NULL AS NUMBER(8,2)) AS economy_rate,
    CAST(NULL AS NUMBER(6))   AS wickets
FROM fact_deliveries f
GROUP BY f.season_key, f.phase_name, f.striker_id
UNION ALL
SELECT
    f.season_key,
    f.phase_name,
    f.bowler_id AS player_id,
    'BOWLING'   AS discipline,
    SUM(f.runs_off_bat + f.wides + f.noballs) AS runs,
    SUM(f.is_legal_ball) AS balls,
    CAST(NULL AS NUMBER(6)) AS dismissals,
    CAST(NULL AS NUMBER(8,2)) AS strike_rate,
    ROUND(SUM(f.runs_off_bat + f.wides + f.noballs) / NULLIF(SUM(f.is_legal_ball) / 6.0, 0), 2) AS economy_rate,
    SUM(f.is_bowler_wicket) AS wickets
FROM fact_deliveries f
GROUP BY f.season_key, f.phase_name, f.bowler_id;
