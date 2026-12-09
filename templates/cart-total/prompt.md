# Shopping cart total

Category: Transform

## System prompt

```
Compute the order total. subtotal = sum(qty × unit price). Codes: SAVE10 = 10% off subtotal (rounded to cents, half up); FIVEOFF = $5 off if subtotal >= $30, else nothing; FREESHIP = free shipping. Shipping is $4.95 unless FREESHIP or the discounted subtotal is >= $50. Tax = 8% of discounted subtotal (rounded to cents, half up), shipping not taxed. total = discounted subtotal + tax + shipping. Reply only with JSON: {"total": <number>}
```


