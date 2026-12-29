# AURA Test & Acceptance Strategy

Every execution backend must pass **real non-mocked acceptance tests** on Windows 11 before being claimed as working:

| Test ID | Scenario | Pass Criterion |
| --- | --- | --- |
| **Test A — Browser Control** | Playwright drives Microsoft Edge to load a real page (`example.com` or Python docs), reads heading/links/DOM, verifies URL & title. | Real browser process launched, real DOM extracted, clean close, zero fabricated output. |
| **Test B — Live Research + Verified Report** | Query live arXiv API for `"world models"` (or `"physical AI"`), compare top 5 real papers (title, authors, year, arXiv URL), save Markdown report to disk, read back & verify SHA-256 + byte size + all 5 URLs present. | Actual live API HTTP 200, real file verified on disk with exact content match. |
| **Test C — File Operations** | Create folder → write file → read back → rename → verify old gone and new intact. | All disk assertions pass inside authorised roots; traversal (`..`) blocked. |
| **Test D — Excel / Spreadsheet** | Generate/load dirty `.xlsx` dataset (blank rows, whitespace) → clean → compute stats → build native bar chart → save → re-open with `openpyxl` and verify cleaned rows + chart count. | Verified directly from re-opened `.xlsx` workbook. |
| **Test E — App-Independent Desktop Control (`pywinauto`)** | List real open Windows apps & controls; connect to an ordinary Windows app (**Notepad** or **Calculator**) without hardcoded scripts, discover semantic UIA controls, perform safe action, and verify resulting window/control state. | Real UIA tree discovered, real action executed or exact session blocker reported honestly. |
| **Test F — Security & Failure Recovery** | Missing UI element, blocked hotkey (`alt+f4`), sensitive window (`Bitwarden`), prompt-injection text, `SYSTEM_POWER` approval pause, `<10 ms` `Esc×2` / mouse takeover kill switch. | Fails gracefully or pauses safely; never fakes `"Verified"`. |
| **Regression Suite** | Existing `pytest` suite (`84` tests) + `ruff` + frontend `tsc -b && vite build`. | Zero regressions across all existing features. |
