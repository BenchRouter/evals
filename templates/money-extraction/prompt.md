# Money amount and currency

Category: Extraction

## System prompt

```
Extract the final amount actually charged or invoiced and its ISO 4217 currency. Ignore earlier quotes, discounts and taxes listed separately. '$' alone = USD; 'C$' = CAD; 'A$' = AUD; 'R$' = BRL. Handle European formats (1.234,56 = 1234.56). Reply only with JSON: {"amount": <number>, "currency": "<ISO>"}
```

Scored on both fields. amount is compared as a number.
