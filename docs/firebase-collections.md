# Firebase / Firestore collection layout

This document describes the Firestore collections and fields written or read by
the current application code. It is an observed layout, not a Firestore-enforced
schema: fields and types are not validated centrally, and existing documents
may differ.

Firebase Admin reads the base64-encoded service-account JSON from
`FIREBASE_CRED_PATH`. The Firebase app is initialized when the first Firestore
operation requests a client. The shared client helper is in
[app/fcm/firebase.py](../app/fcm/firebase.py).

## Collections

### `notifications`

Documents use Firestore-generated IDs. The payload shape and FCM delivery
details are documented separately in
[Firestore notification data](firestore-notifications.md).

### `business_tags`

The document ID is the tag name normalized to lowercase and trimmed of
surrounding whitespace.

| Field | Type / meaning |
| --- | --- |
| `tag_name` | String; normalized tag |
| `business_uuids` | Array of business UUID strings |
| `count` | Integer; number of associated business UUIDs |
| `created_at` | Datetime; set when the tag is first created |
| `updated_at` | Datetime; set when the associated businesses change |
| `last_business_added` | Business UUID string; set when a business is added |

Adding an already-associated business does not change the document. Removing
the final business deletes the tag document. Popular tags are queried by
descending `count`.

### `business_listing_details`

The document ID is the business listing UUID. The document stores listing
details that are separated from the SQL business-listing record.

| Field group | Firestore fields |
| --- | --- |
| Financial facts | `ff_cash_flow`, `ff_gross_revenue`, `ff_inventory`, `ff_ebitda`, `ff_established`, `ff_ffe` |
| Detailed information | `di_location`, `di_inventory`, `di_real_estate_type`, `di_building_square_feet`, `di_lease_expiration`, `di_number_of_employees`, `di_ffe_info`, `di_facilities_description`, `di_competition_analysis`, `di_growth_expansion`, `di_support_training`, `di_reason_for_selling`, `di_franchise` |
| Timestamps | `created_at`, `updated_at` |

Fields are written only when provided by the listing request. The create path
currently maps a subset of the detailed-information fields; the update path
also maps `di_number_of_employees`, `di_ffe_info`, `di_facilities_description`,
`di_competition_analysis`, `di_growth_expansion`, `di_support_training`,
`di_reason_for_selling`, and `di_franchise`. Updates require the document to
already exist; they do not create it.

### `business_view_counts`

The intended document ID is a business listing UUID. Each date is a top-level
field whose value is an array of unique user IDs:

```json
{
  "YYYY-MM-DD": ["user-uuid-1", "user-uuid-2"]
}
```

Dates use the server's local date in `YYYY-MM-DD` format. Daily, weekly, and
monthly reports read these date fields and count unique IDs for listings
belonging to a user.

**Current code mismatch:** `business_view_stats` looks for `business_id`, but
the business-listing routes call it with `business_listing_id`. As written,
those calls pass `None` as the document ID. Firestore treats a missing document
ID as a request for an automatically generated ID, so the counts can be written
under random IDs; the reports then skip them because they look up documents by
business listing UUID. Align the key names before relying on new view-count
data.

## Relationships and operational notes

- Business UUIDs in `business_tags`, `business_listing_details`, and
  `business_view_counts` are string identifiers; Firestore does not enforce a
  relationship to the SQL business-listing table.
- No subcollections or Firestore schema/migration definitions were found in
  the application code.
- The code uses Python `datetime.now()` for timestamps; these are not explicitly
  timezone-aware UTC values.
- Main collection operations are implemented in
  [app/fcm/send_notification.py](../app/fcm/send_notification.py) and
  [app/business_listing/view_counts.py](../app/business_listing/view_counts.py).
