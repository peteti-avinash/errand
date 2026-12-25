# How Errand gets better

Back to the [README](../README.md).

Errand does not retrain its AI model: that takes far more than a home computer. It gets better through better models, better settings, lessons and ideas.

- **When:** when you press "Look for improvements now", or by itself every day. You can choose every week or never. By itself it works only while you don't use Errand and the laptop is plugged in. Send a message, and it stops at once. A test you started goes on after ten quiet minutes, also with the switch off.
- **What it asks:** `ollama.com` (models), `api.osv.dev` (security holes; it receives the names and versions of Errand's own parts) and `api.github.com` (release notes of a few other assistants). They receive nothing about you. A look takes at most 25 requests, and its AI work never moves to a cloud model when your background model runs on this computer.
- **What it can do:** suggest. Text from the internet can only become a card to read. After your yes, code can change the model choice, add the lesson you just read, or download a model from Ollama. It never installs programs, and never touches the approval rules, the spending limits or their tests. If it writes a small feature itself, it shows it and asks first. For a security update it shows the command, and you run it.
- **By itself, if you allow it:** with a second switch, a model on this computer that passed the test is used without asking. Undo stays on the page.
- Ideas that need new program code go on a wish list, which you can copy for a coding assistant.

The test needs the practice websites in `evals` and `tests`, so it is only there if you run Errand from its source folder.
