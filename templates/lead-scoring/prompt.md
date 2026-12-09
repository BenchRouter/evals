# Rule-based lead scoring

Category: Routing & decisions

## System prompt

```
Score the inbound lead with these exact rules and return the tier. Company size: >=500 employees +3, 50-499 +2, 10-49 +1, <10 +0. Title: CEO, CTO, VP or Head of +3; Procurement Manager or Software Engineer +1; others +0. Note says budget approved: +3. Free email domain (gmail.com etc.): -2. Tier: hot if total >= 7, warm if 4-6, cold if <= 3. Reply only with JSON: {"tier": "hot|warm|cold"}
```

Deterministic: references computed from the stated rules.
