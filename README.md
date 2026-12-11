# AI Job Search Agent (LangChain + Adzuna → Excel)

A LangChain agent that searches Adzuna for jobs matching your preferences and saves them to `jobs.xlsx`.

You set these preferences in [preferences.yaml](preferences.yaml):

| Preference | Setting |
|---|---|
| Job location | `locations` (city/state, zip, or `remote`) |
| Job title | `job_titles` |
| Job description | `description_keywords`, `description_match`, `exclude_keywords` |
| Job role | `job_roles`: `full_time`, `part_time`, `internship`, `contract`, `permanent`, `any` |
| Application due date | `only_with_due_date` (deadlines are read from the job description when one is listed) |

## Setup (Windows, PowerShell)

```powershell
cd C:\Users\Carlos\Documents\Langchain_job_search
python -m venv .venv                 # already done
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt     # already done
copy .env.example .env               # then put your keys in .env
```

Keys you need in `.env`:
- `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`: free at https://developer.adzuna.com/
- `OPENAI_API_KEY` (model set by `LLM_MODEL`, default `openai:gpt-4o-mini`)

## Run

```powershell
python main.py                                    # AI agent searches using preferences.yaml
python main.py --ask "remote python internships, must mention machine learning"
python main.py --no-llm                           # no AI: run every search directly (only Adzuna keys needed)
python main.py --output my_jobs.xlsx              # write to a different file
```

Each run adds new jobs to the Excel file and skips jobs that are already in it. Close the file in Excel before running.

## How it works

- `job_agent/adzuna.py`: calls the Adzuna search API, cleans each listing, labels its job role, and looks for a deadline in the description.
- `job_agent/tools.py`: two LangChain tools, `search_jobs` and `save_jobs_to_excel`.
- `job_agent/agent.py`: the agent (`create_agent`). It runs a search for each title, location, and role, drops poor matches, and saves the rest.
- `job_agent/excel.py`: writes the `Jobs` sheet: title, company, location, job role, due date, salary, description, posted date, apply link.

## Limits

- Adzuna has no application-deadline field and only returns a short description snippet, so most jobs show "Not specified" for the due date. Use the Apply link to see the full posting.
- Adzuna has no internship filter, so internships are found by searching for "intern" and checking the title and description.
