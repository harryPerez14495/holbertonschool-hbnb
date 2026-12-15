-- Run after schema.sql and seed.sql. All sample changes are rolled back.
PRAGMA foreign_keys = ON;
BEGIN;
CREATE TEMP TABLE task9_check (ok INTEGER NOT NULL CHECK (ok = 1));
INSERT INTO users (id, first_name, last_name, email, password)
SELECT '11111111-1111-4111-8111-111111111111', 'Ana', 'Diaz',
       'ana@example.test', password FROM users WHERE email = 'admin@hbnb.io';
INSERT INTO places (id, title, description, price, latitude, longitude, owner_id)
VALUES ('22222222-2222-4222-8222-222222222222', 'Casa', 'Ponce', 95, 18, -66,
        '36c9050e-ddd3-4c3b-9731-9f487208aace');
INSERT INTO amenities (id, name)
VALUES ('33333333-3333-4333-8333-333333333333', 'Parking');
INSERT INTO place_amenity (place_id, amenity_id)
VALUES ('22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333');
INSERT INTO reviews (id, text, rating, user_id, place_id)
VALUES ('44444444-4444-4444-8444-444444444444', 'Great', 4,
        '11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222');

UPDATE users SET first_name = 'Eva', updated_at = CURRENT_TIMESTAMP
WHERE id = '11111111-1111-4111-8111-111111111111';
UPDATE places SET price = 105, updated_at = CURRENT_TIMESTAMP
WHERE id = '22222222-2222-4222-8222-222222222222';
UPDATE amenities SET name = 'Covered Parking', updated_at = CURRENT_TIMESTAMP
WHERE id = '33333333-3333-4333-8333-333333333333';
UPDATE reviews SET rating = 5, updated_at = CURRENT_TIMESTAMP
WHERE id = '44444444-4444-4444-8444-444444444444';

INSERT INTO task9_check
SELECT count(*) = 1 FROM places p
JOIN reviews r ON r.place_id = p.id
JOIN users u ON u.id = r.user_id
JOIN place_amenity pa ON pa.place_id = p.id
JOIN amenities a ON a.id = pa.amenity_id
WHERE p.id = '22222222-2222-4222-8222-222222222222' AND p.price = 105
  AND u.first_name = 'Eva' AND r.rating = 5 AND a.name = 'Covered Parking';

DELETE FROM places WHERE id = '22222222-2222-4222-8222-222222222222';
INSERT INTO task9_check SELECT NOT EXISTS (
    SELECT 1 FROM reviews WHERE id = '44444444-4444-4444-8444-444444444444'
);
INSERT INTO task9_check SELECT NOT EXISTS (
    SELECT 1 FROM place_amenity WHERE place_id = '22222222-2222-4222-8222-222222222222'
);
DELETE FROM amenities WHERE id = '33333333-3333-4333-8333-333333333333';
INSERT INTO task9_check VALUES (changes() = 1);
DELETE FROM users WHERE id = '11111111-1111-4111-8111-111111111111';
INSERT INTO task9_check VALUES (changes() = 1);
ROLLBACK;
