# 0013. Statistical detector config fingerprint

**Status:** Accepted, 2026-10-09
**Deciders:** Jonathan Blomqvist (CT3), Gustav Kölerud (CT1), Prithvi Raj A (Architect)
**Requirements:** FR-019, IF-006

## Context

Statistical events need a reproducible `config_version` for the detector
parameters `k`, `alpha`, `d_min` and `n_min` (#176, IF-006). The baseline
command (#177) already fingerprints those parameters in its training manifest.
The event producer and baseline command must use the same encoding so a
baseline's manifest can be checked against the evaluation config (#178).

Originally, `load_detector_config` preserved the numeric types read from JSON.
Its float annotations do not convert an integer input to a float. The original #177
encoding therefore assigns different fingerprints to equivalent settings such
as `d_min: 0` and `d_min: 0.0`. A fingerprint should identify the detector
parameter values consistently when a config file is rewritten.

## Decision

The four detector parameters are normalized when loaded by
`company1.config.load_detector_config(path)` (#198) and in the shared
`company1.config.config_version(config)` function before hashing. Both use
the same `integer_value` and `finite_value` helpers:

- `k` and `n_min` become integers. Integer values and integral floats are
  accepted; fractional values, booleans and other types are rejected.
- `alpha` and `d_min` become finite floats. Booleans, other types and non-finite
  values are rejected. Both positive and negative zero become `0.0`.

The fingerprint is the first 16 lowercase hexadecimal characters of SHA-256
over UTF-8 canonical JSON of those normalized values:

```python
json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
           allow_nan=False)
```

Thus `d_min: 0`, `d_min: 0.0` and `d_min: -0.0` have the same fingerprint,
as do `alpha: 1` and `alpha: 1.0`, or integral counts written as floats.
Whitespace and key order in the input file do not affect the fingerprint.
This is a project-specific Python JSON recipe, not an implementation of a
cross-language canonicalisation standard. The loader returns a `DetectorConfig`
with normalized values, so the detector runs with the values used for hashing.
Invalid values are rejected at load with a `ValueError` naming the parameter.
Parameter range validation is outside this encoding decision.

The baseline command and CT3 producer call this shared function. The producer
passes it to CT1's approved canonical event-id helper interface under #158.
The config fingerprint is separate from `Baseline.id`; the existing baseline
identity and statistical algorithm stay as defined in data model 02, sections 2.3–2.5.

## Consequences

- All eight checked-in CT3 config fixtures already use the normalized types
  and retain their fingerprints. Existing manifests generated from other
  representations, such as an integer-valued threshold, need to be rebuilt
  with this recipe before use with the updated producer or #178.
- A change to any detector parameter can change `config_version`, and therefore
  the event id once CT1's helper is adopted.
- Rewriting equivalent numeric values no longer changes `config_version`.
  Fractional counts are rejected instead of being truncated during hashing.
- The loader applies the same normalization (#198). A count written as an
  integral float, such as `k: 8.0`, becomes an integer usable as a list length
  and an index. Invalid values fail before reaching the detector. This does
  not change the fingerprint recipe or existing fixture fingerprints.
- Other producers or languages must reproduce these JSON bytes to reproduce
  this fingerprint. Any later encoding change needs an explicit compatibility
  decision and an update to the manifest and event contract.
- CT1's helper treats `config_version` as an opaque value and needs no change.
  CT1 and the architect confirmed this encoding in the review of !139 (#176).
  It is independent of the helper interface approved under #158 and the file
  naming agreed under #192. Loader/API integration remains pending under #158.

## Alternatives considered

- Preserve the original loaded numeric types. This retains every old #177
  fingerprint, but makes config identity change when equivalent values are
  rewritten as integers or floats.
- Keep separate implementations in the command and producer. This allows
  their identity encodings to drift and duplicates the same operation.
