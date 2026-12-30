# AlertMe test website

A mobile-friendly Streamlit website for testing AlertMe with farmers, AGRITEX and EMA officers.

**Public side**: test notice on every page, then sign-in (name, role, district, consent; no password).
After sign-in: a forest-green sidebar on computers, a green top bar and a bottom menu on phones, and these pages:

| File | Page | What it shows |
|---|---|---|
| `page_overview.py` | Overview (Home) | green banner with greeting and district search, number cards, district map, red Shona alert card, weather and satellite fires |
| `page_map.py` | Risk Map (Map) | district colours, or the 11 km squares |
| `page_alerts.py` | Alerts | full Shona alert for your district, every district on alert |
| `page_weather.py` | Weather | last week's weather per district (NASA POWER) |
| `page_fires.py` | Fire Detections | fires NASA satellites saw last week |
| `page_feedback.py` | Feedback | understood? change how you clear land? confusing? rating 1-5 |
| `page_more.py` | About (More) | accuracy, data sources, sign out, Team login |

Every page can show the latest forecast or the September 2026 "Example from fire season".
`streamlit_app.py` draws what all pages share; `app_ui.py` holds the look (colours, cards, menus, maps).

**Team dashboard** (`page_dashboard.py`, address `/dashboard`, not in the menus): password-protected
numbers, comments and CSV downloads with names removed.

## How the parts fit together

```
your computer                                   online
-------------                                   ------
src/forecast.py  -> data/forecasts/*.csv
src/export_app_forecast.py -> app/data/*.csv  -> GitHub -> Streamlit Cloud runs app/streamlit_app.py
                                                                  |  adds rows (public key)
                                                                  |  reads rows (secret key, dashboard only)
                                                                  v
                                                               Supabase (sign_ins, visits, feedback)
```

- The website **never runs the model**. It only reads the small files in `app/data/`.
- Secrets (Supabase keys, dashboard password, privacy salt) live in **Streamlit secrets**, never in GitHub.

## 1. Run it on your computer (no database needed)

From the project folder:

```
.venv\Scripts\python.exe -m pip install -r app\requirements.txt
.venv\Scripts\streamlit run app\streamlit_app.py
```

Your browser opens at http://localhost:8501. Without Supabase it runs in **local test mode**:
everything works, but answers are kept in memory only and vanish when you stop it (Ctrl+C).
To try the dashboard locally, create `.streamlit\secrets.toml` (copy `.streamlit\secrets.toml.example`)
and set `[dashboard] password`.

To see it on your phone: connect the phone to the same Wi-Fi and open the "Network URL" that
Streamlit prints (e.g. http://192.168.x.x:8501).

## 2. Set up Supabase (the database)

1. Create a free project at https://supabase.com.
2. Open **SQL Editor > New query**, paste all of `app/supabase_schema.sql`, press **Run**.
   This creates the three tables with row level security on.
3. In **Project Settings > API Keys** copy the **publishable** key (older projects: "anon") and the
   **secret** key (older: "service_role"). In **Project Settings > Data API** copy the Project URL.
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in all values.
   Choose a long dashboard password and a long random `salt`, and keep the salt the same forever.
5. Run the app again: the "local test mode" message disappears and answers are saved in Supabase
   (check **Table Editor**).

## 3. Put it online (Streamlit Community Cloud)

1. Commit and push (secrets.toml is git-ignored, so it stays on your computer).
2. At https://share.streamlit.io: **Create app**, choose your GitHub repo, branch `main`,
   main file `app/streamlit_app.py`.
3. **Advanced settings > Secrets**: paste the contents of your `.streamlit/secrets.toml`.
4. Deploy. Share the link with testers; the dashboard is at `<your link>/dashboard`.

## 4. Update the forecast shown online

```
.venv\Scripts\python.exe src\forecast.py
.venv\Scripts\python.exe src\export_app_forecast.py
git add app/data && git commit -m "Update forecast" && git push
```

Streamlit Cloud picks up the new files automatically.

## 5. Write the Shona alert

Edit `app/content/alert_sn.toml`: replace every `[PLACEHOLDER ...]`. Keep `{district}` and `{level}`
where you want the district name and risk word to appear. The short card text at the top
(`card_title`, `card_text`, `button`) was copied from the design: please check the Shona.
The contact email (for testers who want their data deleted) and the copyright line are `CONTACT`
and `COPYRIGHT` in `app_ui.py`.

## Tests

```
.venv\Scripts\python.exe -m pytest tests
```
