# Updated app.py — Airtable integration (GoogleSheetLoader replaced)

import json
import time
import argparse
import re
from datetime import datetime, timedelta
from dateutil import parser as dateparser
import requests
from app import load_config, parse_timeframe_to_seconds, run_scrape_job  # add other needed functions
from bs4 import BeautifulSoup
from apscheduler.schedulers.background import BackgroundScheduler

# [Other function definitions here: fetch_html, load_config, parse_timeframe_to_seconds, to_mmddyyyy, ensure_field, extract_age_day_time_from_text, extract_size_length_address, parse_time_range_to_duration, all your scraping logic, SCRAPER_REGISTRY, run_scrape_job, etc. — UNCHANGED]

# ---- Airtable Loader (new) ----
class AirtableLoader:
    def __init__(self, token, base_id, table_name):
        self.token = token
        self.base_id = base_id
        self.table_name = table_name
        self.endpoint = f"https://api.airtable.com/v0/{base_id}/{table_name}"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

    def append_rows(self, rows, header=None):
        # Inserts each row as a record in Airtable
        for row in rows:
            record = {k: v for k, v in row.items() if v is not None}
            data = {"fields": record}
            r = requests.post(self.endpoint, headers=self.headers, json=data)
            if r.status_code not in [200, 201]:
                print(f"Failed to insert row into Airtable: {r.text}")

# ---- Remove the GoogleSheetLoader class entirely ----

def schedule_all_jobs(config, loader, run_once=False):
    pages = config.get("pages", []) if "pages" in config else config.get("websites", [])
    if not pages:
        print("No pages found in config to schedule.")
        return
    scheduler = BackgroundScheduler()
    for page in pages:
        website = page.get("website", "N/A")
        url = page.get("url", "N/A")
        schema = page.get("schema")
        if not url or not isinstance(schema, list):
            print(f"Skipping invalid page entry: website={website!r}, url={url!r}")
            continue
        tf_seconds = parse_timeframe_to_seconds(page.get("timeframe", "7d"))
        if run_once:
            run_scrape_job(page, loader)
            continue
        job_id = (website + "_" + url)[:100]
        try:
            scheduler.add_job(run_scrape_job, 'interval', seconds=tf_seconds, args=[page, loader], id=job_id)
            print(f"Scheduled {website} ({page.get('timeframe','7d')}) every {tf_seconds}s.")
        except Exception as e:
            print(f"Failed to schedule job for {website} - {url}: {e}")
    if not run_once:
        scheduler.start()
        print("Scheduler started. Press Ctrl+C to exit.")
        try:
            while True:
                time.sleep(2)
        except (KeyboardInterrupt, SystemExit):
            print("Stopping scheduler...")
            scheduler.shutdown()

def main():
    parser = argparse.ArgumentParser(description="Web Scraper + Airtable Loader")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    parser.add_argument("--run-once", action="store_true", help="Run all scrapers once and exit")
    args = parser.parse_args()

    config = load_config(args.config)
    at_conf = config.get("airtable", {})
    token = at_conf.get("api_token")
    base_id = at_conf.get("base_id")
    table_name = at_conf.get("table_name")
    if not (token and base_id and table_name):
        print("Missing Airtable credentials or IDs in config.json.")
        return
    loader = AirtableLoader(token, base_id, table_name)
    schedule_all_jobs(config, loader, run_once=args.run_once)

if __name__ == "__main__":
    main()
