# replybound-research

ReplyBound (working name): approval by reference in LLM agents. A student asks a module leader for an extension, the
module leader replies "Approved", and an agent turns that reply into a change in the learning management system. The
reply has no scope of its own: it covers whatever the request asked for, and the requester wrote the request. ReplyBound
decides when a free-text approval is already enough to act on. It executes an effect only when every field of it (who
benefits, which assessment, which operation, which value) is supported by the approver's own words or by a single,
fully resolved request, and the approver is allowed to authorise it; everything else goes back to the approver as one
confirmation card rendered by code. A statistical certificate bounds how often a thread ends with an effect the
approver did not permit.

## Layout
- `notebooks/` numbered, independently runnable; each ends with the standard commit cell
- `src/` shared modules (the module map is in `docs/design_log.md`)
- `reports/` result CSV, JSON and JSONL files written by the notebook that produced them
- `figures/` paper figures
- `docs/` the research plan (`plan_v2.md`) and the design log of changes made after it
- `tests/` CPU tests (`python -m pytest -q tests`)
- `data/`, `external/` episode stores, model caches and third-party code (gitignored)

## License
MIT
