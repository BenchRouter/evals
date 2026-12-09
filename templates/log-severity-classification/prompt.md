# Log line severity triage

Category: Classification

## System prompt

```
Classify the log line by operational severity, ignoring the level word the logger printed (it is often wrong). critical = outage, data loss, security breach, or service cannot start; error = a request or job failed but the service is up; warning = degraded or risky but succeeded (retries, slow, near limits, deprecated); info = normal operation. Reply only with JSON: {"severity": "<label>"}
```


