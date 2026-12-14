# LGD cascading geography (rural + urban)

Static JSON files and a single-page picker for India's Local Government Directory (LGD) geography, built for beneficiary mapping.
Live page: https://davidprincedavidprince-debug.github.io/lgd-geography/

Each JSON file holds one dropdown level, so the page loads only what the user opens.
`c` = LGD code, `n` = name. Extra fields: `no` = ward number, `t` = ULB type, `s` = village status (only if not Inhabitant), `w:0` = ULB has no wards in LGD.
Always store the LGD codes, not the names.

## Dropdown chains

| Sector | Level 1 | Level 2 | Level 3 | Level 4 |
|---|---|---|---|---|
| Rural | `data/states.json` | `data/<state>/rural/districts.json` | `data/<state>/rural/<district>/subdistricts.json` | `data/<state>/rural/<district>/<subdistrict>/villages.json` |
| Urban | `data/states.json` | `data/<state>/urban/districts.json` | `data/<state>/urban/<district>/ulbs.json` | `data/<state>/urban/<district>/<ulb>/wards.json` |

Coverage: 36 states and UTs (state codes 1-38; 25 and 26 are unused). Chandigarh has no villages and Lakshadweep has no urban bodies, so those lists are empty.

## How the data was made (in order)

1. **Main build** - `python tools/build_lgd_tree.py <folder_with_state_zips> .`
   Input: one LGD zip per state (6 files each: district, sub-district, village, ULB, ward, ward-with-coverage).
   Output: the `data/<state>/rural` and `data/<state>/urban` JSON tree, plus `data/_qa/<state>.json` (counts and notes).
   - Urban districts come from LGD's ward-coverage file, because the plain ULB and ward files have no district.
   - About 158 ULBs have no district in LGD. Each is listed under a pseudo-district named `$<ULB name>` (code `U<ULB code>`), with its type and "no wards available".
   - A ULB with no wards gets a placeholder ward `<ULB name> (no wards)` (code `0`).
   - A ULB that spans several districts appears under each of them.
   - Districts without villages are left out; duplicate villages are ignored; corrupt or missing files are noted in the QA file.
2. **City-village filter** - `python tools/urban_villages.py <folder_with_category_xlsx> .`
   Input: LGD "All Villages of State category-wise and Urban villages mapped with urban local bodies" (one state or all-India `.xlsx`).
   Writes new files only: `data/<state>/urban_villages.json` (village codes to hide in Rural mode), `data/<state>/hidden_areas.json` and `data/_qa/<state>_urban_villages.json`.
   - Rule: hide villages LGD labels **Urban**. Villages labelled **Both** or **Unmapped** stay visible.
   - Hand-picked extra villages come from `tools/urban_overrides/<state code>.txt` (one village code per line, text after `#` is a label). Current lists: Delhi (7, all 353 villages), Sikkim (11, Gangtok localities and three bazaars), Assam (18, town-named villages plus Guwahati/Dispur; census towns marked "(Ct)" are kept because they have no municipal ward).
3. **Hidden areas from the tree** - `python tools/hidden_from_tree.py .`
   Rewrites `hidden_areas.json` from the data the page actually loads: a sub-district is hidden only if every village in it is hidden, and a district only if all its sub-districts are hidden.
   Always run this after step 2.

Order: step 1 (only if the zips changed), then 2, then 3, then `git status` to check that only the states you expect changed.

## What the page does

- Rural and Urban tabs; multi-select at every level; search inside each list.
- Rural mode applies the hide files, so city villages (for example Velachery in Chennai) do not appear. Households in a city should use Urban mode and pick their ward.
- Submit adds the selections to a table. A city listed under two districts is counted once.
- Each table row has a DIZ/IIZ dropdown (marked with *). Save downloads a CSV and is enabled only when every row is tagged.
- Optional checkbox hides uninhabited villages.

## Checks done

- Every village, ULB and ward in the original zips is present in the tree for all 36 states, with nothing missing or extra.
- No broken links, empty child lists or orphan files; no village appears under two sub-districts; no ward code belongs to two different ULBs.
- Page-level checks: a ward reached through two districts adds one row; empty lists show "Nothing matches".

## Known limits

- LGD gives ward numbers only, not area names. A household needs its ward number from a tax bill or voter ID.
- Census towns (marked "(Ct)") and outgrowths ("(Og)") are governed as villages and have no municipal ward, so they stay in Rural mode.
- Villages LGD leaves "Unmapped" are kept visible. Only Delhi, Assam and Sikkim were reviewed by hand; a city village in another state may still show in Rural mode.
- Some village names match a town name in the same district (for example Ariyalur in Tamil Nadu). They are different records.

## Updating and publishing

1. `git pull`
2. Make the change (or rebuild with the steps above).
3. `git status` and check the list of changed files.
4. `git add -A`, `git commit -m "message"`, `git push`
GitHub Pages serves the `main` branch; changes appear on the live page after a minute or two.
