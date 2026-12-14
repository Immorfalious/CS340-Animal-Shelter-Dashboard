# Animal Shelter Dashboard — CS 499 database enhancement

This is my Animal Shelter project from CS 340, updated for the databases portion of CS 499. The original project is still on the main branch.

I moved sorting and paging into MongoDB instead of loading every record into the browser. I also added name, animal type, sex, and age filters, plus a database aggregation so the pie chart shows totals for all matching records rather than just the current page.

The search fields are limited to approved values, and there are index definitions and a script to compare indexed queries with regular collection scans.

## Run the project

Install the packages with `pip install -r requirements.txt`, copy `.env.example` to `.env`, and enter your local MongoDB settings. You'll need the `aac.animals` collection loaded separately. Then run `python dashboard.py` and open http://127.0.0.1:8050.

Run `python scripts/index_check.py --create-indexes` to set up the search indexes. Running the script again without that option compares query plans.

The automated search tests have passed, but the dashboard still needs to be checked against a running MongoDB database. I haven't made up timing results for the indexes.
