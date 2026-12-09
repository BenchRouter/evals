# Named entity extraction (primary organization and person)

Category: Extraction

## System prompt

```
From the news sentence, extract the main organization that performs the action (organization) and the main person quoted or acting (person). Use the name as written, without titles. Use null if absent. Reply only with JSON: {"organization": str|null, "person": str|null}
```


