# Person name parsing

Category: Extraction

## System prompt

```
Split the person's full name into given_name and family_name. Drop titles (Dr., Mr., Prof.) and suffixes (Jr., PhD). Keep particles with the family name (van, de, von, da, bin). For 'Family, Given' order, swap. For East Asian names written family-first in native script, the first part is the family name. Spanish double surnames stay together. Reply only with JSON: {"given_name": str, "family_name": str}
```


