# MatchPoint Analysis · Tennis chatbot

Ask a question about two tennis players, follow up in plain English, and open the citations to check the answer. MatchPoint remembers the matchup and the topic, so you can change the court without retyping the question.

**[Chat with MatchPoint](https://apent06.github.io/matchpoint-analysis/)** · [Run locally](#run-it-locally) · [Automated checks](https://github.com/apent06/matchpoint-analysis/actions/workflows/checks.yml)

> **You** — Have they played before?<br>
> **MatchPoint** — Alex Morgan and Jordan Reyes are tied 6–6.<br>
> **You** — What about clay?<br>
> **MatchPoint** — Reyes leads 6–0 on clay.

Try this conversation with the two fictional players selected in the browser demo. Click **[E5]** in either reply to inspect its supporting record. The demo uses guided answers and works without a login.

The local chatbot supports ATP and WTA history, retrieval of methodology notes and six analysis tools. It can answer offline or use an optional language model for conversation. The original [Tennis EV predictor](https://github.com/apent06/tennis-ev) is a separate project focused on modeling and backtesting.

![MatchPoint chatbot answering a head-to-head question and following up on clay](docs/chat.png)

## From a conversation to a court comparison

I played tennis for eight years and captained my high school team. A player might win eight of their last ten matches, but how much does that tell me about a match on clay if most of those wins came on hard courts? I built MatchPoint to explore that question.

Choose **Compare courts**. Morgan's estimated chance goes from 66.17% on hard to 34.75% on clay. The chart holds the players and date constant.

![Morgan's surface Elo estimates for hard, clay and grass in the fictional demo](docs/courts.png)

| Version | Data | Forecast and chat |
| --- | --- | --- |
| [Browser demo](https://apent06.github.io/matchpoint-analysis/) | 480 fictional matches, eight players, one reference date | Precomputed surface Elo estimates and guided questions. No sign-in or API key. Questions stay in the browser. |
| Local app with historical data | ATP and WTA season files you supply | Calibrated gradient boosting, feature sensitivity, searchable match history and optional language-model tools |

The local 2022–2026 rebuild included 25,672 matches through November 22, 2026. The model scored **63.4% accuracy**, **0.697 ROC AUC** and **0.2194 Brier score** on 3,164 held-out matches from March 25 through November 22, 2026. The training and calibration sets contained 14,763 and 3,164 earlier examples respectively. These figures describe one historical split. Results vary with the source files and time period.

## Architecture

```mermaid
flowchart LR
    A[Season files] --> B[(Local SQLite)]
    B --> C[Overall and surface Elo]
    C --> D[35 pre-match features]
    D --> E[Calibrated classifier]
    E --> F[FastAPI analysis tools]
    B --> F
    G[Methodology notes] --> H[Retrieval]
    H --> F
    F --> I[Evidence with citations]
    I --> J[Offline answers]
    I --> K[Optional LLM and tool calls]
    J --> L[Matchup chat]
    K --> L
```

The public site is built separately. [Its builder](demo/build.py) creates a fresh fictional season in a temporary folder and computes each matchup in both player orders. GitHub Pages serves six static files. The private database and trained model stay on the local machine.

## Chat about a matchup

Choose two players from the same tour and a reference date. Type a question or select a suggested question. Press Enter to send or Shift+Enter for a new line. Try “Who is favored?”, “Why?” and “What about grass?” Click a citation to inspect the supporting record. The latest forecast and comparison tables appear below the chat.

Offline answers cover predictions, ratings, confidence, past meetings, form, surfaces and model methodology. The page keeps the last 30 turns in memory and uses up to eight recent questions for context. New chat, a player or date change, or a reload clears the conversation. If you enable OpenAI, your question, recent questions and match evidence go to the provider.

## Run it locally

Use Python 3.12–3.14. On Windows, run these commands in PowerShell from the repository folder. This works without running a downloaded batch file, changing execution policy, or disabling Smart App Control.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe connect.py
```

Select a local database or season folder as described below, or press Enter for the demo on a fresh install. Once history is configured, start a **historical session** with `.\.venv\Scripts\python.exe desktop.py`. The Windows panel opens a local server and offers an optional masked key field. Select **Open dashboard** for offline use or **Connect and test** to check OpenAI chat and embeddings. Closing the panel stops the server. It requires both saved historical files. A missing file stops startup.

On macOS or Linux, run these commands for the demo.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Open [MatchPoint Analysis](http://127.0.0.1:8001) or the [predictor](http://127.0.0.1:8001/predictor). Both run in the same process. Stop it with Ctrl+C.

In demo mode the first launch generates 1,800 fictional matches among 30 players, builds Elo ratings and trains a calibrated gradient-boosted classifier. Later launches reuse the files in `data/demo/`. No API key is needed. The sample results only demonstrate how the app works.

## Connect data and an optional API key on Windows

Run `connect.py` as shown above. Drag your original tennis.db file or a folder of Tennis-Data spreadsheets into the terminal and press Enter. If those files are missing, type DOWNLOAD to try retrieving the ATP and WTA seasons from Tennis-Data for 2022 through the end of the available 2026 season. This requires internet access and depends on the source URLs remaining available. If the provider blocks automated downloads, use a folder of season files you are authorized to use. See [Tennis-Data](https://www.tennis-data.co.uk/data.php) for source details and use restrictions. Keep the data and trained model private. Use year filenames like 2025.xlsx for ATP and w2025.xlsx for WTA. Use a folder containing only those season files. The importer keeps player initials and reads the WTA Tier column. Start a fresh import of all seasons to upgrade from a surname-only database. Players sharing an identical abbreviated name may still be indistinguishable. The importer makes a separate working copy under data/history, rebuilds Elo, trains a new classifier and saves the new paths in .env. The original files stay unchanged. Press Enter with no path to reuse saved settings or start with the synthetic demo.

Choose Y to enable OpenAI chat and embeddings for this session. The setup asks for the key privately if OPENAI_API_KEY is unset. It sends match evidence and questions to OpenAI when you analyze a matchup. Choose N for a fully offline session. The browser opens automatically. On macOS or Linux use python connect.py in the activated environment.

## Use historical matches

If you already have a matching database and trusted model from this project, copy `.env.example` to `.env` and set these values. Absolute paths work too.

```dotenv
MATCHPOINT_DATA=local
TENNIS_DB=tennis.db
TENNIS_MODEL=model.pkl
```

Restart the app. If you need to build those files, see [the original data setup](SETUP.md#real-match-data). After training, use `python run.py` with the settings above for the combined app. Use only models you trained or trust, since loading a pickle can execute code. Keep the raw data, credentials and model files out of Git.

## How the analysis works

1. SQLite supplies match records before the selected date. The predictor builds 35 features, including recent form, surface history and opponent strength.
2. The dashboard and predictor score both player orders, convert both probabilities to the first player's perspective and average them. Swapping players preserves the forecast. The explanation measures how much each estimate changes when one feature is set to neutral. These changes can overlap.
3. The analyst retrieves methodology notes using TF-IDF and cosine similarity. The default offline summary uses templates and can answer a limited set of questions.
4. With an LLM enabled, the model can call six tools for predictions, court comparisons, player form, prior meetings, source status and document retrieval. The app checks citation IDs and numeric tokens before displaying the answer. These checks cannot verify the meaning of every sentence.

The reference date filters match history. A historical backtest also needs a model trained only on earlier matches. Selecting a date in the dashboard leaves the fitted model unchanged.

## Optional local language model

For private follow-up suggestions, install the CPU runtime in your activated environment with `python -m pip install -r requirements-local.txt`. Run `python -m tennis_ai.local_chat` once to download and verify about 519 MB of [Qwen2.5-0.5B-Instruct ONNX files](https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct). Set `MATCHPOINT_LOCAL_CHAT=1` in your local `.env` and restart a historical session.

With the **Offline + Qwen** indicator, the model reads the current question and part of the evidence-based answer locally. It selects a supported **Ask next** question, excluding recent topics. Click it to run a fresh analysis. MatchPoint calculates the numbers and formats the cited answer itself. This keeps the model from inventing statistics. Suggestions are optional and disabled in the public demo and during provider sessions.

## Optional LLM and dense retrieval

For a session-only key use the desktop panel or the hidden prompt in `connect.py`. For an externally managed provider with `run.py`, set `LLM_ENABLED=true` and supply `LLM_API_KEY` through the process environment. Choose a tool-capable chat model with `LLM_MODEL`. The default base URL targets OpenAI-compatible Chat Completions. To enable dense embeddings, set `EMBEDDING_MODE=api` and choose a supported `EMBEDDING_MODEL`. Restart the app.

The provider receives the question and match evidence. Dense retrieval also sends methodology notes and queries to the embedding endpoint. It caches document vectors in SQLite. Provider usage can incur charges. A failed provider request or rejected answer triggers a labeled offline fallback. Keep this app on localhost as it has no user authentication.

## Results and testing

In the [saved historical backtest](results/results_2026-08-15.txt), the model produced 11,921 predictions across 11 windows. For the 11,915 with closing odds, its Brier score was 0.2260 compared with 0.2058 for the market. Lower is better, so the market performed better in that run. See [model notes](MODEL_NOTES.md) for the tradeoffs.

```bash
python tests/test_pipeline.py
python tests/test_model.py
python -m unittest tests.test_analyst tests.test_scouting tests.test_integrated tests.test_connect
python -m tennis_ai.evaluate
```

For the browser test, install Playwright with `python -m pip install playwright` and its browser with `python -m playwright install chromium`, or set `$env:BROWSER_CHANNEL = "chrome"` for installed Chrome. Run `python tests/browser_smoke.py` against a local offline server on port 8001. The test supports demo and historical sessions. The historical test uses the 2022–2026 WTA data for the predictor.

The integration test checks that all three court estimates match the original prediction API. The provider tests use mock HTTP responses. The [retrieval evaluation](results/retrieval.json) uses 12 hand-labeled methodology queries and measures local document retrieval only.

To reproduce the public demo, use `python -m demo.build _site` with an empty output directory, then `python tests/pages_smoke.py _site`. Pass `--captures docs` to the test to refresh the screenshots. Run `python -m http.server 8080 --bind 127.0.0.1 --directory _site` to preview it locally.

## Docker

```bash
docker build -t matchpoint .
docker run --rm -p 127.0.0.1:8001:8001 matchpoint
```

The container uses synthetic data by default. The original CLI and standalone API still work independently. See [setup](SETUP.md) for their commands.
