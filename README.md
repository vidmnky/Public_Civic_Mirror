# Civic Mirror

Open-source civic technology platform mapping every elected official in America — from Congress to township trustees.

## What This Is

Civic Mirror connects 385,000+ elected officials to their legislation, public statements, calendar events, and contact information in one searchable interface. It covers offices that no other platform tracks at this depth: township trustees, village boards, school board members, county coroners, and more.

**Live at:** [civic-mirror.com](https://civic-mirror.com)

## Tech Stack

- **Backend:** Django 6.0.2 / Python 3.12
- **Database:** PostgreSQL
- **Frontend:** Vanilla JavaScript (no frameworks)
- **Hosting:** Railway
- **AI:** Bill summarization, calendar extraction, evidence discovery via multiple model providers

## What's in This Repo

This repository contains the web application code:

- `civic_mirror/` — Django project settings, middleware, URL routing
- `core/` — Models, views, admin, APIs
- `templates/` — HTML templates
- `static/` — JavaScript, CSS, GeoJSON county boundary files
- Deployment configs (Procfile, railway.toml, requirements.txt)

## What's NOT in This Repo

The data pipelines, import scripts, and database content are maintained separately. The database of elected officials, bills, calendar events, and evidence items is the product of 18+ months of work across thousands of government sources.

## Running Locally

1. Clone the repo
2. Create a virtual environment: `python -m venv env && source env/bin/activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Set environment variables (see `civic_mirror/settings.py` for required vars)
5. Run migrations: `python manage.py migrate`
6. Start the server: `python manage.py runserver`

Note: The application will run but will have an empty database. The platform's value comes from the data, which is not distributed with this repo.

## License

GNU Affero General Public License v3.0 — see [LICENSE](LICENSE) for details.

If you run a modified version of this software as a web service, you must make your modified source code available to users of that service.

## Contributing

Issues and pull requests are welcome. For major changes, please open an issue first to discuss what you'd like to change.

## Contact

- **Website:** [civic-mirror.com](https://civic-mirror.com)
- **Email:** dogg724@gmail.com
