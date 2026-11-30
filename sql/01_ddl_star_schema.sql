-- ============================================================================
-- File:        01_ddl_star_schema.sql
-- Purpose:     Oracle 19c/21c Star Schema DDL for IPL Player Performance Analytics
-- Author:      Data Engineering & BI Architecture
-- Notes:       - Grain of FACT_DELIVERIES: 1 row per delivery in regular innings (1, 2)
--              - Super Overs (innings_num > 2) excluded from FACT_DELIVERIES
--              - All division denominators guarded in downstream views
-- ============================================================================

-- Clean teardown (idempotent re-runs in non-production environments)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_DELIVERIES',
            'FACT_MATCH_APPEARANCES',
            'DIM_MATCH',
            'DIM_PLAYER',
            'DIM_VENUE',
            'DIM_TEAM',
            'DIM_SEASON'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- ----------------------------------------------------------------------------
-- 1. Dimension: DIM_SEASON
-- ----------------------------------------------------------------------------
CREATE TABLE dim_season (
    season_key          VARCHAR2(16)    NOT NULL,
    season_year         NUMBER(4)       NOT NULL,
    era_label           VARCHAR2(30)    NOT NULL,
    total_matches       NUMBER(5)       DEFAULT 0 NOT NULL,
    CONSTRAINT pk_dim_season PRIMARY KEY (season_key),
    CONSTRAINT chk_season_year CHECK (season_year BETWEEN 2008 AND 2035)
);

-- ----------------------------------------------------------------------------
-- 2. Dimension: DIM_TEAM (Canonicalized Franchises)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_team (
    team_id             NUMBER(6)       NOT NULL,
    canonical_team_name VARCHAR2(80)    NOT NULL,
    team_short_code     VARCHAR2(10)    NOT NULL,
    is_active_franchise NUMBER(1)       DEFAULT 1 NOT NULL,
    CONSTRAINT pk_dim_team PRIMARY KEY (team_id),
    CONSTRAINT uq_dim_team_name UNIQUE (canonical_team_name),
    CONSTRAINT chk_team_active CHECK (is_active_franchise IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 3. Dimension: DIM_VENUE
-- ----------------------------------------------------------------------------
CREATE TABLE dim_venue (
    venue_id            VARCHAR2(32)    NOT NULL,
    venue_name          VARCHAR2(150)   NOT NULL,
    city                VARCHAR2(80),
    CONSTRAINT pk_dim_venue PRIMARY KEY (venue_id)
);

-- ----------------------------------------------------------------------------
-- 4. Dimension: DIM_PLAYER (Keyed by Cricsheet Registry ID)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_player (
    player_id               VARCHAR2(16)    NOT NULL,
    player_name             VARCHAR2(100)   NOT NULL,
    primary_role_inferred   VARCHAR2(30)    NOT NULL,
    debut_season            VARCHAR2(16),
    latest_season           VARCHAR2(16),
    CONSTRAINT pk_dim_player PRIMARY KEY (player_id)
);

CREATE INDEX ix_dim_player_name ON dim_player (player_name);

-- ----------------------------------------------------------------------------
-- 5. Dimension: DIM_MATCH
-- ----------------------------------------------------------------------------
CREATE TABLE dim_match (
    match_id            NUMBER(12)      NOT NULL,
    season_key          VARCHAR2(16)    NOT NULL,
    match_date          DATE            NOT NULL,
    venue_id            VARCHAR2(32)    NOT NULL,
    team1_id            NUMBER(6)       NOT NULL,
    team2_id            NUMBER(6)       NOT NULL,
    toss_winner_id      NUMBER(6),
    toss_decision       VARCHAR2(10),
    winner_team_id      NUMBER(6),
    result_type         VARCHAR2(20)    NOT NULL, -- 'runs', 'wickets', 'tie', 'no result'
    win_margin          NUMBER(5),
    player_of_match_id  VARCHAR2(16),
    CONSTRAINT pk_dim_match PRIMARY KEY (match_id),
    CONSTRAINT fk_match_season FOREIGN KEY (season_key) REFERENCES dim_season (season_key),
    CONSTRAINT fk_match_venue FOREIGN KEY (venue_id) REFERENCES dim_venue (venue_id),
    CONSTRAINT fk_match_team1 FOREIGN KEY (team1_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_team2 FOREIGN KEY (team2_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_toss FOREIGN KEY (toss_winner_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_winner FOREIGN KEY (winner_team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_match_pom FOREIGN KEY (player_of_match_id) REFERENCES dim_player (player_id)
);

CREATE INDEX ix_dim_match_season ON dim_match (season_key);
CREATE INDEX ix_dim_match_date ON dim_match (match_date);

-- ----------------------------------------------------------------------------
-- 6. Bridge Fact: FACT_MATCH_APPEARANCES (Exact Playing XI Participation)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_match_appearances (
    match_id            NUMBER(12)      NOT NULL,
    player_id           VARCHAR2(16)    NOT NULL,
    team_id             NUMBER(6)       NOT NULL,
    season_key          VARCHAR2(16)    NOT NULL,
    CONSTRAINT pk_fact_appearances PRIMARY KEY (match_id, player_id),
    CONSTRAINT fk_app_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_app_player FOREIGN KEY (player_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_app_team FOREIGN KEY (team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_app_season FOREIGN KEY (season_key) REFERENCES dim_season (season_key)
);

CREATE INDEX ix_fact_app_player_season ON fact_match_appearances (player_id, season_key);

-- ----------------------------------------------------------------------------
-- 7. Core Fact: FACT_DELIVERIES (Ball-by-Ball Regular Innings Grain)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_deliveries (
    delivery_sk         NUMBER(14)      GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    match_id            NUMBER(12)      NOT NULL,
    season_key          VARCHAR2(16)    NOT NULL,
    innings_num         NUMBER(2)       NOT NULL,
    over_num            NUMBER(2)       NOT NULL,
    ball_in_over        NUMBER(2)       NOT NULL,
    phase_name          VARCHAR2(15)    NOT NULL,
    batting_team_id     NUMBER(6)       NOT NULL,
    bowling_team_id     NUMBER(6)       NOT NULL,
    striker_id          VARCHAR2(16)    NOT NULL,
    non_striker_id      VARCHAR2(16)    NOT NULL,
    bowler_id           VARCHAR2(16)    NOT NULL,
    runs_off_bat        NUMBER(2)       DEFAULT 0 NOT NULL,
    extras              NUMBER(2)       DEFAULT 0 NOT NULL,
    wides               NUMBER(2)       DEFAULT 0 NOT NULL,
    noballs             NUMBER(2)       DEFAULT 0 NOT NULL,
    byes                NUMBER(2)       DEFAULT 0 NOT NULL,
    legbyes             NUMBER(2)       DEFAULT 0 NOT NULL,
    penalty             NUMBER(2)       DEFAULT 0 NOT NULL,
    is_legal_ball       NUMBER(1)       NOT NULL,
    is_batter_ball      NUMBER(1)       NOT NULL,
    is_non_boundary     NUMBER(1)       DEFAULT 0 NOT NULL,
    wicket_type         VARCHAR2(30),
    player_dismissed_id VARCHAR2(16),
    is_bowler_wicket    NUMBER(1)       DEFAULT 0 NOT NULL,
    CONSTRAINT pk_fact_deliveries PRIMARY KEY (delivery_sk),
    CONSTRAINT fk_del_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_del_season FOREIGN KEY (season_key) REFERENCES dim_season (season_key),
    CONSTRAINT fk_del_bat_team FOREIGN KEY (batting_team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_del_bowl_team FOREIGN KEY (bowling_team_id) REFERENCES dim_team (team_id),
    CONSTRAINT fk_del_striker FOREIGN KEY (striker_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_del_non_striker FOREIGN KEY (non_striker_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_del_bowler FOREIGN KEY (bowler_id) REFERENCES dim_player (player_id),
    CONSTRAINT fk_del_dismissed FOREIGN KEY (player_dismissed_id) REFERENCES dim_player (player_id),
    CONSTRAINT chk_del_innings CHECK (innings_num IN (1, 2)),
    CONSTRAINT chk_del_over CHECK (over_num BETWEEN 0 AND 19),
    CONSTRAINT chk_del_phase CHECK (phase_name IN ('Powerplay', 'Middle', 'Death')),
    CONSTRAINT chk_del_flags CHECK (
        is_legal_ball IN (0, 1) AND
        is_batter_ball IN (0, 1) AND
        is_non_boundary IN (0, 1) AND
        is_bowler_wicket IN (0, 1)
    )
);

CREATE INDEX ix_fact_del_striker_season ON fact_deliveries (striker_id, season_key);
CREATE INDEX ix_fact_del_bowler_season ON fact_deliveries (bowler_id, season_key);
CREATE INDEX ix_fact_del_dismissed ON fact_deliveries (player_dismissed_id);
CREATE INDEX ix_fact_del_match_inn ON fact_deliveries (match_id, innings_num, over_num);
