-- Local coursework fixtures only. Never run this demo seed in production.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
INSERT INTO users (id, first_name, last_name, email, password, is_admin)
VALUES ('36c9050e-ddd3-4c3b-9731-9f487208aace', 'Admin', 'HBnB', 'admin@hbnb.io',
        '$2b$12$B2tG/GaxICRgVGEr3/hv2u/zR9fgEQ5soC7MT9Hw14x/WRXgjx/pS', 1)
ON CONFLICT(id) DO NOTHING;

INSERT INTO amenities (id, name) VALUES
    ('7a1d3002-9f9b-4a12-b592-c74b222e5893', 'WiFi'),
    ('b17218ba-3322-40e7-a904-c3a16f609166', 'Swimming Pool'),
    ('dd7412da-54cd-4b93-98d5-f9645b8c97b5', 'Air Conditioning')
ON CONFLICT(id) DO NOTHING;
COMMIT;
