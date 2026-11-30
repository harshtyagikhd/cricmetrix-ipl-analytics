-- ============================================================================
-- File:        02_staging_and_load.sql
-- Purpose:     Oracle Staging Tables, SQL*Loader Control Template, & MERGE Upserts
-- Notes:       Supports idempotent incremental loads after each IPL matchday.
-- ============================================================================

-- Staging table mirroring data/processed/dim_player.csv
CREATE TABLE stg_dim_player (
    player_id               VARCHAR2(16),
    player_name             VARCHAR2(100),
    primary_role_inferred   VARCHAR2(30),
    debut_season            VARCHAR2(16),
    latest_season           VARCHAR2(16)
);

-- Staging table mirroring data/processed/fact_deliveries.csv
CREATE TABLE stg_fact_deliveries (
    match_id            NUMBER(12),
    season_key          VARCHAR2(16),
    innings_num         NUMBER(2),
    over_num            NUMBER(2),
    ball_in_over        NUMBER(2),
    phase_name          VARCHAR2(15),
    batting_team_id     NUMBER(6),
    bowling_team_id     NUMBER(6),
    striker_id          VARCHAR2(16),
    non_striker_id      VARCHAR2(16),
    bowler_id           VARCHAR2(16),
    runs_off_bat        NUMBER(2),
    extras              NUMBER(2),
    wides               NUMBER(2),
    noballs             NUMBER(2),
    byes                NUMBER(2),
    legbyes             NUMBER(2),
    penalty             NUMBER(2),
    is_legal_ball       NUMBER(1),
    is_batter_ball      NUMBER(1),
    is_non_boundary     NUMBER(1),
    wicket_type         VARCHAR2(30),
    player_dismissed_id VARCHAR2(16),
    is_bowler_wicket    NUMBER(1)
);

/*
-- ============================================================================
-- SQL*Loader Control File Reference: load_fact_deliveries.ctl
-- Run: sqlldr userid=ipl_user/password@ORCLPDB1 control=load_fact_deliveries.ctl direct=true
-- ============================================================================
OPTIONS (SKIP=1, ERRORS=50, DIRECT=TRUE)
LOAD DATA
CHARACTERSET UTF8
INFILE 'data/processed/fact_deliveries.csv'
BADFILE 'logs/fact_deliveries.bad'
DISCARDFILE 'logs/fact_deliveries.dsc'
TRUNCATE INTO TABLE stg_fact_deliveries
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    match_id,
    season_key,
    innings_num,
    over_num,
    ball_in_over,
    phase_name,
    batting_team_id,
    bowling_team_id,
    striker_id,
    non_striker_id,
    bowler_id,
    runs_off_bat,
    extras,
    wides,
    noballs,
    byes,
    legbyes,
    penalty,
    is_legal_ball,
    is_batter_ball,
    is_non_boundary,
    wicket_type,
    player_dismissed_id,
    is_bowler_wicket
)
*/

-- ----------------------------------------------------------------------------
-- Idempotent MERGE for DIM_PLAYER
-- ----------------------------------------------------------------------------
MERGE INTO dim_player tgt
USING stg_dim_player src
ON (tgt.player_id = src.player_id)
WHEN MATCHED THEN
    UPDATE SET
        tgt.player_name           = src.player_name,
        tgt.primary_role_inferred = src.primary_role_inferred,
        tgt.debut_season          = src.debut_season,
        tgt.latest_season         = src.latest_season
WHEN NOT MATCHED THEN
    INSERT (player_id, player_name, primary_role_inferred, debut_season, latest_season)
    VALUES (src.player_id, src.player_name, src.primary_role_inferred, src.debut_season, src.latest_season);

-- ----------------------------------------------------------------------------
-- Incremental Load into FACT_DELIVERIES (Delete-and-Insert per match_id batch)
-- ----------------------------------------------------------------------------
DELETE FROM fact_deliveries
WHERE match_id IN (SELECT DISTINCT match_id FROM stg_fact_deliveries);

INSERT INTO fact_deliveries (
    match_id, season_key, innings_num, over_num, ball_in_over, phase_name,
    batting_team_id, bowling_team_id, striker_id, non_striker_id, bowler_id,
    runs_off_bat, extras, wides, noballs, byes, legbyes, penalty,
    is_legal_ball, is_batter_ball, is_non_boundary,
    wicket_type, player_dismissed_id, is_bowler_wicket
)
SELECT
    match_id, season_key, innings_num, over_num, ball_in_over, phase_name,
    batting_team_id, bowling_team_id, striker_id, non_striker_id, bowler_id,
    NVL(runs_off_bat, 0), NVL(extras, 0), NVL(wides, 0), NVL(noballs, 0),
    NVL(byes, 0), NVL(legbyes, 0), NVL(penalty, 0),
    is_legal_ball, is_batter_ball, NVL(is_non_boundary, 0),
    wicket_type, player_dismissed_id, NVL(is_bowler_wicket, 0)
FROM stg_fact_deliveries
WHERE innings_num IN (1, 2);

COMMIT;
