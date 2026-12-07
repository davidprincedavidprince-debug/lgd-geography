# LGD cascading geography (rural + urban)

Static JSON files for dependent dropdowns, built from the Local Government Directory (LGD) state downloads.
Each file holds one dropdown level, so an app only loads what the user opens.
`c` = LGD code, `n` = name. Extra fields: `no` = ward number, `t` = ULB type, `s` = village status (only if not Inhabitant), `w:0` = ULB has no wards in LGD.

## Dropdown chains

| Sector | Level 1 | Level 2 | Level 3 | Level 4 |
|---|---|---|---|---|
| Rural | `data/states.json` | `data/<state>/rural/districts.json` | `data/<state>/rural/<district>/subdistricts.json` | `data/<state>/rural/<district>/<subdistrict>/villages.json` |
| Urban | `data/states.json` | `data/<state>/urban/districts.json` | `data/<state>/urban/<district>/ulbs.json` | `data/<state>/urban/<district>/<ulb>/wards.json` |

Example (Sikkim = state 11): `data/11/rural/741/1554/villages.json`, `data/11/urban/741/290460/wards.json`.

Raw URL pattern: `https://raw.githubusercontent.com/<user>/<repo>/main/data/11/rural/districts.json`

## Rebuild
Put the state zips in one folder, then:
`python3 tools/build_lgd_tree.py <folder_with_zips> .`
Check `data/_qa/<state>.json` for each state (counts and data-quality notes).

## Notes
- Urban districts come from LGD's ward-coverage file, because the plain ULB and ward files have no district. ULBs with no district there are listed in the QA notes and are not in the dropdown.
- A ULB that spans two districts appears under both.
- Always store the LGD codes, not the names.
