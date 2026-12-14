# Hallway replay expectations

`hallway-rule-events.json` freezes the three Human wrong-way events that the
saved hallway rule (`samples_data/replay/hallway-rule.json`) gives for one cycle
of `samples_data/derivation/hallway-3-away-3-toward.jsonl`. Track IDs are
fictional; person attributes were removed in the existing anonymized input.

The expected output is not regenerated from the detector during tests. The
replay shifts timestamps and assigns unique track IDs for each cycle, and
recomputes their event IDs with the shared helper (`company1.store.event_id`),
while keeping these reviewed classifications and times. Updates require review
against the fixture and requirements, rather than accepting current output.
