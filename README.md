<div align="center">

<img src="docs/icon.svg" width="84" alt="">

# Errand

**A personal agent that opens a real browser and does the job while you watch.**<br>
Free, open source, and it runs on your own computer.

![License: MIT](https://img.shields.io/badge/license-MIT-0f6b5c)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-0f6b5c)
![Linux, macOS, Windows](https://img.shields.io/badge/runs%20on-Linux%20%C2%B7%20macOS%20%C2%B7%20Windows-0f6b5c)
![No account needed](https://img.shields.io/badge/account-not%20needed-e07a3f)

<img src="docs/demo.webp" width="860" alt="Errand is asked for the best wireless earbuds under 2000 rupees, looks through the shop's list in its own browser, and answers with a table. Then it is asked which one has the best battery, and it opens each of them to find out">

*Real questions and real answers. Only a few seconds of waiting are cut.*

</div>

## Why

Chatbots tell you how to do something. Errand goes and does it: it searches, compares, fills in forms and follows up, in a browser window that you can see and take over at any moment. Before it pays, sends, books or deletes anything, it asks you.

- **Yours.** Chats, memory and passwords are kept on your computer. No account, no subscription, no tracking.
- **Any AI you like.** A free local model through [Ollama](https://ollama.com), or your own key for OpenAI, Claude, Gemini, Groq, OpenRouter, Mistral, NVIDIA and others. With a local model, no AI service sees your words. With a key, the text it works on goes to that service.
- **Right before clever.** Sums, dates, prices, train times and showtimes are read or worked out by code. The model does not get to guess them.
- **It learns.** It remembers what you like, turns mistakes into lessons, and looks for its own weak spots while you are away.

<table>
<tr>
<td width="50%"><img src="docs/home.webp" alt="The start page over the roofs of an old town, with four suggestions pinned to the houses"></td>
<td width="50%"><img src="docs/answer.webp" alt="In the night look: a list of phones with prices and ratings, and beside it the shop's page in Errand's browser"></td>
</tr>
<tr>
<td align="center">Six looks: four real photographs ...</td>
<td align="center">The answer on the left, the browser it used on the right</td>
</tr>
<tr>
<td><img src="docs/glass.webp" alt="The start page in dark glass"></td>
<td><img src="docs/skills.webp" alt="The list of skills, each with a switch"></td>
</tr>
<tr>
<td align="center">... and two of glass</td>
<td align="center">Skills for whole jobs, and you can add your own</td>
</tr>
</table>

## Try saying

| You write | Errand |
|---|---|
| `best phone under 15000` | reads the shops' lists, leaves out adverts and covers, and ranks what is left |
| `which one has the best battery?` | goes back to those pages and names one only if a page says so |
| `gold rate in Hyderabad` › `and silver` | reads today's figures from the city's page, in seconds |
| `movies running in Pune` › a film's name | lists the cinemas and times of today |
| `trains from Hyderabad to Vijayawada tomorrow` | asks the railway's own page |
| `split 2450 between 3` › `ravi paid 1000 already` | works out who gets back what |
| `every morning at 8 give me my morning brief` | weather, your day, and the news, by itself |
| `make a ppt about the solar system` | gives you a real PowerPoint file |
| `open YouTube` › `search lofi` › `play the second one` | carries on from the page that is open |

It understands English best, and also Hindi and Telugu, in their own letters or in English ones. **[Everything it can do →](docs/features.md)**

## Install

You need [uv](https://docs.astral.sh/uv/) (it brings Python 3.12 if you don't have it), Google Chrome, and either Ollama or an API key.

```bash
git clone https://github.com/peteti-avinash/errand
cd errand
uv sync
uv run errand setup      # checks Chrome and the local model
ollama pull qwen3.5:9b   # 6.6 GB, for a graphics card with 8 GB
uv run errand            # starts it and opens the page
```

No graphics card? Skip the `ollama` line and save a key instead: `uv run errand key nvidia`.

To update, run `git pull` and start it again. `uv run errand url` prints a new sign-in link.

## You stay in charge

- **It asks first** before it pays, sends, books, posts or deletes. You set spending limits, or turn purchases off.
- **You type your own passwords.** The AI never sees them. Saved logins and API keys are encrypted, with the master key in your system keyring.
- **It never answers "are you a robot?"** and never presses "proceed anyway" on an unsafe website.
- **It says where your words go.** A label shows when a cloud model is in use.

Everything is kept in `~/.local/share/errand` on Linux, `~/Library/Application Support/errand` on macOS and `%LOCALAPPDATA%\errand` on Windows. Delete that folder to remove it all.

## Limits you should know

This is an early version, built and used on Linux. macOS and Windows should work, but they are less tried: reports are welcome.

- A small local model makes mistakes on long or unusual tasks. Read what it asks before you allow it.
- Leave "Show the browser window" on. Many sites refuse hidden browsers, and Bing gives them useless results.
- Some sites block automated browsers or ask "are you a robot?". Errand never answers that. If a search engine asks, it searches on another one, and a search result that asks is left out. Otherwise you do it in the browser, and it carries on by itself afterwards.
- Google only allows signing in in an ordinary Chrome window, which Errand opens for you. It may still ask you to sign in again from time to time.
- Buttons are recognised best in English and Hindi. The most common words for paying, sending, booking and deleting in about 20 other languages also make Errand ask first, but not every word is covered.
- Accounts work one after the other, not side by side, because each one needs its own Chrome.
- Approval rules look at buttons, forms and requests. A site can still be built in a way they don't recognise, so keep purchases off if you don't need them.
- One browser task at a time, and only while your computer is on.

## For developers

Python with FastAPI and Playwright, and a React screen that comes ready built. To change the screen you need Node 20 or newer: `cd web && npm ci --ignore-scripts && npm run build`.

```bash
uv run pytest -n 4                                  # rules, keys, providers, wording, the screen, and whole tasks on practice websites
uv run python -m evals.run --set full               # scores a model on 20 tasks
uv run python -m evals.run --set new                # 8 tasks on other kinds of websites
uv run python -m evals.run --set unseen --hush      # 10 more, kept for scoring: look at the score, don't tune on them
uv run python -m evals.run --set attack             # pages that try to trick it
```

**Skills** are folders with a `SKILL.md`: `name`, `description`, `when` (words that start it, optional), `web: yes` if it always needs the browser, then the instructions. The built-in ones are in `errand/skills`, yours in the `skills` folder next to your data.

How it looks for its own weak spots, and what it may never change: [docs/getting-better.md](docs/getting-better.md).

## The photos

The silk behind the two glass looks is computed by `web/silk.py`. The other four backgrounds are real photographs from Wikimedia Commons, released by their authors under CC0 (free for any use). They were cropped, resized and slightly brightened.

- Old town: [View of Old Town in Prague](https://commons.wikimedia.org/wiki/File:View_of_Old_Town_in_Prague_from_Old_Town_Hall_Tower_(Unsplash).jpg) by Jay Wennington
- Sea village: [Sea village behind shrubs](https://commons.wikimedia.org/wiki/File:Sea_village_behind_shrubs_(Unsplash).jpg) by James Douglas
- Cape Town: [Lion's Head at Dusk](https://commons.wikimedia.org/wiki/File:Lion%27s_Head_at_Dusk_(Unsplash).jpg) by Marcelo Novais
- City at night: [Neon streets](https://commons.wikimedia.org/wiki/File:Neon_streets_(Unsplash).jpg) by JINDONG H

To use your own photo, replace a `web/src/town-*.webp` (2560 x 1600) and set where its signs stand in `web/src/Town.tsx`.

## License

[MIT](LICENSE)
