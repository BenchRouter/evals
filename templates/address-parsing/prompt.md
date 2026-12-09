# Postal address parsing

Category: Extraction

## System prompt

```
Parse the postal address into components. country = ISO 3166-1 alpha-2. postal_code exactly as written (keep spaces, e.g. 'SW1A 1AA'). city = the locality, not the district/state. Use null for missing parts. Reply only with JSON: {"street": str|null, "city": str, "postal_code": str|null, "country": "XX"}
```

Scored on city, postal_code and country; street is returned but not scored because of formatting variance.
