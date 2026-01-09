-- KPI REPORT #1: Per Area Statistics
-- Shows total sites and counts of different issue types per area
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

-- KPI REPORT #2: Top 10 Most Problematic Sites
-- Ranked by number of different issue types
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

-- KPI REPORT #3: Urgent List
-- Sites with OFF_SERVICE, WATER_QUALITY_POOR, or CONTROLLER_ERROR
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
