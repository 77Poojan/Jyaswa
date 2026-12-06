# Firestore notification data

This guide describes how the app sends notifications and stores them in the
Firestore `notifications` collection. These are the structures observed in the
code, not a strict Firestore schema.

## Collection and document IDs

- Collection: `notifications`
- Document ID: generated automatically by Firestore
- Each send operation stores the notification payload with `created_at` and
  `updated_at` timestamps.

The sender functions and Firestore writes are in
[app/fcm/send_notification.py](../app/fcm/send_notification.py). The business
listing flow that creates the payload is in
[app/business_listing/routes.py](../app/business_listing/routes.py).

## Stored document shape

The stored data is based on the business-listing response, so fields depend on
the listing schema and may evolve. A document commonly looks like:

```json
{
  "uuid": "business-listing-uuid",
  "name": "Example business",
  "price": 125000,
  "description": "Example listing description",
  "user_uuid": "user-uuid",
  "category_uuid": "category-uuid",
  "agent_uuid": null,
  "notification_type": "WEB",
  "created_at": "<Firestore timestamp>",
  "updated_at": "<Firestore timestamp>"
}
```

Other business-listing fields, such as `location`, `images`, and `tags`, may
also be present. The notification title used for FCM delivery is not added to
the stored document by the sender.

### Common fields

| Field | Meaning |
| --- | --- |
| `notification_type` | `WEB` or `MOBILE`, set by the business-listing notification flow |
| `created_at` | Replaced with the current server datetime when saved |
| `updated_at` | Set to the current server datetime when saved or updated |
| Listing fields | The serialized business listing and related UUID values; varies by payload |

Timestamps are created with Python `datetime.now()`, so they are not explicitly
timezone-aware UTC values.

## Web notification flow

1. The business-listing route passes the serialized listing response as a
   dictionary.
2. The sender serializes that dictionary to JSON for the FCM notification body.
3. Firestore stores a copy of the dictionary with `notification_type: "WEB"`
   and generated timestamps.

The FCM notification title is sent separately and is not stored unless the
caller includes it in the payload.

## Mobile notification flow

1. The route adds `notification_type: "MOBILE"` to the listing response.
2. It JSON-serializes and base64-encodes that response.
3. The sender uses the encoded string as the FCM notification body.
4. The sender decodes the base64 JSON and stores that object in Firestore with
   generated timestamps.

The value stored as the document body is therefore a JSON object, not the
base64 string sent to FCM.

## Updating and querying

The update helper accepts only these caller-supplied fields:

- `notification`
- `notification_type`
- `device_id`

It adds or replaces `updated_at` itself. The current send flow does not
otherwise define a canonical `notification` or `device_id` field; documents
created from listing notifications primarily contain listing-response fields.

Notification retrieval supports listing documents, equality filters on
provided fields, optional descending order by `created_at`, and pagination.
Combining filters with ordering can require a Firestore composite index.

## Important notes

- The stored payload is not normalized into a nested `notification` object;
  fields from the caller's payload are stored at the document's top level.
- Existing documents can have different fields depending on when and how they
  were created.
- Do not put credentials or sensitive tokens in notification payloads.
