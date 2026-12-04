# Mapping tables

Lookup tables used by the eCH-0271 to DCAT mapping pipeline. All files are UTF-8 CSV with a header row and a comma delimiter.

| File | Maintained | Purpose |
|---|---|---|
| organisation_slugs.csv | manually | Organisation slug that is appended to dct:identifier |
| license_mapping.csv | manually | Licence text to licence URI |
| frequency_mapping.csv | manually | ISO 19115 maintenance frequency to EU frequency |
| theme_mapping.csv | manually | ISO topic category to EU data theme |
| language_mapping.csv | manually | ISO 639-2 language code to EU language |
| format_mapping.csv | manually | File extension of the shop URL to EU file type; the default row (HTML) is used for URLs without file extension |
| spatial_mapping.csv | manually | Area text (mri:extent description) to IRI for dct:spatial |

See the documentation in `docs/` for the rules and the open points.
