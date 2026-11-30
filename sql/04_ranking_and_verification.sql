-- ============================================================================
-- File:        04_ranking_and_verification.sql
-- Purpose:     SQL Window Rankings (Ties-Aware) & 5-Player Official Stat Audit
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Season Batting Leaderboard (Orange Cap Race) with DENSE_RANK & Tie-Breakers
--    Demonstrates both tied rank (DENSE_RANK) and deterministic tie-break (RANK)
-- ----------------------------------------------------------------------------
SELECT
    season_year,
    player_name,
    matches_played,
    innings_batted,
    not_outs,
    runs,
    balls_faced,
    batting_avg,
    strike_rate,
    hundreds,
    fifties,
    DENSE_RANK() OVER (
        PARTITION BY season_key
        ORDER BY runs DESC
    ) AS runs_dense_rank,
    RANK() OVER (
        PARTITION BY season_key
        ORDER BY runs DESC, strike_rate DESC NULLS LAST, batting_avg DESC NULLS LAST
    ) AS tie_broken_rank
FROM vw_batting_season
WHERE balls_faced >= 100
ORDER BY season_year DESC, tie_broken_rank ASC;

-- ----------------------------------------------------------------------------
-- 2. Season Bowling Leaderboard (Purple Cap Race) with Qualification Filter
-- ----------------------------------------------------------------------------
SELECT
    season_year,
    player_name,
    bowling_innings,
    overs_display,
    runs_conceded,
    wickets,
    economy_rate,
    bowling_avg,
    bowling_sr,
    DENSE_RANK() OVER (
        PARTITION BY season_key
        ORDER BY wickets DESC
    ) AS wickets_dense_rank,
    RANK() OVER (
        PARTITION BY season_key
        ORDER BY wickets DESC, economy_rate ASC NULLS LAST, bowling_sr ASC NULLS LAST
    ) AS tie_broken_rank
FROM vw_bowling_season
WHERE legal_balls >= 120
ORDER BY season_year DESC, tie_broken_rank ASC;

-- ----------------------------------------------------------------------------
-- 3. 5-Player Official Reconciliation Audit Query
--    Targets: V Kohli, RG Sharma, MS Dhoni, DA Warner, JJ Bumrah
-- ----------------------------------------------------------------------------
SELECT
    c.player_id,
    c.player_name,
    c.matches_played,
    c.innings_batted,
    c.not_outs,
    c.runs,
    c.balls_faced,
    c.batting_avg,
    c.strike_rate,
    c.highest_score,
    c.hundreds,
    c.fifties,
    NVL(bw.wickets, 0)       AS career_wickets,
    bw.economy_rate          AS career_economy,
    bw.bowling_avg           AS career_bowl_avg
FROM vw_batting_career c
LEFT JOIN vw_bowling_career bw
    ON c.player_id = bw.player_id
WHERE c.player_name IN (
    'V Kohli',
    'RG Sharma',
    'MS Dhoni',
    'DA Warner',
    'JJ Bumrah'
)
ORDER BY c.runs DESC;
