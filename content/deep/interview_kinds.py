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

KINDS["tokens-embeddings-and-context-windows"] = ["fundamentals", "fundamentals", "system design", "fundamentals", "system design",
                                                  "system design", "debugging", "system design", "debugging", "debugging"]

KINDS["function-calling-and-structured-outputs"] = ["fundamentals", "fundamentals", "system design", "system design", "fundamentals",
                                                       "fundamentals", "debugging", "debugging", "system design", "debugging"]

KINDS["fine-tuning-lora-and-qlora"] = ["fundamentals", "fundamentals", "fundamentals", "system design", "fundamentals",
                                          "system design", "debugging", "debugging", "system design", "debugging"]

KINDS["multimodal-llms"] = ["fundamentals", "system design", "system design", "debugging", "debugging",
                              "fundamentals", "system design", "debugging", "system design", "system design"]

KINDS["model-selection-and-inference-optimization"] = ["system design", "system design", "fundamentals", "system design", "debugging",
                                                           "debugging", "system design", "system design", "fundamentals", "debugging"]

KINDS["supervised-and-unsupervised-learning"] = ["fundamentals", "fundamentals", "debugging", "fundamentals", "system design",
                                                     "debugging", "fundamentals", "fundamentals", "debugging", "system design"]

KINDS["regression-classification-and-clustering"] = ["fundamentals", "fundamentals", "fundamentals", "debugging", "fundamentals",
                                                        "system design", "debugging", "debugging", "system design", "debugging"]

KINDS["neural-networks-and-backpropagation"] = ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "debugging",
                                                 "debugging", "debugging", "system design", "fundamentals", "debugging"]

KINDS["pytorch"] = ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "debugging", "practical", "system design", "practical", "debugging", "debugging"]

KINDS["agent-frameworks"] = ["fundamentals", "fundamentals", "fundamentals", "system design", "debugging", "system design", "practical", "debugging", "debugging", "fundamentals"]

KINDS["vertex-ai"] = ["fundamentals", "practical", "fundamentals", "practical", "system design", "practical", "system design", "system design", "debugging", "practical"]

KINDS["cloud-run"] = ["fundamentals", "system design", "practical", "practical", "system design", "fundamentals", "fundamentals", "practical", "debugging", "debugging"]

KINDS["bigquery"] = ["fundamentals", "system design", "practical", "practical", "system design", "fundamentals", "practical", "debugging", "debugging", "practical"]

KINDS["reactjs"] = ["fundamentals", "fundamentals", "debugging", "debugging", "practical", "system design", "debugging", "practical", "system design", "fundamentals"]

KINDS["nodejs"] = ["fundamentals", "practical", "practical", "debugging", "debugging", "system design", "system design", "practical", "debugging", "fundamentals"]

KINDS["postgresql"] = ["fundamentals", "fundamentals", "debugging", "debugging", "system design", "practical", "practical", "system design", "debugging", "fundamentals"]

KINDS["python"] = ["fundamentals", "fundamentals", "fundamentals", "debugging", "practical", "practical", "system design", "debugging", "debugging", "practical"]

KINDS["typescript"] = [
    "fundamentals",
    "fundamentals",
    "fundamentals",
    "practical",
    "fundamentals",
    "practical",
    "practical",
    "practical",
    "debugging",
    "debugging",
]

KINDS["expressjs"] = [
    "fundamentals",
    "fundamentals",
    "fundamentals",
    "practical",
    "practical",
    "practical",
    "practical",
    "system design",
    "debugging",
    "debugging",
]
