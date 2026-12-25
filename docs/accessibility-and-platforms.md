# Accessibility and Platform Notes

Checked 25 Dec 2026 by automated tests and manual code review. This is not a formal accessibility audit.

HTML report:

* Language attribute, title, viewport, skip link, main landmark, heading order, table caption and scoped headers.
* No scripts, no external assets, inline style only.
* Dark mode colour scheme, visible text contrast by design, no colour only meaning.
* Repeated previews are text, redacted and truncated.
* Remaining risk: screen reader and keyboard testing with external users is still needed.

CLI:

* Help lists every command, input types, price config rule and privacy rule.
* Errors go to standard error with exit code 2 for usage and input errors, exit code 1 for budget failure, exit code 0 for success.
* Paths use Python pathlib. Tests cover spaces and Unicode in file names, nested output directories and refusal to overwrite the transcript or write through a symlink.
* Windows and macOS are not directly tested in this environment. Code avoids shell specific paths, uses UTF 8 with replacement on redact input, and writes UTF 8 output. CI matrix should test Linux, macOS and Windows once workflow push is unblocked.
