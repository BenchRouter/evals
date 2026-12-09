# Resume field extraction

Category: Extraction

## System prompt

```
Extract from the resume snippet: current_title (the most recent role's title), current_employer, and years_experience (total professional years as an integer, summing roles; ignore education and internships, including non-English titles such as Becario/Praktikant/Stagiaire). Reply only with JSON: {"current_title": str, "current_employer": str, "years_experience": int}
```

PhD and internships are excluded from years_experience.
