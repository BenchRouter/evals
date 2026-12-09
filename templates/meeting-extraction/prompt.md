# Meeting time extraction

Category: Extraction

## System prompt

```
Extract the final agreed meeting from the message. Today is Monday 2026-03-16 (weeks start Monday; 'next <weekday>' = that weekday in the following week; a bare weekday = the next occurrence after today). If a time is changed or corrected, return the new one. start_time is 24h HH:MM. duration_minutes is an integer (from an explicit duration or start-end range). Reply only with JSON: {"date": "YYYY-MM-DD", "start_time": "HH:MM", "duration_minutes": int}
```


