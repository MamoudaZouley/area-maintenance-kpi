CREATE TABLE areas (
    area_id SERIAL PRIMARY KEY,
    area_name TEXT UNIQUE NOT NULL
);

CREATE TABLE sites (
    site_id SERIAL PRIMARY KEY,
    site_name TEXT UNIQUE NOT NULL,
    area_id INT REFERENCES areas(area_id)
);

CREATE TABLE issues (
    issue_id SERIAL PRIMARY KEY,
    issue_type TEXT NOT NULL,
    source_doc TEXT NOT NULL DEFAULT 'area situations'
);

CREATE TABLE site_issues (
    site_id INT REFERENCES sites(site_id),
    issue_id INT REFERENCES issues(issue_id),
    details TEXT,
    reported_relative TEXT,
    report_date TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (site_id, issue_id)
);
