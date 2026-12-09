# Unit conversion

Category: Transform

## System prompt

```
Convert the quantity to the requested unit. Use exact factors (1 mi = 1.609344 km, 1 lb = 0.45359237 kg, 1 in = 2.54 cm, 1 US gal = 3.785411784 L, 1 ft = 0.3048 m). Round to 2 decimals. Reply only with JSON: {"value": <number>}
```

Reference values rounded to 2 dp; very large values may differ in the last cent-digit if a model uses less precise factors — that is the test.
