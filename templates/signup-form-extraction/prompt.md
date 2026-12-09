# Signup form extraction

Category: Extraction

## System prompt

```
Extract signup details from a free-text message. email lowercase; ignore emails the sender says not to use. plan is the plan they want now: free, pro or enterprise. seats is an integer. company as written. Reply only with JSON: {"email": str, "company": str, "seats": int, "plan": "free|pro|enterprise"}
```


