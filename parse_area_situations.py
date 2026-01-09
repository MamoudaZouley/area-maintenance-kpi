#!/usr/bin/env python3
"""
Parse area situations document and load into PostgreSQL database.
Generates KPI reports per area, top problematic sites, and urgent issues.
"""

import psycopg2
import re
import csv
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional

# Database configuration
DB_CONFIG = {
    "dbname": "maintenance",
    "user": "postgres",
    "password": "mot_de_passe",
    "host": "localhost",
    "port": 5432
}

# Issue type mapping - maps document keywords to standardized issue types
ISSUE_MAP = {
    "off service": "OFF_SERVICE",
    "panels missing": "PANELS_MISSING_OR_BROKEN",
    "panels broken": "PANELS_MISSING_OR_BROKEN",
    "leaking tank": "LEAKING_TANK",
    "water taps broken": "WATER_TAPS_BROKEN",
    "taps broken": "WATER_TAPS_BROKEN",
    "poor water quality": "WATER_QUALITY_POOR",
    "water quality": "WATER_QUALITY_POOR",
    "controller": "CONTROLLER_ERROR",
    "controller e50": "CONTROLLER_ERROR",
    "controller e56": "CONTROLLER_ERROR",
    "guard": "SECURITY_GUARD_PROBLEM",
    "security guard": "SECURITY_GUARD_PROBLEM",
    "village chief": "SECURITY_GUARD_PROBLEM",
    "fence": "FENCE_MISSING",
    "without fence": "FENCE_MISSING"
}

# Allowed issue types
ALLOWED_ISSUE_TYPES = [
    "OFF_SERVICE",
    "PANELS_MISSING_OR_BROKEN",
    "LEAKING_TANK",
    "WATER_TAPS_BROKEN",
    "WATER_QUALITY_POOR",
    "CONTROLLER_ERROR",
    "SECURITY_GUARD_PROBLEM",
    "FENCE_MISSING",
    "OTHER_NOTE"
]

def clean_text(text: str) -> str:
    """Clean and normalize text."""
    return text.strip()

def normalize_site_name(name: str) -> str:
    """Normalize site name - trim spaces, unify case."""
    return name.strip()

def normalize_area_name(name: str) -> str:
    """Normalize area name - remove 'area' suffix if present."""
    name = name.strip()
    if name.lower().endswith(" area"):
        name = name[:-5].strip()
    return name

def get_or_create_area(cursor, area_name: str) -> int:
    """Get or create an area, return area_id."""
    normalized_name = normalize_area_name(area_name)
    cursor.execute(
        "INSERT INTO areas (area_name) VALUES (%s) "
        "ON CONFLICT (area_name) DO NOTHING",
        (normalized_name,)
    )
    cursor.execute(
        "SELECT area_id FROM areas WHERE area_name = %s",
        (normalized_name,)
    )
    result = cursor.fetchone()
    if result:
        return result[0]
    raise Exception(f"Failed to get/create area: {normalized_name}")

def get_or_create_site(cursor, site_name: str, area_id: int) -> int:
    """Get or create a site, return site_id."""
    normalized_name = normalize_site_name(site_name)
    cursor.execute(
        "INSERT INTO sites (site_name, area_id) VALUES (%s, %s) "
        "ON CONFLICT (site_name) DO UPDATE SET area_id = EXCLUDED.area_id",
        (normalized_name, area_id)
    )
    cursor.execute(
        "SELECT site_id FROM sites WHERE site_name = %s",
        (normalized_name,)
    )
    result = cursor.fetchone()
    if result:
        return result[0]
    raise Exception(f"Failed to get/create site: {normalized_name}")

def get_or_create_issue(cursor, issue_type: str) -> int:
    """Get or create an issue based on type only, return issue_id."""
    if issue_type not in ALLOWED_ISSUE_TYPES:
        issue_type = "OTHER_NOTE"
    
    cursor.execute(
        "SELECT issue_id FROM issues WHERE issue_type = %s",
        (issue_type,)
    )
    result = cursor.fetchone()
    
    if result:
        return result[0]
    
    # Create new issue
    cursor.execute(
        "INSERT INTO issues (issue_type) "
        "VALUES (%s) RETURNING issue_id",
        (issue_type,)
    )
    result = cursor.fetchone()
    if result:
        return result[0]
    raise Exception(f"Failed to create issue: {issue_type}")

def link_site_issue(cursor, site_id: int, issue_id: int, details: Optional[str] = None,
                    reported_relative: Optional[str] = None, report_date: Optional[str] = None):
    """Link a site to an issue, with details, reported_relative, and report_date."""
    cursor.execute(
        "INSERT INTO site_issues (site_id, issue_id, details, reported_relative, report_date) "
        "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (site_id, issue_id) DO NOTHING",
        (site_id, issue_id, details, reported_relative, report_date)
    )

def parse_relative_to_date(relative: Optional[str]) -> Optional[str]:
    """Parse relative time (e.g., '2 months ago') to approximate absolute date (YYYY-MM-DD)."""
    if not relative:
        return None
    relative_lower = relative.lower()
    match = re.match(r'(\d+)\s*(day|week|month|year)s?\s*ago', relative_lower)
    if not match:
        return None
    num = int(match.group(1))
    unit = match.group(2)
    now = datetime.now()
    if unit == 'day':
        date = now - timedelta(days=num)
    elif unit == 'week':
        date = now - timedelta(weeks=num)
    elif unit == 'month':
        date = now - timedelta(days=num * 30)  # Approximation
    elif unit == 'year':
        date = now - timedelta(days=num * 365)  # Approximation
    else:
        return None
    return date.strftime("%Y-%m-%d")

def detect_issue_type(line: str) -> Optional[Tuple[str, Optional[str], Optional[str]]]:
    """
    Detect issue type from a line.
    Returns: (issue_type, details, reported_relative) or None
    """
    line_lower = line.lower()
    
    # Check for reported time patterns (e.g., "2 months ago", "3 Days ago", "8 Days ago")
    time_pattern = r'(\d+\s*(?:month|day|week|year)s?\s*ago)'
    reported_match = re.search(time_pattern, line_lower)
    reported_relative = reported_match.group(1) if reported_match else None
    
    # Extract details (remove issue type keywords and time references)
    details = line
    if reported_match:
        details = details.replace(reported_match.group(1), "").strip()
    
    # Check each issue pattern
    for key, issue_type in ISSUE_MAP.items():
        if key in line_lower:
            # Clean up details
            details_clean = details
            for k in ISSUE_MAP.keys():
                if k in details_clean.lower():
                    details_clean = re.sub(re.escape(k), "", details_clean, flags=re.IGNORECASE)
            details_clean = details_clean.strip(" :,-")
            if not details_clean or len(details_clean) < 3:
                details_clean = None
            
            return (issue_type, details_clean if details_clean else None, reported_relative)
    
    return None

def parse_document(file_path: str) -> List[Dict]:
    """
    Parse the area situations document.
    Returns list of parsed entries: {area, site, issue_type, details, reported_relative}
    """
    entries = []
    seen_sites = set()  # Track sites per area+issue to avoid duplicates
    
    with open(file_path, encoding="utf-8") as f:
        content = f.read()
    
    lines = content.split('\n')
    current_area = None
    current_issue_type = None
    current_details = None
    current_reported = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Detect area (ends with "area" or is a standalone area name)
        if line.lower().endswith("area") or (current_area is None and not line.startswith("-")):
            # Check if it's actually an area name (not an issue header)
            if ":" not in line and not any(keyword in line.lower() for keyword in 
                ["site", "panels", "leaking", "water", "taps", "controller", "guard", "fence"]):
                current_area = line
                current_issue_type = None
                current_details = None
                current_reported = None
                continue
        
        # Detect issue type from header line
        issue_info = detect_issue_type(line)
        if issue_info:
            current_issue_type, current_details, current_reported = issue_info
            continue
        
        # Detect site (starts with "-")
        if line.startswith("-"):
            site_name = clean_text(line[1:].strip())
            if current_area and current_issue_type and site_name:
                # Avoid duplicates in same area+issue combination
                key = (current_area.lower(), current_issue_type, site_name.lower())
                if key not in seen_sites:
                    seen_sites.add(key)
                    entries.append({
                        "area": current_area,
                        "site": site_name,
                        "issue_type": current_issue_type,
                        "details": current_details,
                        "reported_relative": current_reported
                    })
        else:
            # Check for inline notes (sites mentioned without "-" prefix)
            # Look for site names followed by issue indicators
            issue_info = detect_issue_type(line)
            if issue_info and current_area:
                issue_type, details, reported = issue_info
                # Try to extract site name (everything before the issue keywords)
                for key in ISSUE_MAP.keys():
                    if key in line.lower():
                        parts = re.split(key, line, flags=re.IGNORECASE)
                        if parts[0].strip():
                            site_name = clean_text(parts[0].strip())
                            if site_name:
                                key = (current_area.lower(), issue_type, site_name.lower())
                                if key not in seen_sites:
                                    seen_sites.add(key)
                                    entries.append({
                                        "area": current_area,
                                        "site": site_name,
                                        "issue_type": issue_type,
                                        "details": details,
                                        "reported_relative": reported
                                    })
                        break
    
    return entries

def load_to_database(entries: List[Dict], cursor):
    """Load parsed entries into PostgreSQL database."""
    for entry in entries:
        # Get or create area
        area_id = get_or_create_area(cursor, entry["area"])
        
        # Get or create site
        site_id = get_or_create_site(cursor, entry["site"], area_id)
        
        # Get or create issue (based on type only)
        issue_id = get_or_create_issue(cursor, entry["issue_type"])
        
        # Compute report_date from reported_relative
        report_date = parse_relative_to_date(entry["reported_relative"])
        
        # Link site to issue with details, reported_relative, report_date
        link_site_issue(cursor, site_id, issue_id, entry["details"], entry["reported_relative"], report_date)

def generate_kpi_report_1(cursor) -> List[Dict]:
    """KPI #1: Per area statistics."""
    cursor.execute("""
        SELECT
            a.area_name,
            COUNT(DISTINCT s.site_id) AS total_sites,
            COUNT(DISTINCT CASE WHEN i.issue_type = 'OFF_SERVICE' THEN s.site_id END) AS off_service,
            COUNT(DISTINCT CASE WHEN i.issue_type = 'PANELS_MISSING_OR_BROKEN' THEN s.site_id END) AS panels_issues,
            COUNT(DISTINCT CASE WHEN i.issue_type = 'LEAKING_TANK' THEN s.site_id END) AS leaking_tank,
            COUNT(DISTINCT CASE WHEN i.issue_type = 'WATER_TAPS_BROKEN' THEN s.site_id END) AS taps_broken
        FROM areas a
        LEFT JOIN sites s ON s.area_id = a.area_id
        LEFT JOIN site_issues si ON si.site_id = s.site_id
        LEFT JOIN issues i ON i.issue_id = si.issue_id
        GROUP BY a.area_name
        ORDER BY a.area_name;
    """)
    
    columns = [desc[0] for desc in cursor.description]
    results = []
    for row in cursor.fetchall():
        results.append(dict(zip(columns, row)))
    return results

def generate_kpi_report_2(cursor) -> List[Dict]:
    """KPI #2: Top 10 most problematic sites."""
    cursor.execute("""
        SELECT
            s.site_name,
            a.area_name,
            COUNT(DISTINCT i.issue_type) AS issue_count,
            STRING_AGG(DISTINCT i.issue_type, ', ' ORDER BY i.issue_type) AS issue_types
        FROM sites s
        JOIN areas a ON a.area_id = s.area_id
        JOIN site_issues si ON si.site_id = s.site_id
        JOIN issues i ON i.issue_id = si.issue_id
        GROUP BY s.site_name, a.area_name
        ORDER BY issue_count DESC, s.site_name
        LIMIT 10;
    """)
    
    columns = [desc[0] for desc in cursor.description]
    results = []
    for row in cursor.fetchall():
        results.append(dict(zip(columns, row)))
    return results

def generate_kpi_report_3(cursor) -> List[Dict]:
    """KPI #3: Urgent list - sites with OFF_SERVICE, WATER_QUALITY_POOR, or CONTROLLER_ERROR."""
    cursor.execute("""
        SELECT DISTINCT
            s.site_name,
            a.area_name,
            i.issue_type,
            si.details,
            si.reported_relative
        FROM sites s
        JOIN areas a ON a.area_id = s.area_id
        JOIN site_issues si ON si.site_id = s.site_id
        JOIN issues i ON i.issue_id = si.issue_id
        WHERE i.issue_type IN ('OFF_SERVICE', 'WATER_QUALITY_POOR', 'CONTROLLER_ERROR')
        ORDER BY a.area_name, s.site_name, i.issue_type;
    """)
    
    columns = [desc[0] for desc in cursor.description]
    results = []
    for row in cursor.fetchall():
        results.append(dict(zip(columns, row)))
    return results

def print_kpi_reports(cursor):
    """Print all KPI reports to console."""
    print("\n" + "="*80)
    print("KPI REPORT #1: Per Area Statistics")
    print("="*80)
    
    kpi1 = generate_kpi_report_1(cursor)
    if kpi1:
        print(f"{'Area Name':<30} {'Total Sites':<12} {'Off Service':<12} {'Panels Issues':<15} {'Leaking Tank':<15} {'Taps Broken':<12}")
        print("-"*80)
        for row in kpi1:
            print(f"{row['area_name']:<30} {row['total_sites']:<12} {row['off_service']:<12} "
                  f"{row['panels_issues']:<15} {row['leaking_tank']:<15} {row['taps_broken']:<12}")
    else:
        print("No data found.")
    
    print("\n" + "="*80)
    print("KPI REPORT #2: Top 10 Most Problematic Sites")
    print("="*80)
    
    kpi2 = generate_kpi_report_2(cursor)
    if kpi2:
        print(f"{'Site Name':<30} {'Area':<25} {'Issue Count':<12} {'Issue Types'}")
        print("-"*80)
        for row in kpi2:
            print(f"{row['site_name']:<30} {row['area_name']:<25} {row['issue_count']:<12} {row['issue_types']}")
    else:
        print("No data found.")
    
    print("\n" + "="*80)
    print("KPI REPORT #3: Urgent List (OFF_SERVICE, WATER_QUALITY_POOR, CONTROLLER_ERROR)")
    print("="*80)
    
    kpi3 = generate_kpi_report_3(cursor)
    if kpi3:
        print(f"{'Site Name':<30} {'Area':<25} {'Issue Type':<25} {'Details':<30} {'Reported'}")
        print("-"*80)
        for row in kpi3:
            details = row['details'] or ""
            reported = row['reported_relative'] or ""
            print(f"{row['site_name']:<30} {row['area_name']:<25} {row['issue_type']:<25} "
                  f"{details[:28]:<30} {reported}")
    else:
        print("No urgent issues found.")

def export_kpi_reports_to_csv(cursor, output_dir: str = "reports"):
    """Export all KPI reports to CSV files."""
    import os
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # KPI Report #1
    kpi1 = generate_kpi_report_1(cursor)
    if kpi1:
        csv_file1 = os.path.join(output_dir, f"kpi_report_1_per_area_{timestamp}.csv")
        with open(csv_file1, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=kpi1[0].keys())
            writer.writeheader()
            writer.writerows(kpi1)
        print(f"\nKPI Report #1 exported to: {csv_file1}")
    
    # KPI Report #2
    kpi2 = generate_kpi_report_2(cursor)
    if kpi2:
        csv_file2 = os.path.join(output_dir, f"kpi_report_2_top_problematic_{timestamp}.csv")
        with open(csv_file2, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=kpi2[0].keys())
            writer.writeheader()
            writer.writerows(kpi2)
        print(f"KPI Report #2 exported to: {csv_file2}")
    
    # KPI Report #3
    kpi3 = generate_kpi_report_3(cursor)
    if kpi3:
        csv_file3 = os.path.join(output_dir, f"kpi_report_3_urgent_list_{timestamp}.csv")
        with open(csv_file3, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=kpi3[0].keys())
            writer.writeheader()
            writer.writerows(kpi3)
        print(f"KPI Report #3 exported to: {csv_file3}")

def main():
    """Main function."""
    try:
        # Connect to database
        print("Connecting to PostgreSQL database...")
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        
        # Parse document
        print("Parsing area situations document...")
        entries = parse_document("data/area_situations.txt")
        print(f"Parsed {len(entries)} entries from document.")
        
        # Load to database
        print("Loading data into database...")
        load_to_database(entries, cur)
        conn.commit()
        print(f"Successfully loaded {len(entries)} entries into database.")
        
        # Generate and print KPI reports
        print_kpi_reports(cur)
        
        # Export KPI reports to CSV
        export_kpi_reports_to_csv(cur)
        
        # Close connection
        cur.close()
        conn.close()
        print("\nDone!")
        
    except psycopg2.Error as e:
        print(f"Database error: {e}")
        raise
    except FileNotFoundError:
        print("Error: data/area_situations.txt not found!")
        raise
    except Exception as e:
        print(f"Error: {e}")
        raise

if __name__ == "__main__":
    main()

