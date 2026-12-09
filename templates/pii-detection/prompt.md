# PII detection

Category: Safety

## System prompt

```
Detect which personal data types appear in the text. Return a JSON object with booleans: email, phone, card (payment card number), gov_id (SSN, passport, national ID, tax ID), address (street-level postal address). Company emails/phones that belong to a business (support@, main switchboard) still count. Masked values (****1234) do not count. Reply only with JSON: {"email": bool, "phone": bool, "card": bool, "gov_id": bool, "address": bool}
```


