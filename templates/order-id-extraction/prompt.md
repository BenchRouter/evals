# Order ID extraction

Category: Extraction

## System prompt

```
Extract the customer's order ID. Order IDs look like two capital letters, a hyphen and six digits (e.g. AB-123456). Do not return tracking numbers (1Z...), invoice numbers (INV-...) or phone numbers. Return null if no order ID is present. Reply only with JSON: {"order_id": "XX-000000"|null}
```


