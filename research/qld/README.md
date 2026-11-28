# Queensland archive expansion: research data

Raw source extracts and the consolidated Queensland database, built by `tools/expansion/build_state_db.py` (FCA_STATE=QLD) and exported by `export_state_leads.py`.

## Licences of the files in this folder
- `cinematreasures.json`: facts only from Cinema Treasures (name, place, status, size, operators, architects, styles). No descriptions or photos.
- `qhr.json`, `qhr-cinemas.json`: Queensland Heritage Register export (data.qld.gov.au), **CC BY 4.0**, © State of Queensland. `qhr-cinemas.json` is the hand-checked list of register places whose history records cinema use.
- `geonames-qld.json`: GeoNames postal codes, CC BY 4.0. Used for suburb and postcode lookup and approximate town-centre markers.
- CAARP (CC BY-NC-SA 3.0): the 21 Queensland venues come from the CAARP venue list in `research/vic/caarp-part1.json`. Their venue pages (dates, capacity) have not been collected yet.
