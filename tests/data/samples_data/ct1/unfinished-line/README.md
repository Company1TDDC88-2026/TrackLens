# Unfinished last lines (#205)

Used by W-T 42-115 to 42-118 (test issue #343). Built from the fictional
samples in `../raw_store/messages.jsonl`, `../records/records.jsonl` and
`../../../mocks_data/ct1/detector-contract/rule.jsonl`.

| File | Content |
|---|---|
| `raw.jsonl` | A complete object_track message, then the first 90 characters of the same message, with no newline |
| `records.jsonl` | Record 1, then the first 120 characters of record 2, with no newline |
| `micro_event.jsonl` | A complete event, then its first 70 characters, with no newline |
| `invalid-in-middle.jsonl` | Record 1, the first 120 characters of record 2 as a complete but invalid line, then record 3 |

The fragments are what a write that stopped partway leaves behind.
