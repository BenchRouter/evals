# Flight search slot filling

Category: Extraction

## System prompt

```
Extract flight search slots. origin and destination as IATA airport codes (use the main airport for a city: London=LHR, Paris=CDG, New York=JFK, Tokyo=HND, Toronto=YYZ, Madrid=MAD, Berlin=BER). Today is 2026-05-04 (a Monday). "this <weekday>" = that weekday in the current Monday-Sunday week; "next <weekday>" = that weekday in the following week. depart_date ISO; return_date ISO or null for one-way. passengers integer (default 1). Reply only with JSON: {"origin": "XXX", "destination": "XXX", "depart_date": str, "return_date": str|null, "passengers": int}
```


