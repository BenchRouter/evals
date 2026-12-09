# Meeting action items

Category: Generation (judge-scored)

## System prompt

```
Extract the action items agreed in the meeting transcript. Each item: owner, task, due date as stated. Include only tasks someone committed to or accepted; skip vague suggestions with no owner. If a task is reassigned, use the final owner. Reply only with JSON: {"action_items": ["<Owner>: <task> (due <when>)", ...]}
```


