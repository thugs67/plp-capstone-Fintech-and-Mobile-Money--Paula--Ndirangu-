1. Business Problem

Private startup and SME funding decisions frequently rely on unadjusted market averages that are heavily distorted by upper-tail mega-rounds and inconsistent reporting. Without stage- and sector-adjusted benchmarks, investment committees and ecosystem analysts risk:

Valuation Anchor Distortion: Over-estimating typical check sizes when upper-decile outliers pull arithmetic means far above median deal tickets.

Misaligned Capital Allocation: Applying uniform funding caps across early-stage discovery rounds (Pre-Seed/Seed) and capital-intensive expansion rounds (Series A+), or across asset-heavy vs. software verticals.

Data Hygiene & Lineage Gaps: Drawing conclusions from raw funding logs containing disguised nulls (N/A, Undisclosed, -), abbreviated currency strings (K, M, B), duplicate entries, and fragmented category labels.

Objective: Build an end-to-end, audit-verified Python and SQLite analytics pipeline on Business Funding.csv to quantify capital concentration, test statistical differences across funding stages and sectors, and deliver self-service executive reporting artifacts.

2. Key FindingsSteep Power-Law Skew Demands Median Benchmarking: Arithmetic mean deal sizes are substantially inflated by upper-fence IQR outlier rounds (is_amount_outlier = 1). Evaluating deals against the 50th-percentile median ($P_{50}$) and interquartile range (IQR) provides an unbiased baseline for deal screening.Statistically Significant Stage Progression ($p < 0.05$): Non-parametric Kruskal-Wallis H and Mann-Whitney U hypothesis tests confirm that Series A+ and Growth rounds command a statistically significant median ticket lift over Pre-Seed, Seed, and Grant rounds.Sector-Specific Capital Intensity ($p < 0.05$): Chi-Square tests of independence across top industry verticals and deal-size tiers (Micro <$500K, Seed/Early $500K–$5M, Growth/Mega >$5M) show that ticket-tier distribution depends significantly on sector—requiring sector-normalized screening multiples (implemented in sql/queries.sql).Six-Dimension Quality Governance Eliminates Reporting Drift: Normalizing currency suffixes, unifying Title Case categoricals, removing exact duplicates, and isolating undisclosed records achieved 100% schema and primary-key integrity (deal_id) in data/business_funding.db.

3. Tools & Tech Stack

Data Engineering & Auditing: Python 3.11+, pandas, numpy

Relational Warehouse & Querying: sqlite3 (SQLite 3 with indexed tables, views, CTEs, GROUP BY ... HAVING, INNER/LEFT JOIN, and window functions DENSE_RANK, LAG, NTILE, SUM() OVER)

Statistical Testing: scipy.stats (Kruskal-Wallis H-test, Mann-Whitney U test, Chi-Square test of independence)

BI, Visualization & Stakeholder Reporting: Looker Studio (interactive dashboard), matplotlib, openpyxl (filterable multi-tab Excel workbook), Jupyter Notebooks / Google Colab

4. Repository Structure

├── data/
│   ├── Business Funding.csv           # Raw input dataset (< 50 MB)
│   ├── business_funding_clean.csv     # Standardized, deduplicated dataset
│   ├── business_funding.db            # Indexed SQLite warehouse (funding_deals & audit tables)
│   └── README.md                      # Data provenance, schema dictionary & Ethics/Privacy statement
├── notebooks/
│   ├── 01_cleaning.ipynb              # Six-dimension quality audit, cleaning log & SQLite loading
│   └── 03_analysis.ipynb              # SQL execution (pd.read_sql), KPI scorecard & hypothesis tests
├── sql/
│   └── queries.sql                    # 6 commented analytical SQL queries (JOIN, HAVING, Window functions)
├── src/
│   ├── 01_cleaning.py                 # Standalone script for 6-dimension audit, cleaning & SQLite load
│   ├── setup_sql.py                   # Explicit DDL schema setup, indexes, views & integrity checks
│   ├── 02_eda.py                      # Univariate, bivariate & segmentation analysis + EDA charts
│   ├── 03_analysis.py                 # Standalone SQL runner, KPI scorecard & statistical test suite
│   └── build_reports.py               # Generates reports/dashboard.png & stakeholder_summary.xlsx
├── reports/
│   ├── dashboard.png                  # 4-panel executive summary dashboard preview
│   ├── executive_summary.pdf          # 1–2 page executive brief (Big Idea, findings, impact, limits)
│   ├── visual_report.pdf              # Technical & visual analytics report
│   ├── slides.pdf                     # 8-slide executive presentation deck
│   ├── stakeholder_summary.xlsx       # Filter-ready Excel summary workbook for business users
│   └── eda_charts/                    # Supporting univariate, bivariate & segmentation PNGs
├── requirements.txt                   # Python dependencies
└── README.md                          # Project overview, setup instructions & dashboard link


5. How to Run

Step 1: Clone & Install Dependencies

git clone https://github.com/thugs67/plp-capstone-Fintech-and-Mobile-Money--Paula--Ndirangu-.git
cd plp-capstone-Fintech-and-Mobile-Money--Paula--Ndirangu-
pip install -r requirements.txt


Step 2: Execute the Cleaning, Audit & SQLite Pipeline

Ensure data/Business Funding.csv is placed in data/, then run:

# 1. Run 6-dimension data quality audit, clean data, and load SQLite
python src/01_cleaning.py

# 2. Apply explicit SQL constraints, indexes, and analytical views
python src/setup_sql.py

# 3. Run structured EDA (univariate, bivariate & segmentation charts)
python src/02_eda.py

# 4. Execute SQL queries, KPI scorecard, and statistical hypothesis tests
python src/03_analysis.py

# 5. Build executive dashboard PNG and filterable stakeholder Excel workbook
python src/build_reports.py


Step 3: Interactive Exploration (Looker Studio, Jupyter & Excel)

Explore the live interactive dashboard in Looker Studio using the link in Section 6 below.

Open notebooks/01_cleaning.ipynb and notebooks/03_analysis.ipynb in JupyterLab, VS Code, or Google Colab to inspect interactive tables and statistical test outputs.

Open reports/stakeholder_summary.xlsx in Microsoft Excel or Google Sheets to filter deals by Sector, Funding Stage, Market, or Ticket-Size Tier.

6. Executive Dashboard

Live Interactive Dashboard (Looker Studio): Open Business Funding Executive Dashboard

Static Repository Preview: reports/dashboard.png

Interactive Stakeholder Workbook: reports/stakeholder_summary.xlsx

7. Author Details

Author: Paula Ndirangu

Role: Data Analyst / Business Intelligence Portfolio Project

Location: Nairobi, Kenya

Contact: ndirangupaula@gmail.com | GitHub Repository

Date: December 2026
