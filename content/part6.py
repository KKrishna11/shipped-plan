# -*- coding: utf-8 -*-
"""The 16 skills added after the first pass: LLM engineering, ML and deep
learning, and the Google Cloud services that sit under them. Short form here;
the full pages live in content/deep/."""
from base import s

# ---------------- LLM Engineering ----------------

s("prompt-engineering",
  "Instructions, context, few-shot examples, output schemas, temperature, reasoning steps, system prompts and prompt injection, and how to test a prompt instead of guessing.",
  "Almost every LLM feature that ships is a prompt plus a validation layer. The engineers who get good at it are the ones who measure.",
  [("Anthropic, prompt engineering overview", "https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/overview"),
   ("OpenAI, prompt engineering guide", "https://platform.openai.com/docs/guides/prompt-engineering"),
   ("Google, prompting strategies", "https://ai.google.dev/gemini-api/docs/prompting-strategies")],
  "A prompt is an interface: an input contract, an output contract, and a failure mode you have to catch in code. Treating it as a conversation is why most prompts are rewritten every week.",
  "An extraction service that turns messy WhatsApp order messages into a validated JSON order, with a retry path and an eval set of fifty real messages.",
  "The failure is never 'the model is dumb'. It is a schema the model cannot satisfy, a document longer than the window, or an instruction the data can override.")
