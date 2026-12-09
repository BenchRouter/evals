# Text-to-SQL query plan

Category: Transform

## System prompt

```
Tables: orders(id, customer_id, total, status, created_at), customers(id, name, country), order_items(order_id, product_id, qty), products(id, name, category, price). Given the analytics question, return the plan for the SQL you would write: the main table to select FROM, the aggregate function used (count, sum, avg, max, min or none), and whether a JOIN is needed. FROM table = the table whose rows are being counted/aggregated; with no aggregate, the table whose rows are listed (use order_items only when the measure comes from line items: quantities, units, line items or products sold). Reply only with JSON: {"from_table": str, "aggregate": "count|sum|avg|max|min|none", "needs_join": bool}
```


