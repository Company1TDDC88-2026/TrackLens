# Architecture

This directory holds the Architecture Notebook, the document that describes the system architecture.

- [00-index.md](00-index.md): title, owner, status and version of the document.
- [01-architecture-notebook.md](01-architecture-notebook.md): goals, decisions, mechanisms and views, with the architecture diagrams.
- [diagrams/](diagrams/): the notebook's diagrams. Each `.mmd` file is the Mermaid source of the `.png` with the same name.
  After editing one, draw its image again with `npx -p @mermaid-js/mermaid-cli@11.4.2 mmdc -i diagrams/<name>.mmd -o diagrams/<name>.png -s 2 -b white`.
  Every `.mmd` file starts with the same settings block, which gives the ELK layout, straight arrows and the neutral theme; copy it into a new diagram, and draw arrows between boxes, not to a group's frame, which the ELK layout draws wrongly.
- [Architecture_v0.1.pdf](Architecture_v0.1.pdf): the first architecture sketch, from 20 September 2026.
  It is kept for history and is replaced by the Logical view in the notebook.

Single decisions are recorded in [../decisions/](../decisions/), and data shapes in [../design/](../design/).
