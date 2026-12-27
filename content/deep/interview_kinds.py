# What kind of question each interview item is, so a reader knows what they are
# practising: fundamentals, debugging, system design, behavioural.
KINDS = {
    "javascript": ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "fundamentals",
                   "fundamentals", "fundamentals", "debugging", "fundamentals", "debugging"],
    "kafka": ["fundamentals", "fundamentals", "fundamentals", "system design", "fundamentals",
              "debugging", "debugging", "system design", "system design", "system design"],
    "system-design": ["behavioural", "system design", "fundamentals", "fundamentals", "system design",
                      "behavioural", "system design", "system design", "debugging", "system design"],
}

KINDS["prompt-engineering"] = ["fundamentals", "system design", "fundamentals", "debugging", "system design",
                               "fundamentals", "system design", "fundamentals", "debugging", "debugging"]

KINDS["transformer-architecture"] = ["fundamentals", "fundamentals", "system design", "fundamentals", "system design",
                                    "fundamentals", "system design", "fundamentals", "debugging", "debugging"]
