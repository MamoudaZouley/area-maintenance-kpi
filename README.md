# Area Maintenance Situations → Structured Database + KPI Report

This project parses an "area situations" text document, loads structured data into PostgreSQL, and generates KPI reports.

## Project Structure

```
.
├── data/
│   └── area_situations.txt    # Input document with area situations
├── sql/
│   ├── schema.sql             # PostgreSQL schema definition
│   └── kpi_report.sql         # SQL queries for KPI reports
├── reports/                   # Generated CSV reports (created automatically)
├── parse_area_situations.py   # Main Python script
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## Requirements

- Python 3.9+
- PostgreSQL 12+
- psycopg2-binary (Python package)

## Setup

### 1. Install PostgreSQL

Make sure PostgreSQL is installed and running on your system.

### 2. Create Database

```bash
createdb maintenance
```

Or using psql:
```sql
CREATE DATABASE maintenance;
```

### 3. Create Schema

Run the schema SQL file to create all tables:

```bash
psql -d maintenance -f sql/schema.sql
```

Or using psql:
```bash
psql -d maintenance
\i sql/schema.sql
```

### 4. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Database Connection

Edit `parse_area_situations.py` and update the `DB_CONFIG` dictionary if needed:

```python
DB_CONFIG = {
    "dbname": "maintenance",
    "user": "postgres",
    "password": "your_password",
    "host": "localhost",
    "port": 5432
}
```

## Usage

### Run the Python Script

```bash
python parse_area_situations.py
```

This will:
1. Parse the `data/area_situations.txt` file
2. Load data into PostgreSQL tables
3. Print KPI reports to console
4. Export KPI reports as CSV files in the `reports/` directory

### Run SQL Reports Directly

You can also run the SQL queries directly in PostgreSQL:

```bash
psql -d maintenance -f sql/kpi_report.sql
```

## Database Schema

### Tables

1. **areas**
   - `area_id` (SERIAL PRIMARY KEY)
   - `area_name` (TEXT UNIQUE NOT NULL)

2. **sites**
   - `site_id` (SERIAL PRIMARY KEY)
   - `site_name` (TEXT UNIQUE NOT NULL)
   - `area_id` (INT FK → areas.area_id)

3. **issues**
   - `issue_id` (SERIAL PRIMARY KEY)
   - `issue_type` (TEXT NOT NULL UNIQUE)
   - `details` (TEXT NULL)
   - `reported_relative` (TEXT NULL, e.g., "2 months ago")
   - `source_doc` (TEXT NOT NULL DEFAULT 'area situations')

4. **site_issues**
   - `site_id` (INT FK → sites.site_id)
   - `issue_id` (INT FK → issues.issue_id)
   - `created_at` (TIMESTAMP DEFAULT NOW())
   - PRIMARY KEY (site_id, issue_id)

### Issue Types

The following issue types are supported:
- `OFF_SERVICE`
- `PANELS_MISSING_OR_BROKEN`
- `LEAKING_TANK`
- `WATER_TAPS_BROKEN`
- `WATER_QUALITY_POOR`
- `CONTROLLER_ERROR`
- `SECURITY_GUARD_PROBLEM`
- `FENCE_MISSING`
- `OTHER_NOTE`

## KPI Reports

The script generates three KPI reports:

### KPI Report #1: Per Area Statistics
- Total sites mentioned per area
- Count of OFF_SERVICE issues
- Count of PANELS_MISSING_OR_BROKEN issues
- Count of LEAKING_TANK issues
- Count of WATER_TAPS_BROKEN issues

### KPI Report #2: Top 10 Most Problematic Sites
- Ranked by number of different issue types
- Shows site name, area, issue count, and list of issue types

### KPI Report #3: Urgent List
- Sites with urgent issues:
  - OFF_SERVICE
  - WATER_QUALITY_POOR
  - CONTROLLER_ERROR
- Includes details and reported time if available

## Input Document Format

The script expects `data/area_situations.txt` in the following format:

```
Area Name
Issue Type Header:
- Site Name 1
- Site Name 2

Another Issue Type:
- Site Name 3
```

Example:
```
Bermo area
Site off services:
- Bermo centre
- Naguida

Panels missing/broken Sites:
- Naguida
- Garin Mallam

leaking Tank:
- Toudou
```

The parser handles:
- Multiple areas
- Various issue type headers (case-insensitive)
- Inline notes and details
- Relative time references (e.g., "2 months ago")
- Duplicate site names (removes duplicates per area+issue combination)

## Output

- **Console**: Formatted KPI reports printed to stdout
- **CSV Files**: Three CSV files exported to `reports/` directory:
  - `kpi_report_1_per_area_YYYYMMDD_HHMMSS.csv`
  - `kpi_report_2_top_problematic_YYYYMMDD_HHMMSS.csv`
  - `kpi_report_3_urgent_list_YYYYMMDD_HHMMSS.csv`

## Notes

- The script uses UPSERT behavior (ON CONFLICT DO NOTHING) so it can be safely rerun without creating duplicates
- Site names are normalized (trimmed, case preserved)
- Area names are normalized (removes "area" suffix if present)
- Duplicate sites within the same area+issue combination are automatically removed

## Troubleshooting

### Database Connection Error
- Verify PostgreSQL is running: `sudo systemctl status postgresql`
- Check database credentials in `DB_CONFIG`
- Ensure database exists: `psql -l | grep maintenance`

### File Not Found Error
- Ensure `data/area_situations.txt` exists
- Check file path is correct

### Import Errors
- Verify all dependencies are installed: `pip install -r requirements.txt`
- Check Python version: `python --version` (should be 3.9+)
