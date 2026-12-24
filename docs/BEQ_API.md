# Hosted BEQ Catalogue API

This document describes the read-only JSON interface published by the HTP-1 integration's hosted BEQ catalogue. It is intended for other clients, including p3i.

## Service

- **Base URL:** `https://mase1981.github.io/uc-intg-monoprice-htp1/beq/`
- **Transport:** HTTPS
- **Interface:** Static JSON files; there is no REST server, query endpoint, authentication, or write operation.
- **Access:** Any client that can make HTTPS GET requests can consume the files.

The catalogue is a compact, HTP-1-compatible derivative of the upstream BEQ database. It includes entries that have filters supported by this catalogue build. Filter values are normalized to the HTP-1 BEQ limits (frequency 10–20,000 Hz, gain -99 to +20 dB, Q 0.1–10), and the published payload supports up to 16 filters per entry. Clients should not assume this derivative contains every record or every filter type in the upstream database.

## Request sequence

1. GET `manifest.json` from the base URL.
2. Read its `version` and `index` fields. GET the index at the relative path in `index`.
3. Search or browse the index locally. Each entry's `id` identifies its filter payload.
4. When a user selects an entry, GET `{version}/entries/{id}.json`.

For example:

```text
GET https://mase1981.github.io/uc-intg-monoprice-htp1/beq/manifest.json
GET https://mase1981.github.io/uc-intg-monoprice-htp1/beq/<version>/index.json
GET https://mase1981.github.io/uc-intg-monoprice-htp1/beq/<version>/entries/<id>.json
```

Use the manifest-provided `index` path rather than hard-coding a versioned index URL. Construct entry URLs from the manifest's `version` and the entry's `id`.

## Manifest schema (schema_version 1)

The manifest is a JSON object with these fields:

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | integer | Manifest/index schema version; currently `1`. |
| `version` | string | 16-character lowercase hexadecimal catalogue version. |
| `source_sha256` | string | SHA-256 of the source catalogue bytes (64 lowercase hexadecimal characters). The version is the first 16 characters. |
| `entry_count` | integer | Number of entries in the browse index. |
| `filterless_count` | integer | Number of source records excluded because they contain no filters. |
| `filterless_report` | string | Relative path to the filterless-entry report. |
| `unsupported_count` | integer | Number of source records excluded because their filters are not supported by this catalogue build. |
| `unsupported_report` | string | Relative path to the unsupported-entry report. |
| `adjusted_count` | integer | Number of included records whose filter values were clamped to supported ranges. |
| `adjusted_report` | string | Relative path to the adjustment report. |
| `index` | string | Relative path to the versioned index; currently `{version}/index.json`. |
| `index_sha256` | string | SHA-256 of the exact index file bytes (64 lowercase hexadecimal characters). |

The three report files are diagnostic/optional for a consumer. They are not needed to browse or load an entry.

## Index schema (schema_version 1)

The index is a JSON object:

```json
{
  "schema_version": 1,
  "version": "<same version as manifest>",
  "entries": [
    {
      "id": "0123456789abcdef",
      "title": "Example Movie",
      "author": "Example Author",
      "year": "2024",
      "audioTypes": ["Atmos", "DTS-HD MA"]
    }
  ],
  "categories": {
    "movie": [0],
    "tv": [1]
  }
}
```

### Entry metadata

| Field | Type | Meaning |
|---|---|---|
| `id` | string | 16-character lowercase hexadecimal opaque identifier. Use it to locate the payload; do not derive it yourself. |
| `title` | string | Display title. |
| `author` | string | Author/source attribution; may be empty. |
| `year` | string | Year metadata; may be empty. |
| `audioTypes` | string array | Audio format labels; may be empty. |

Every index entry is expected to have a corresponding filter payload. The index is sorted by title, author, then ID. Consumers should still treat ordering as presentation data, not as a stable identifier.

### Categories

`categories` maps a category key (the source record's `content_type`, or `other`) to an array of zero-based offsets into `entries`. An entry belongs to exactly one category. Resolve each offset against the same index's `entries` array; do not treat offsets as entry IDs.

## Filter payload schema

The payload URL is:

```text
{base_url}{version}/entries/{id}.json
```

Example structure:

```json
{
  "title": "Example Movie",
  "underlying": "source-record-identifier",
  "filters": [
    {
      "type": "PeakingEQ",
      "freq": 24.5,
      "gain": 5.2,
      "q": 1.1
    },
    {
      "type": "LowShelf",
      "freq": 18.0,
      "gain": 3.0,
      "q": 0.7
    }
  ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `title` | string | Entry title; should match the index entry title. |
| `underlying` | string | Original BEQ record's underlying identifier; may be empty. |
| `filters` | array | Ordered filter definitions. |

Each filter object has exactly these fields:

- `type`: one of `PeakingEQ`, `LowShelf`, or `HighShelf`.
- `freq`: numeric frequency in Hz, from 10 through 20,000.
- `gain`: numeric gain in dB, from -99 through +20.
- `q`: numeric Q, from 0.1 through 10.

The published HTP-1-compatible payloads contain 1–16 filters. The filter array order is significant and should be preserved when applying the filters.

## Example client (Python)

This example fetches and verifies the manifest/index, finds an entry by title or author, then fetches only the selected filter payload.

```python
import hashlib
import requests

BASE = "https://mase1981.github.io/uc-intg-monoprice-htp1/beq/"

def get_json(url):
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.json()

manifest = get_json(BASE + "manifest.json")
if manifest.get("schema_version") != 1:
    raise RuntimeError("Unsupported BEQ manifest schema")

version = manifest["version"]
index_path = manifest["index"]
if index_path != f"{version}/index.json":
    raise RuntimeError("Unexpected BEQ index path")

index_response = requests.get(BASE + index_path, timeout=20)
index_response.raise_for_status()
index_bytes = index_response.content
if hashlib.sha256(index_bytes).hexdigest() != manifest["index_sha256"]:
    raise RuntimeError("BEQ index checksum mismatch")

index = index_response.json()
if index.get("schema_version") != 1 or index.get("version") != version:
    raise RuntimeError("BEQ index version/schema mismatch")

needle = "example movie".casefold()
matches = [
    entry for entry in index["entries"]
    if needle in entry["title"].casefold()
    or needle in entry["author"].casefold()
]

# Fetch payload only after the user chooses a matching entry.
selected = matches[0]
payload_url = f"{BASE}{version}/entries/{selected['id']}.json"
payload = get_json(payload_url)

if payload.get("title") != selected["title"]:
    raise RuntimeError("BEQ payload does not match index entry")

for filt in payload["filters"]:
    print(filt["type"], filt["freq"], filt["gain"], filt["q"])
```

## Example client (JavaScript)

```javascript
const BASE =
  "https://mase1981.github.io/uc-intg-monoprice-htp1/beq/";

const manifestResponse = await fetch(BASE + "manifest.json");
if (!manifestResponse.ok) throw new Error("Unable to load BEQ manifest");
const manifest = await manifestResponse.json();

if (manifest.schema_version !== 1) {
  throw new Error("Unsupported BEQ manifest schema");
}

const indexResponse = await fetch(BASE + manifest.index);
if (!indexResponse.ok) throw new Error("Unable to load BEQ index");
const index = await indexResponse.json();

if (index.version !== manifest.version) {
  throw new Error("BEQ index version mismatch");
}

// Search locally; fetch the selected payload only after user selection.
const selected = index.entries.find(
  entry => entry.title.toLowerCase().includes("example movie")
);

if (selected) {
  const payloadUrl =
    `${BASE}${manifest.version}/entries/${selected.id}.json`;
  const payloadResponse = await fetch(payloadUrl);
  if (!payloadResponse.ok) throw new Error("Unable to load BEQ payload");
  const payload = await payloadResponse.json();
  console.log(payload.filters);
}
```

The Python example verifies the index SHA-256. A browser client can do the same with Web Crypto (`crypto.subtle.digest`) if integrity verification is required. The manifest's checksum covers the exact index bytes, not a re-serialized JSON object.

## Caching and versioning

- The manifest is the discovery document. Refresh it periodically to discover a new catalogue version; do not assume its contents are immutable.
- The index and entry payloads are stored under the version directory. Their URLs are version-specific, so clients can cache them by full URL.
- The catalogue version is derived from the SHA-256 of the source catalogue. A changed source produces a new version directory.
- The index checksum in the manifest allows a client to detect a truncated, stale, or mismatched index.
- When the version changes, discard cached index-derived state and avoid mixing entry payloads from different versions.
- A practical client policy is to keep the manifest in memory for a limited interval (the current HTP-1 client checks it on a 24-hour interval), cache the versioned index for that version, and cache selected payloads on demand. A shorter manifest refresh interval gives faster update discovery.
- If a payload request returns 404 while using a previously loaded index, refresh the manifest/index once and retry only if the entry ID is still present.

Do not assume a specific CDN/browser cache lifetime. The publisher controls deployment, while GitHub Pages/CDN caching behavior may delay visibility of a new manifest.

## HTTP, errors, and security

- Use HTTPS and normal certificate-chain and hostname verification. Do not disable TLS verification.
- Use GET requests. The catalogue is read-only.
- Apply finite connection/read timeouts and handle non-2xx responses.
- Treat malformed JSON, unknown schema versions, invalid IDs, checksum mismatches, and inconsistent version fields as catalogue errors; do not apply a payload that fails validation.
- A 404 for an entry can mean the catalogue changed after the client loaded its index. Refresh the manifest/index once before treating it as a permanently missing entry.
- The static catalogue does not provide a search API. Download the compact index and perform title/author search locally.
- For a browser-based p3i UI, test cross-origin fetch access from the actual p3i origin before relying on direct browser requests. A server-side fetch from the p3i backend avoids browser CORS restrictions. This document does not assert a particular CORS response-header policy.

## Compatibility note for p3i

This feed is generated for the HTP-1 integration's supported PEQ filter types and ranges. p3i can reuse its catalogue metadata and payloads, but should independently validate filter compatibility with the target processor before applying anything. Do not assume HTP-1's 16-filter limit or numeric ranges apply to another device.

## Implementation references

The current publisher-side schema and generation logic are in:

- `intg_monoprice_htp1/browser.py` — manifest/index retrieval, checksum validation, and entry URL construction.
- `tools/build_beq_catalogue.py` — catalogue transformation, versioning, IDs, index, and payload generation.
- `tools/validate_beq_catalogue.py` — publisher-side validation of the generated catalogue.

These implementation files define the current schema if this document and implementation ever disagree.
