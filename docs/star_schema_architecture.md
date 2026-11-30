# Star Schema Architecture & Data Model

## 1. Design Philosophy & Grain Declaration

The analytical warehouse follows a Kimball Star Schema optimized for **Oracle Database**, **DuckDB/Parquet**, and **Power BI Direct/Import Star Relationships**:

- **Primary Fact Grain (`FACT_DELIVERIES`)**: **One row per delivery** (including wides and no-balls) within a regular IPL innings (`innings_num IN (1, 2)`). Super Overs (`innings_num > 2`) are tagged `is_super_over = 1` in staging and excluded from the core analytical fact table (`FACT_DELIVERIES`) so career aggregates align with official IPL records.
- **Bridge / Participation Grain (`FACT_MATCH_APPEARANCES`)**: **One row per `(match_id, player_id)`** derived from Cricsheet `info,player` match XIs, ensuring `Matches Played (MAT)` is exact even for specialist bowlers or batters who never faced a ball or bowled an over in a match.
- **Aggregate Marts (`AGG_PLAYER_SEASON_BATTING`, `AGG_PLAYER_SEASON_BOWLING`)**: Pre-aggregated season-player summary tables materialized for sub-second Power BI card rendering and SQL audit parity.

---

## 2. Entity-Relationship (Star Schema) Diagram

```mermaid
erDiagram
    DIM_SEASON ||--o{ DIM_MATCH : "hosts"
    DIM_VENUE ||--o{ DIM_MATCH : "location"
    DIM_TEAM ||--o{ DIM_MATCH : "team_1 / team_2 / winner"
    DIM_MATCH ||--o{ FACT_DELIVERIES : "contains"
    DIM_MATCH ||--o{ FACT_MATCH_APPEARANCES : "playing_xi"
    DIM_PLAYER ||--o{ FACT_MATCH_APPEARANCES : "appears_in"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "striker"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "non_striker"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "bowler"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "player_dismissed"
    DIM_TEAM ||--o{ FACT_DELIVERIES : "batting_team / bowling_team"

    DIM_SEASON {
        varchar2 season_key PK
        number season_year
        varchar2 era_label
        number total_matches
    }

    DIM_TEAM {
        number team_id PK
        varchar2 canonical_team_name
        varchar2 team_short_code
        varchar2 raw_team_names
        number is_active_franchise
    }

    DIM_VENUE {
        varchar2 venue_id PK
        varchar2 venue_name
        varchar2 city
    }

    DIM_PLAYER {
        varchar2 player_id PK
        varchar2 player_name
        varchar2 primary_role_inferred
        varchar2 debut_season
        varchar2 latest_season
    }

    DIM_MATCH {
        number match_id PK
        varchar2 season_key FK
        date match_date
        varchar2 venue_id FK
        number team1_id FK
        number team2_id FK
        number toss_winner_id FK
        varchar2 toss_decision
        number winner_team_id FK
        varchar2 result_type
        number win_margin
        varchar2 player_of_match_id FK
    }

    FACT_MATCH_APPEARANCES {
        number match_id PK
        varchar2 player_id PK
        number team_id FK
        varchar2 season_key FK
    }

    FACT_DELIVERIES {
        number delivery_sk PK
        number match_id FK
        varchar2 season_key FK
        number innings_num
        number over_num
        number ball_in_over
        varchar2 phase_name
        number batting_team_id FK
        number bowling_team_id FK
        varchar2 striker_id FK
        varchar2 non_striker_id FK
        varchar2 bowler_id FK
        number runs_off_bat
        number extras
        number wides
        number noballs
        number byes
        number legbyes
        number penalty
        number is_legal_ball
        number is_batter_ball
        number is_non_boundary
        varchar2 wicket_type
        varchar2 player_dismissed_id FK
        number is_bowler_wicket
    }
```

---

## 3. Slowly Changing & Edge-Case Modeling Decisions

1. **Canonical Player Key (`player_id`)**: Uses Cricsheet's 8-character hexadecimal registry key (e.g. `ba607b88` for `V Kohli`) instead of raw player strings, preventing name-collision bugs.
2. **Franchise Rebrands (`DIM_TEAM`)**: Historical team strings (e.g., `Delhi Daredevils`, `Kings XI Punjab`, `Royal Challengers Bangalore`) map to a stable `canonical_team_id` while retaining `raw_team_name` for historical auditability.
3. **Role-Playing Player Dimension**: In Power BI, `FACT_DELIVERIES` connects with an active relationship to `DIM_PLAYER[player_id]` on `striker_id`, and inactive relationships on `bowler_id`, `non_striker_id`, and `player_dismissed_id` activated via `USERELATIONSHIP()` in DAX (with dedicated `AGG_PLAYER_SEASON_BATTING` / `AGG_PLAYER_SEASON_BOWLING` views for clean multi-role player cards without ambiguity).
