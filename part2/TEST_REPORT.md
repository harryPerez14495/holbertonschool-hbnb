# HBnB · Part 2 · Testing and validation

**PASS** · 2026-12-14T20:53:51+00:00

| Check | Result |
|---|---|
| unittest | 94 run, 0 failures, 0 errors, 0 skipped |
| cURL | 78/78 passed, 0 failed |
| Expected client errors handled correctly | 49 |
| Swagger | 18 operations across 9 paths |
| Documented operation/status combinations exercised | 36/36 |

## Method

Python 3.10.12, Flask 3.1.3, Flask-RESTX 1.3.2, cURL 7.81.0.
Run `.venv/bin/python validate_api.py` from part2. The runner starts a fresh in-memory server on a temporary loopback port and closes it after testing. All HTTP observations use cURL. The script checks response status and content type, validates JSON against Swagger schemas with Draft 4, checks valid request schemas and follows linked resources through updates and deletion. A 405 is checked against the absence of the method. Empty and populated lists are tested.

Tests use synthetic records. IDs in the table are path placeholders. The data disappears when the server stops. The scope excludes authentication, durable storage, load testing and Holberton's manual QA approval.

## Findings from development and regression checks

- Before Task 6, a place created without a description returned JSON null. The published string schema rejected it. The API now returns empty text for an omitted description and rejects explicitly supplied nonstrings with 400.
- An initial missing-user PUT probe sent an empty object and got 400 instead of 404. The test combined two invalid inputs. Separate probes now use an existing user for the empty body and a valid edit for a missing user.
- Expected 400, 404 and 405 responses count as passing only when the check observes the intended rejection. Unexpected results are marked FAIL below.

## Separate development browser check

In Chromium, all four Swagger UI sections expanded to 18 operations. Using Try it out and Execute on GET /api/v1/users/ returned HTTP 200 and [] on a fresh server. This initial browser check is separate from the repeatable cURL run.

## HTTP evidence

| # | Case | Method and path | Expected | Actual | Result |
|---:|---|---|---:|---:|---|
| 1 | Swagger UI and schema link | `GET /api/v1/` | 200 | 200 | PASS  |
| 2 | Machine-readable Swagger 2.0 | `GET /swagger.json` | 200 | 200 | PASS  |
| 3 | Empty collection | `GET /api/v1/users/` | 200 | 200 | PASS  |
| 4 | Malformed JSON | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 5 | Missing record | `GET /api/v1/users/{user_id}` | 404 | 404 | PASS  |
| 6 | Empty collection | `GET /api/v1/amenities/` | 200 | 200 | PASS  |
| 7 | Malformed JSON | `POST /api/v1/amenities/` | 400 | 400 | PASS  |
| 8 | Missing record | `GET /api/v1/amenities/{amenity_id}` | 404 | 404 | PASS  |
| 9 | Empty collection | `GET /api/v1/places/` | 200 | 200 | PASS  |
| 10 | Malformed JSON | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 11 | Missing record | `GET /api/v1/places/{place_id}` | 404 | 404 | PASS  |
| 12 | Empty collection | `GET /api/v1/reviews/` | 200 | 200 | PASS  |
| 13 | Malformed JSON | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 14 | Missing record | `GET /api/v1/reviews/{review_id}` | 404 | 404 | PASS  |
| 15 | Missing update target, valid body | `PUT /api/v1/users/{user_id}` | 404 | 404 | PASS  |
| 16 | Missing update target, valid body | `PUT /api/v1/amenities/{amenity_id}` | 404 | 404 | PASS  |
| 17 | Missing update target, valid body | `PUT /api/v1/places/{place_id}` | 404 | 404 | PASS  |
| 18 | Missing update target, valid body | `PUT /api/v1/reviews/{review_id}` | 404 | 404 | PASS  |
| 19 | Blank first name | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 20 | 51-character surname | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 21 | Malformed email | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 22 | Admin flag | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 23 | Blank registration password | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 24 | Register owner, private fields omitted | `POST /api/v1/users/` | 201 | 201 | PASS  |
| 25 | Register guest | `POST /api/v1/users/` | 201 | 201 | PASS  |
| 26 | Duplicate normalized email | `POST /api/v1/users/` | 400 | 400 | PASS  |
| 27 | Empty update object | `PUT /api/v1/users/{user_id}` | 400 | 400 | PASS  |
| 28 | Read owner | `GET /api/v1/users/{user_id}` | 200 | 200 | PASS  |
| 29 | Reject email conflict | `PUT /api/v1/users/{user_id}` | 400 | 400 | PASS  |
| 30 | Rename owner | `PUT /api/v1/users/{user_id}` | 200 | 200 | PASS  |
| 31 | User deletion disabled | `DELETE /api/v1/users/{user_id}` | 405 | 405 | PASS  |
| 32 | Blank name | `POST /api/v1/amenities/` | 400 | 400 | PASS  |
| 33 | Name too long | `POST /api/v1/amenities/` | 400 | 400 | PASS  |
| 34 | Numeric name | `POST /api/v1/amenities/` | 400 | 400 | PASS  |
| 35 | Create Wi-Fi | `POST /api/v1/amenities/` | 201 | 201 | PASS  |
| 36 | Read amenity | `GET /api/v1/amenities/{amenity_id}` | 200 | 200 | PASS  |
| 37 | Reject ID overwrite | `PUT /api/v1/amenities/{amenity_id}` | 400 | 400 | PASS  |
| 38 | Rename amenity | `PUT /api/v1/amenities/{amenity_id}` | 200 | 200 | PASS  |
| 39 | Amenity deletion disabled | `DELETE /api/v1/amenities/{amenity_id}` | 405 | 405 | PASS  |
| 40 | Blank title | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 41 | Title too long | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 42 | Null description | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 43 | Zero price | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 44 | Negative price | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 45 | Boolean price | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 46 | Latitude above 90 | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 47 | Longitude below -180 | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 48 | Unknown owner | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 49 | Unknown amenity | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 50 | Duplicate amenity | `POST /api/v1/places/` | 400 | 400 | PASS  |
| 51 | Omitted description becomes empty text | `POST /api/v1/places/` | 201 | 201 | PASS  |
| 52 | Public owner and amenity | `GET /api/v1/places/{place_id}` | 200 | 200 | PASS  |
| 53 | Invalid edit with changed title | `PUT /api/v1/places/{place_id}` | 400 | 400 | PASS  |
| 54 | Previous listing preserved | `GET /api/v1/places/{place_id}` | 200 | 200 | PASS  |
| 55 | Inclusive coordinate limits | `PUT /api/v1/places/{place_id}` | 200 | 200 | PASS  |
| 56 | Place deletion disabled | `DELETE /api/v1/places/{place_id}` | 405 | 405 | PASS  |
| 57 | Unknown place collection | `GET /api/v1/places/{place_id}/reviews` | 404 | 404 | PASS  |
| 58 | Blank review | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 59 | Rating below 1 | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 60 | Rating above 5 | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 61 | Fractional rating | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 62 | Unknown author | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 63 | Unknown listing | `POST /api/v1/reviews/` | 400 | 400 | PASS  |
| 64 | Create review | `POST /api/v1/reviews/` | 201 | 201 | PASS  |
| 65 | Read review | `GET /api/v1/reviews/{review_id}` | 200 | 200 | PASS  |
| 66 | Prevent reassignment | `PUT /api/v1/reviews/{review_id}` | 400 | 400 | PASS  |
| 67 | Change rating to 1 | `PUT /api/v1/reviews/{review_id}` | 200 | 200 | PASS  |
| 68 | Filter by place | `GET /api/v1/places/{place_id}/reviews` | 200 | 200 | PASS  |
| 69 | Place embeds update | `GET /api/v1/places/{place_id}` | 200 | 200 | PASS  |
| 70 | Populated collection | `GET /api/v1/users/` | 200 | 200 | PASS  |
| 71 | Populated collection | `GET /api/v1/amenities/` | 200 | 200 | PASS  |
| 72 | Populated collection | `GET /api/v1/places/` | 200 | 200 | PASS  |
| 73 | Populated collection | `GET /api/v1/reviews/` | 200 | 200 | PASS  |
| 74 | Remove review | `DELETE /api/v1/reviews/{review_id}` | 200 | 200 | PASS  |
| 75 | Already deleted | `DELETE /api/v1/reviews/{review_id}` | 404 | 404 | PASS  |
| 76 | Deleted review cannot be read | `GET /api/v1/reviews/{review_id}` | 404 | 404 | PASS  |
| 77 | Place retained without review | `GET /api/v1/places/{place_id}` | 200 | 200 | PASS  |
| 78 | Empty after removal | `GET /api/v1/places/{place_id}/reviews` | 200 | 200 | PASS  |

## Manual reproduction

In a second terminal, follow the Task 2–5 cURL examples in README.md against the same local server. Open /api/v1/ and compare a place before and after DELETE on its review. Confirm the owner and amenities remain, and GET on the deleted review returns 404.

## unittest output

```text
test_bad_json (tests.test_amenities_api.AmenityTests) ... ok
test_create (tests.test_amenities_api.AmenityTests) ... ok
test_empty (tests.test_amenities_api.AmenityTests) ... ok
test_failed_update_preserves_data (tests.test_amenities_api.AmenityTests) ... ok
test_invalid_create (tests.test_amenities_api.AmenityTests) ... ok
test_length_limit (tests.test_amenities_api.AmenityTests) ... ok
test_list (tests.test_amenities_api.AmenityTests) ... ok
test_missing (tests.test_amenities_api.AmenityTests) ... ok
test_no_delete (tests.test_amenities_api.AmenityTests) ... ok
test_place_links (tests.test_amenities_api.AmenityTests) ... ok
test_retrieve (tests.test_amenities_api.AmenityTests) ... ok
test_swagger (tests.test_amenities_api.AmenityTests) ... ok
test_update (tests.test_amenities_api.AmenityTests) ... ok
test_amenity_name (tests.test_models.ModelTests) ... ok
test_atomic_update (tests.test_models.ModelTests) ... ok
test_boundaries (tests.test_models.ModelTests) ... ok
test_email_uniqueness (tests.test_models.ModelTests) ... ok
test_identity (tests.test_models.ModelTests) ... ok
test_invalid_listing (tests.test_models.ModelTests) ... ok
test_invalid_relationships (tests.test_models.ModelTests) ... ok
test_invalid_review (tests.test_models.ModelTests) ... ok
test_owner (tests.test_models.ModelTests) ... ok
test_profile (tests.test_models.ModelTests) ... ok
test_protected_fields (tests.test_models.ModelTests) ... ok
test_repository_integration (tests.test_models.ModelTests) ... ok
test_review_links (tests.test_models.ModelTests) ... ok
test_shared_amenity (tests.test_models.ModelTests) ... ok
test_timestamps (tests.test_models.ModelTests) ... ok
test_bad_json (tests.test_places_api.PlaceApiTests) ... ok
test_boundaries (tests.test_places_api.PlaceApiTests) ... ok
test_create (tests.test_places_api.PlaceApiTests) ... ok
test_empty (tests.test_places_api.PlaceApiTests) ... ok
test_failed_updates_are_atomic (tests.test_places_api.PlaceApiTests) ... ok
test_get_related_data (tests.test_places_api.PlaceApiTests) ... ok
test_invalid_links_leave_no_place (tests.test_places_api.PlaceApiTests) ... ok
test_invalid_owner (tests.test_places_api.PlaceApiTests) ... ok
test_list (tests.test_places_api.PlaceApiTests) ... ok
test_missing_required (tests.test_places_api.PlaceApiTests) ... ok
test_no_delete (tests.test_places_api.PlaceApiTests) ... ok
test_not_found (tests.test_places_api.PlaceApiTests) ... ok
test_optional_fields (tests.test_places_api.PlaceApiTests) ... ok
test_owner_protection (tests.test_places_api.PlaceApiTests) ... ok
test_partial_update (tests.test_places_api.PlaceApiTests) ... ok
test_replace_and_clear (tests.test_places_api.PlaceApiTests) ... ok
test_swagger (tests.test_places_api.PlaceApiTests) ... ok
test_validation (tests.test_places_api.PlaceApiTests) ... ok
test_create (tests.test_reviews_api.ReviewApiTests) ... ok
test_delete (tests.test_reviews_api.ReviewApiTests) ... ok
test_delete_keeps_other_reviews (tests.test_reviews_api.ReviewApiTests) ... ok
test_embedded_reviews (tests.test_reviews_api.ReviewApiTests) ... ok
test_empty (tests.test_reviews_api.ReviewApiTests) ... ok
test_failed_storage_cleans_links (tests.test_reviews_api.ReviewApiTests) ... ok
test_failed_update (tests.test_reviews_api.ReviewApiTests) ... ok
test_get_by_id (tests.test_reviews_api.ReviewApiTests) ... ok
test_invalid_body (tests.test_reviews_api.ReviewApiTests) ... ok
test_invalid_references (tests.test_reviews_api.ReviewApiTests) ... ok
test_invalid_text (tests.test_reviews_api.ReviewApiTests) ... ok
test_list_and_filter (tests.test_reviews_api.ReviewApiTests) ... ok
test_missing_place (tests.test_reviews_api.ReviewApiTests) ... ok
test_missing_review (tests.test_reviews_api.ReviewApiTests) ... ok
test_nested_collection_read_only (tests.test_reviews_api.ReviewApiTests) ... ok
test_partial_update (tests.test_reviews_api.ReviewApiTests) ... ok
test_rating_limits (tests.test_reviews_api.ReviewApiTests) ... ok
test_required_fields (tests.test_reviews_api.ReviewApiTests) ... ok
test_swagger_contract (tests.test_reviews_api.ReviewApiTests) ... ok
test_update (tests.test_reviews_api.ReviewApiTests) ... ok
test_attribute (tests.test_setup.SetupTests) ... ok
test_delete (tests.test_setup.SetupTests) ... ok
test_invalid_id (tests.test_setup.SetupTests) ... ok
test_isolation (tests.test_setup.SetupTests) ... ok
test_protect_id (tests.test_setup.SetupTests) ... ok
test_read (tests.test_setup.SetupTests) ... ok
test_swagger (tests.test_setup.SetupTests) ... ok
test_update (tests.test_setup.SetupTests) ... ok
test_change_email (tests.test_users_api.UserApiTests) ... ok
test_conflict (tests.test_users_api.UserApiTests) ... ok
test_docs (tests.test_users_api.UserApiTests) ... ok
test_duplicate (tests.test_users_api.UserApiTests) ... ok
test_empty (tests.test_users_api.UserApiTests) ... ok
test_get_by_id (tests.test_users_api.UserApiTests) ... ok
test_invalid_registration (tests.test_users_api.UserApiTests) ... ok
test_invalid_update (tests.test_users_api.UserApiTests) ... ok
test_list (tests.test_users_api.UserApiTests) ... ok
test_malformed_json (tests.test_users_api.UserApiTests) ... ok
test_missing (tests.test_users_api.UserApiTests) ... ok
test_no_delete (tests.test_users_api.UserApiTests) ... ok
test_password (tests.test_users_api.UserApiTests) ... ok
test_update (tests.test_users_api.UserApiTests) ... ok
test_default_place_matches_swagger (tests.test_validation.ValidationTests) ... ok
test_description_type_on_both_writes (tests.test_validation.ValidationTests) ... ok
test_invalid_registration_cannot_change_role (tests.test_validation.ValidationTests) ... ok
test_nested_review_cannot_be_injected (tests.test_validation.ValidationTests) ... ok
test_non_json_bodies (tests.test_validation.ValidationTests) ... ok
test_nonfinite_numbers (tests.test_validation.ValidationTests) ... ok

----------------------------------------------------------------------
Ran 94 tests in 6.309s

OK
```
