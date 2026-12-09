# System prompt

```
Extract fields from the invoice or receipt text. The text may come from OCR and contain noise. Reply only with JSON: {"vendor": string (the business that issued the document, as written), "invoice_number": string (as written, or null if absent), "date": "YYYY-MM-DD" (issue date; null if absent), "currency": ISO 4217 code (null if it cannot be determined), "total": number (final amount due or paid after discounts, including tax and tips; if a partial payment is shown, the remaining balance due; null if absent)}
```
