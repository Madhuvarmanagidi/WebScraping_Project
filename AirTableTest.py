import json
import time
import argparse
import re
from datetime import datetime, timedelta
from dateutil import parser as dateparser
import requests
from bs4 import BeautifulSoup
from app import load_config, schedule_all_jobs
import pandas as pd

# For Google Sheet support (keep imports in case you want to go back)
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# For Airtable support - NEW
from pyairtable import Table

from apscheduler.schedulers.background import BackgroundScheduler

# Toggle global JS rendering (Playwright). You can set per-page hints in config as well.
USE_JS_RENDERING = True  # set True & install playwright if you need JS rendering

# ... [keep all your scraping functions/definitions here - UNCHANGED!] ...

# ---- AIRTABLE LOADER ----
class AirtableLoader:
    def __init__(self, api_key, base_id, table_name):
        self.table = Table(api_key, base_id, table_name)

    def append_rows(self, rows, header=None):
        if not rows:
            return
        for row in rows:
            filtered_row = {k: row[k] for k in (header or row.keys()) if k in row}
            try:
                self.table.create(filtered_row)
            except Exception as e:
                print(f"  Failed to append row to Airtable: {e}")

# ---- If you want to keep GoogleSheetLoader for later, keep it unchanged here ----
class GoogleSheetLoader:
    def __init__(self, creds_json_path, sheet_name):
        scope = ["https://spreadsheets.google.com/feeds","https://www.googleapis.com/auth/spreadsheets","https://www.googleapis.com/auth/drive"]
        self.creds_json_path = creds_json_path
        self.sheet_name = sheet_name
        self.client = None
        self.sheet = None
        self._connect()
    def _connect(self):
        scope = ["https://spreadsheets.google.com/feeds","https://www.googleapis.com/auth/spreadsheets","https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name(self.creds_json_path, scope)
        self.client = gspread.authorize(creds)
        try:
            self.sheet = self.client.open(self.sheet_name).sheet1
        except gspread.SpreadsheetNotFound:
            ss = self.client.create(self.sheet_name)
            self.sheet = ss.sheet1
    def append_rows(self, rows, header=None):
        if not rows: return
        if header:
            try:
                existing = self.sheet.row_values(1)
            except Exception:
                existing = []
            hdr_norm = [c.strip() for c in header]
            if not existing or [c.strip() for c in existing] != hdr_norm:
                try:
                    self.sheet.insert_row(hdr_norm, index=1)
                except Exception:
                    pass
        batch_values = [[r.get(h, "N/A") for h in header] for r in rows]
        try:
            self.sheet.append_rows(batch_values)
        except Exception as e:
            print(f"  Failed to append rows to Google Sheet: {e}")

# ... [keep all loading config, scraping code, and schedule_all_jobs unchanged] ...

def main():
    parser = argparse.ArgumentParser(description="Web Scraper + Loader (Google Sheets or Airtable)")
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    parser.add_argument("--run-once", action="store_true", help="Run all scrapers once and exit")
    parser.add_argument("--loader", choices=["gsheet", "airtable", "both"], default="airtable",
                        help="Choose output: gsheet, airtable, or both")
    args = parser.parse_args()

    config = load_config(args.config)

    # Airtable config
    at_conf = config.get("airtable", {})
    api_key = at_conf.get("api_key")
    base_id = at_conf.get("base_id")
    table_name = at_conf.get("table_name")

    # Google Sheet config (if needed for other modes)
    gs_conf = config.get("google_sheet", {})
    creds = gs_conf.get("credentials_json")
    sheet_name = gs_conf.get("sheet_name")

    # Loader selection (default: airtable)
    if args.loader == "gsheet":
        if not creds or not sheet_name:
            print("Missing Google Sheets credentials or sheet name in config.json.")
            return
        loader = GoogleSheetLoader(creds, sheet_name)
    elif args.loader == "airtable":
        if not api_key or not base_id or not table_name:
            print("Missing Airtable API parameters in config.json.")
            return
        loader = AirtableLoader(api_key, base_id, table_name)
    elif args.loader == "both":
        loaders = []
        if creds and sheet_name:
            loaders.append(GoogleSheetLoader(creds, sheet_name))
        if api_key and base_id and table_name:
            loaders.append(AirtableLoader(api_key, base_id, table_name))
        if not loaders:
            print("No valid loaders available.")
            return
        class MultiLoader:
            def __init__(self, loaders):
                self.loaders = loaders
            def append_rows(self, rows, header=None):
                for loader in self.loaders:
                    loader.append_rows(rows, header)
        loader = MultiLoader(loaders)
    else:
        print("Invalid loader selection.")
        return

    schedule_all_jobs(config, loader, run_once=args.run_once)

if __name__ == "__main__":
    main()