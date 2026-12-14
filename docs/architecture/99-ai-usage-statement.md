# AI usage statement

## What we used AI for

We used Claude Code (Anthropic) while writing the notebook.
It drafted sections and status updates from the code on `main`, the merge requests and the issues, and checked each statement against the source it cites.
It wrote the Mermaid files of the three diagrams and rendered them as images, wrote the filter that lets long code break in the PDF, and drafted the fixes of the inspection findings (#399).
For version 1.1 it drafted the updates since 1.0 (#660, #723, #828): sprint 3 as built, and the sprint 4 decisions with ADRs 0020 to 0022. It drafted the replies to the core teams' sprint 4 proposals, and it drew and rendered the sprint 4 direction diagram, checking it as an image.
For version 2.0 it drafted the as-built updates since 1.1 (#987, #1242, #1294, #1295, #1329), ADRs 0023 and 0024, and the architect's dated updates of ADRs 0016 and 0018 to 0022. It redrew the four diagrams with the ELK layout after the mentor found the old ones hard to read, and checked each one against `main` as an image.

## What we did ourselves

We made the architectural decisions, recorded in the ADRs, and chose what the notebook covers and how it is structured.
Every AI draft was read, corrected where needed and approved by us before it was committed.
The inspection was done by people: two inspectors read the PDF against the checklist and logged the findings, and the moderator decided the action for each one.
For 1.1 we agreed the sprint 4 decisions with the core teams. People reviewed the result: Gustav Kölerud reviewed the change to ADR 0018, Johan Larsson the frame rules runtime, and Johan Löttiger the whole sprint 4 MR.
For 2.0 we agreed the moves to frames (Sudden scatter, Gathering, Tailgating and Man down) and the Blocked camera view check with the core teams and the requirements owners, and the customer approved that check in writing (#1264). Isak Gunnarsson inspected 2.0 against the checklist and approved it without findings (#1243).

## What we learned

A draft can read well and still be wrong about the system.
The inspection found statements that the code or the cluster no longer supported, such as the health routes the UI polls (F-10) and the NetworkPolicies of the cluster (F-19), so every statement needs a check against its source, and the statuses need an update when the code changes.
We also learned that the PDF is what readers see: diagrams and tables that looked right on GitLab did not render or ran over in the PDF (F-03 to F-08).
In 1.1 an answer drafted from earlier conversation contradicted a written decision, and a reply to a team had to be corrected the same day. Since then every answer is checked against `main` and GitLab before it is sent. The reviews also found a 600 s limit that the first design could exceed, which only arithmetic on the actual prune intervals showed.
In 2.0 a second check of the redrawn diagrams against `main` found two errors before they were committed: the Query API also writes the event store, and the Operator UI had been drawn outside the system. A diagram needs the same check against its source as the text. The requirements on GitLab also changed on the day 2.0 was prepared, so the last as-built pass was checked against GitLab that day (#1329).
