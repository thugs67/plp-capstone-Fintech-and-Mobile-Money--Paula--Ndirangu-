-- Query 1 (GROUP BY + HAVING): High-Activity Sectors (>=5 Deals & >$1M Capital)
SELECT
            COALESCE("industry", 'Unknown') AS sector,
            COUNT(deal_id) AS deal_count,
            ROUND(SUM("funding_stage"), 2) AS total_capital_usd,
            ROUND(AVG("funding_stage"), 2) AS avg_ticket_usd,
            SUM(CASE WHEN is_amount_outlier = 1 THEN 1 ELSE 0 END) AS mega_deal_count
        FROM funding_deals
        WHERE "funding_stage" IS NOT NULL
        GROUP BY COALESCE("industry", 'Unknown')
        HAVING COUNT(deal_id) >= 5
           AND SUM("funding_stage") > 1000000
        ORDER BY total_capital_usd DESC;

-- Query 2 (INNER JOIN): Deals Outperforming Their Stage Average by >=1.5x
WITH stage_benchmarks AS (
            SELECT
                COALESCE("funding_stage", 'Unknown') AS funding_stage,
                COUNT(deal_id) AS stage_deal_count,
                ROUND(AVG("funding_stage"), 2) AS stage_avg_amount
            FROM funding_deals
            WHERE "funding_stage" IS NOT NULL
            GROUP BY COALESCE("funding_stage", 'Unknown')
        )
        SELECT
            f.deal_id,
            f."company_name" AS company,
            COALESCE(f."industry", 'Unknown') AS sector,
            sb.funding_stage,
            ROUND(f."funding_stage", 2) AS deal_amount_usd,
            sb.stage_avg_amount AS stage_avg_usd,
            ROUND(f."funding_stage" / NULLIF(sb.stage_avg_amount, 0), 2) AS multiple_of_stage_avg
        FROM funding_deals f
        INNER JOIN stage_benchmarks sb
            ON COALESCE(f."funding_stage", 'Unknown') = sb.funding_stage
        WHERE f."funding_stage" >= 1.5 * sb.stage_avg_amount
        ORDER BY multiple_of_stage_avg DESC, f."funding_stage" DESC
        LIMIT 20;

-- Query 3 (Window Function — DENSE_RANK & Partition Share): Top 3 Deals per Sector
WITH ranked_sector_deals AS (
            SELECT
                deal_id,
                "company_name" AS company,
                COALESCE("industry", 'Unknown') AS sector,
                COALESCE("funding_stage", 'Unknown') AS funding_stage,
                ROUND("funding_stage", 2) AS amount_raised_usd,
                DENSE_RANK() OVER (
                    PARTITION BY COALESCE("industry", 'Unknown')
                    ORDER BY "funding_stage" DESC
                ) AS sector_rank,
                ROUND(
                    100.0 * "funding_stage" / NULLIF(
                        SUM("funding_stage") OVER (PARTITION BY COALESCE("industry", 'Unknown')), 0
                    ),
                    2
                ) AS pct_of_sector_capital
            FROM funding_deals
            WHERE "funding_stage" IS NOT NULL
        )
        SELECT *
        FROM ranked_sector_deals
        WHERE sector_rank <= 3
        ORDER BY sector ASC, sector_rank ASC;

-- Query 4 (Window Function — LAG & Cumulative SUM): Annual Capital & YoY Growth
WITH annual_funding AS (
            SELECT
                "funding_date_year" AS funding_year,
                COUNT(deal_id) AS deals_closed,
                ROUND(SUM("funding_stage"), 2) AS annual_capital_usd,
                ROUND(AVG("funding_stage"), 2) AS avg_deal_size_usd
            FROM funding_deals
            WHERE "funding_date_year" IS NOT NULL
              AND "funding_stage" IS NOT NULL
            GROUP BY "funding_date_year"
        )
        SELECT
            funding_year,
            deals_closed,
            annual_capital_usd,
            avg_deal_size_usd,
            LAG(annual_capital_usd) OVER (ORDER BY funding_year) AS prev_year_capital_usd,
            ROUND(
                100.0 * (annual_capital_usd - LAG(annual_capital_usd) OVER (ORDER BY funding_year))
                / NULLIF(LAG(annual_capital_usd) OVER (ORDER BY funding_year), 0),
                2
            ) AS yoy_capital_growth_pct,
            ROUND(
                SUM(annual_capital_usd) OVER (
                    ORDER BY funding_year ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ),
                2
            ) AS cumulative_capital_usd
        FROM annual_funding
        ORDER BY funding_year ASC;

-- Query 5 (CASE Segmentation + HAVING): Regional Market Deal-Size Tier Breakdown
SELECT
            COALESCE("country", 'Unknown') AS market,
            COUNT(deal_id) AS total_deals,
            SUM(CASE WHEN "funding_stage" < 500000 THEN 1 ELSE 0 END) AS micro_under_500k,
            SUM(CASE WHEN "funding_stage" BETWEEN 500000 AND 5000000 THEN 1 ELSE 0 END) AS early_500k_to_5m,
            SUM(CASE WHEN "funding_stage" > 5000000 THEN 1 ELSE 0 END) AS growth_over_5m,
            ROUND(SUM("funding_stage"), 2) AS total_capital_usd
        FROM funding_deals
        WHERE "funding_stage" IS NOT NULL
        GROUP BY COALESCE("country", 'Unknown')
        HAVING COUNT(deal_id) >= 2
        ORDER BY total_capital_usd DESC;

-- Query 6 (Window Function — NTILE Quartiles): Deal-Size Quartile Concentration
WITH deal_quartiles AS (
            SELECT
                deal_id,
                "funding_stage" AS amount_raised,
                NTILE(4) OVER (ORDER BY "funding_stage" ASC) AS quartile
            FROM funding_deals
            WHERE "funding_stage" IS NOT NULL
        )
        SELECT
            quartile,
            COUNT(deal_id) AS deals_in_quartile,
            ROUND(MIN(amount_raised), 2) AS min_ticket_usd,
            ROUND(MAX(amount_raised), 2) AS max_ticket_usd,
            ROUND(SUM(amount_raised), 2) AS quartile_capital_usd,
            ROUND(
                100.0 * SUM(amount_raised) / NULLIF(SUM(SUM(amount_raised)) OVER (), 0),
                2
            ) AS share_of_total_capital_pct
        FROM deal_quartiles
        GROUP BY quartile
        ORDER BY quartile ASC;

