# Hosted BEQ catalogue

The Remote no longer downloads the upstream 39 MB catalogue JSON at startup.
A scheduled GitHub Actions workflow fetches the upstream database, validates
and transforms it, and publishes a compact static dataset to GitHub Pages.

The hosted layout is versioned:

- `beq/manifest.json` points to an immutable version directory.
- `beq/<version>/index.json` contains only the media ID, original title, author, year, audio types, and compact integer category offsets. Search matches the original title or author; the display name is constructed from title and author so different contributors’ versions remain distinguishable. Category offsets avoid storing category labels redundantly on every entry.
- `beq/<version>/entries/<id>.json` contains only the filter data needed to
  apply that selected BEQ.
- `beq/filterless-entries.txt` and `beq/filterless-entries.json` are
  downloadable reports of upstream records with no filters. These records are
  excluded from the Remote browse/search index and are not published as entry
  payloads, because they cannot be applied to the HTP-1.
- `beq/unsupported-entries.txt` and `beq/unsupported-entries.json` report
  records that the integration cannot apply: entries with a filter type that
  has no protocol mapping, or more than 16 filters. The HTP-1 PEQ UI documents
  seven filter types, but the current integration maps PeakingEQ, LowShelf,
  and HighShelf. Other types are an integration limitation, not a claim about
  hardware capability.
- `beq/adjusted-entries.txt` and `beq/adjusted-entries.json` list filters
  whose numeric values were normalized to the HTP-1 BEQ application limits.
  This follows the current HTP-1 native controller's BEQ handling (frequency
  10–20,000 Hz, gain −99 to +20 dB, Q 0.1–10), rather than rejecting valid
  catalogue entries because they exceed the narrower PEQ editor input ranges.
  The original filter values remain part of the legacy media-ID calculation.
  Malformed or non-finite source values still fail the build.

BEQ routing follows the receiver's current PEQ placement:

- **Pre:** Write the BEQ filter set to `sub1`, the HTP-1 LFE PEQ path. This
  operates before Dirac and remains eligible regardless of whether Dirac is
  On, Off, or Bypassed.
- **Post:** When Dirac is explicitly Off or Bypassed, duplicate the same BEQ
  filter set across every configured subwoofer output. The integration
  discovers these outputs from `speakers.groups` entries named `subN` with
  `present: true`; it does not assume a fixed subwoofer count. Post is refused
  while Dirac is On or when its state is missing/unknown.

The receiver must also permit BEQ: if `cal.allowBEQ` is present it must be
`"yes"`, and loading is refused while `cal.caltoolconnected` is true. The
catalogue browser and search use the same eligibility rules as the load
transaction. The integration never changes `peq.location`.

PEQ allocation is deliberately non-destructive. A band is reusable only when
it is tagged `beq: true` (owned by a previous BEQ) or its complete coefficient
tuple is exactly neutral: `Fc=100`, `gaindB=0`, `Q=1`, and
`FilterType=0`. A zero-gain band with a non-default frequency, Q, or filter
type is preserved as user configuration, including a possibly bypassed filter.
The receiver's slot-level `valid` field is not used to determine whether a
BEQ filter is populated.

The integration plans allocations independently for every target channel and
checks that all channels have enough capacity before sending anything. If one
channel is full or malformed, the entire load is rejected; no partial BEQ
writes are sent. Untagged/orphaned bands are not automatically cleaned up.
Users can remove those filters manually if they need to free PEQ capacity.

When clearing or replacing a BEQ, the integration resets only BEQ-marked bands;
it does not alter unrelated PEQ bands or switch PEQ off. Cleanup recognizes
legacy BEQ markers on channels used by earlier integration versions, while new
filters follow the current Pre/Post routing policy.

The integration verifies the index SHA-256 before using it and fetches an
individual entry only when selected. It keeps a bounded 12-entry in-memory
LRU cache. Browse and search never download filter payloads. The integration
does not prefetch the catalogue on connection.

## Publishing

The `Publish BEQ catalogue` workflow runs daily and can be started manually.
Before the first publication, enable GitHub Pages in repository Settings →
Pages and set the build and deployment source to **GitHub Actions**. The
`actions/configure-pages` step reads the Pages configuration; it does not
enable Pages on a repository where Pages is disabled. The workflow deploys
generated static files; Pages itself does not execute refresh logic.

The manifest is published with the immutable versioned data in the same Pages
deployment, so clients cannot combine an index and entry files from different
catalogue versions. It includes counts and report paths for filterless, integration-unsupported,
and value-adjusted entries. A failed fetch, validation, or transform prevents deployment.

## Upstream data and attribution

The generated data is derived from the BEQCatalogue database and BEQ filter
records maintained by Matt Khan in:

- https://github.com/3ll3d00d/beqcatalogue
- https://github.com/3ll3d00d/beqfilters

Both upstream projects provide MIT license notices. The publishing workflow
copies those notices alongside the generated catalogue. The integration's
own source code remains under its existing MPL-2.0 license.
