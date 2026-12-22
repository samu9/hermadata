# Hermadata mockup adoption plan

Hermadata is a desktop-first web application. The goal is to help staff find the right animal, check its details and complete daily work without losing their place. Keep the existing React application, FastAPI service, Italian terminology and record URLs. Adapt the same workflows to smaller screens.

**Status:** [PR #67](https://github.com/samu9/hermadata/pull/67) implements the first phase. The remaining phases are proposals for separate, reversible releases. Accepting the compact list opts a user into that list only.

## Original concepts

The two images below were generated under the Homefully name. They show four views of Hermadata workflows. Keep Hermadata branding and use real application data and permissions. The sample names, dates, counts and statuses vary between images.

### Desktop · Animali and selected record

![Desktop concept showing search, a filtered list and Luna's preview on the right](images/desktop.png)

Keep the selected row visible beside the preview. The concept drops several fields staff use to compare records. Keep the full microchip, municipality and province, intake date and reason, stage and applicable exit and deletion details in the table.

### Adaptive web · Bacheca, Animali and Scheda

![Three phone concepts showing the present count and recent arrivals, animal search with thumbnails, and Luna’s record with a completion action](images/mobile.png)

| Screen | Adopt | Adapt for Hermadata | Phase |
| --- | --- | --- | --- |
| Desktop Animali | Photo, compact rows, selection and side panel | Keep filters, printing and variable columns. Let the menu collapse. | 1–2 |
| Phone Animali | Search, touch-friendly rows, filter count | Retain access to all fields and authorized presence states. | 2 and 5 |
| Scheda | Photo, identity, focused warning and next action | Preserve the full record, permitted tabs and separate edit and exit flows. | 3 |
| Bacheca | Present count, intake shortcut and recent records | Preserve period statistics, geographical scope and reports. | 4 |
| Shared navigation and styling | Clear active destination, restrained colors and illustrations | Keep desktop navigation primary. Trial phone navigation and visual changes independently. | 5–6 |

## 1. Pilot the compact list

**In PR #67.** [AnimalsPage](../../frontend/src/pages/AnimalsPage.tsx) offers *Prova la vista compatta* or *Mantieni la vista classica*. The classic list remains the default. The browser remembers the choice per username. Users can switch back from the page header. The desktop menu's collapsed state lasts for the browser tab session.

In the [list](../../frontend/src/components/animal/AnimalList.tsx), select a row to preview it or follow its name to open the record. *Anteprima* opens the first result when closed and closes the panel when open. Check that *Apri scheda* opens the selected animal. The [preview](../../frontend/src/components/animal/AnimalListPreview.tsx) docks when the content area has at least 1,016 px. Below that it opens as a drawer. Extra history columns may scroll inside the table.

### Implementation screenshots

Chrome captures from the PR build use fictional records and sample photos. The desktop shows expanded navigation. Both laptop sizes show the collapsed menu.

![Hermadata at 1366 × 768 with compact filters, an icon rail and Luna’s docked preview](images/laptop-open.png)

| Viewport | Preview closed | Preview open |
| --- | --- | --- |
| Desktop · 1920 × 1080 | [Full table](images/desktop-closed.png) | [Docked preview](images/desktop-open.png) |
| Laptop · 1366 × 768 | [Full table](images/laptop-closed.png) | [Docked preview](images/laptop-open.png) |
| Laptop · 1280 × 720 | [Full table](images/small-closed.png) | [Docked preview](images/small-open.png) |

**Before expanding the pilot**, compare both views against the same staging records. Check page totals, sorting, filters, printed rows and print options for present, departed, mixed and deleted lists. Test a user restricted to one municipality and a user who can see only departed animals. Verify missing photos, image replacement and removal, unnamed animals and long Italian labels. Confirm that the original image still opens and that list rows request thumbnails. Deploy the backend with Pillow before enabling the pilot.

## 2. Make lookup faster

Add *Cerca per nome, codice o microchip* above the table. Extend the [search model](../../backend/hermadata/repositories/animal/models.py) and [repository](../../backend/hermadata/repositories/animal/animal_repository.py) so a term can match any of those three fields across all authorized pages. Apply the other filters to those matches. Preserve leading zeros in identifiers. Use identical criteria for the count, results and printout.

Keep *Presenti*, *Non presenti* and *Eliminati* available according to permissions. If introducing *Tutti*, define it as all permitted, non-deleted records. Keep detailed filters and display their active count when collapsed. Reset pagination on a new search and restore the query, page, scroll position and selected row after returning from the record.

**Ready when** a desk operator can find a chip beyond page one, distinguish two animals with the same name, open a record and return to the same row. Test keyboard selection, Enter to open, Escape to close and focus returning to the row. Clear stale selections when the result set changes.

## 3. Connect the record to the next task

Start with [Panoramica](../../frontend/src/components/animal/AnimalRecord.tsx). Put the animal code, name, species, sex, age and current structure beside a modest photo. On short screens keep identity and the next action above the fold. Preserve Documenti, Galleria, Eventi, Dati sanitari, Modifica and Uscita wherever available. Keep existing deep links and permissions.

Use the [existing intake rules](../../frontend/src/components/animal/AnimalOverviewMessages.tsx) consistently in the list, preview and record. Show the current stage separately from data quality. The mockup shows a completed date alongside an incomplete intake warning. Derive both from the same saved record.

| Condition | Display | Next action for authorized staff |
| --- | --- | --- |
| Entry date missing | Data da inserire | Completa ingresso |
| Date present, chip expected but code missing | Dati chip mancanti | Aggiungi microchip |
| Explicitly recorded without a chip | Senza chip | Informational only |
| No name or photo | Internal code or species icon | Open the same record as usual |

Preserve quick intake. After a successful save, offer the next missing field. Keep edits on validation failure and prevent duplicate submissions. Handle transfers, temporary placements, permanent adoptions and returns through their existing checks and confirmation steps.

**Ready when** saving once updates the preview, full record and list after reload. Test read-only access, multiple missing fields, a failed save, a transfer and a temporary adoption followed by return.

## 4. Prioritize daily work on Bacheca

In [HomePage](../../frontend/src/pages/HomePage.tsx), make *Presenti oggi* open the corresponding list with the same structure and geographical scope. Keep *Animali ospitati*, *Nuovi ingressi* and *Adozioni* with their date range visible on desktop. On narrow screens show today's count, the permitted creation action and recent records first.

Distinguish creating an animal from recording another entry for a known animal. Label recent records according to the actual query. Give *Vedi tutti* the same filters. Show loading, unavailable and confirmed zero separately. Route report shortcuts to the correct permitted report or use one *Estrazioni* link. Remove any backup shortcut that only opens exports.

**Ready when** staff can reconcile counts and opened lists against known fixtures, including future exits, re-entry and temporary placements. Changing the period must leave today's count independent of that period. Check that a restricted user sees no unauthorized counts or actions.

## 5. Adapt the workflows to phones and tablets

Trial compact rows with a photo, name or code, stage and specific warnings. Keep secondary fields one tap away and retain the full table option. Reuse the search and filters from phase 2. Open one record at a time and restore the list on Back. Keep a contextual action reachable without covering the last field or the on-screen keyboard.

Test a bottom bar with *Bacheca*, *Animali*, *Rubrica* and *Altro*. Group permitted *Adottanti* and *Veterinari* under *Rubrica*. Put *Estrazioni*, profile and permitted administration under *Altro*. Hide empty groups and retain direct desktop links in the [side menu](../../frontend/src/components/layout/SideMenu.tsx).

**Ready when** staff can look up an animal, verify its code and complete an intake at 360, 390 and 768 px without losing filters or scrolling the page sideways. Verify portrait and landscape, large text, touch targets and keyboard access. Retain the current mobile drawer if the bottom bar slows common tasks.

## 6. Trial the visual style and decide on defaults

Test the forest-green actions, sage selection and warm backgrounds on one page first. Keep text and icons alongside status colors. Use tabular numerals for identifiers and dates. Trial serif type only for page headings. Reserve illustrations for Bacheca or empty states and keep operational rows dense. Use approved Hermadata assets and real profile photos in production.

Compare against the existing theme for contrast, visible focus, long labels, zoom and print readability. Apply successful choices through shared theme settings. Keep the theme trial independent of the list preference.

## Release and rollback

1. **Establish a baseline.** With the same sample records, time a chip lookup, comparison of two animals, intake completion and filtered print in the classic UI. Record errors, missed fields and steps that require help.
2. **Pilot one phase at a time.** Use a separate PR for each change. Include before/after screenshots at the sizes above, automated checks for changed behavior and a short desk and phone walkthrough. Use fictional data in screenshots. Test server-side permission denial as well as hidden controls.
3. **Decide with staff.** Advance when staff can complete the affected tasks without help, lookup and intake are at least as fast as the baseline, and there are no discrepancies in counts, exports, permissions or saved records. Record feedback and the decision in the phase PR.
4. **Keep a way back.** For phase 1, switch to *Torna alla vista classica*. For later pilots keep the previous route or presentation available until acceptance. If a release exposes unauthorized information or risks duplicate writes, stop the pilot and revert the affected change. Preserve saved records and compatible API responses.
5. **Change defaults separately.** Review each successful pilot before proposing a default change. Preserve explicit user choices. Retire a classic workflow only after its replacement passes the same checks and staff confirm it covers their work.
