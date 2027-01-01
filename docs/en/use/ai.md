# Set up AI

Under **⚙ Settings** you can store an API key for **Anthropic (Claude)** or **OpenAI**. It stays on the PC (`secrets/`),
is never shown and costs a little credit with the provider per use.

## Enter a key

1. Open **⚙ Settings** at the top right of the editor and choose the provider, for OpenAI also the model.
2. Enter your own API key. For Anthropic you get it at console.anthropic.com → API Keys.
3. **Check** tests it free of charge, **Remove** deletes it.

It is only stored in `secrets/anthropic.key` or `secrets/openai.key`: not in Git, not in the zip, never in the log.

## What the AI does

- **Search with AI** (under "Get default keys from the web"): the AI looks for controls pages on the web. The hub then
  checks every reported key on the page itself; only what is confirmed goes into the template.
- **Create with AI:** the AI designs pages and areas for games without a template. You can adjust the editable part of the
  prompt; **View and adjust the prompt** also shows the fixed rules (in German). The AI never invents keys: they come from your bindings,
  otherwise you enter them.
- **Hints for quests** in three steps, see [Quests](../games/quests.md).
- **Where to find materials**, see [Recipes](../games/recipes.md).

Everything else works just the same without a key.
