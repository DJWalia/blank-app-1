import csv
import io
import random
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
import pandas as pd
import streamlit as st

class TableHTMLParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.rows = []
        self.current_row = []
        self.current_cell = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.in_table = True
        elif self.in_table and tag == "tr":
            self.in_row = True
            self.current_row = []
        elif self.in_row and tag in ("td", "th"):
            self.in_cell = True
            self.current_cell = []

    def handle_endtag(self, tag):
        if tag == "table":
            self.in_table = False
        elif tag == "tr" and self.in_row:
            self.in_row = False
            if self.current_row:
                self.rows.append(self.current_row)
        elif tag in ("td", "th") and self.in_cell:
            self.in_cell = False
            cell_text = "".join(self.current_cell).strip()
            self.current_row.append(cell_text)

    def handle_data(self, data):
        if self.in_cell:
            self.current_cell.append(data)


BASE_URL = "https://www.mainecampaignfinancedisclosure.com/public/activities"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_page(page_number, search_term):
    """Fetches raw HTML for a specific page using urllib."""
    params = [
        ("q[public_search_i_cont]", search_term),
        ("q[transaction_type_in][]", ""),
        ("q[transaction_type_in][]", "contribution"),
        ("q[transaction_type_in][]", "loan"),
        ("q[transaction_type_in][]", "loan_forgiveness"),
        ("q[transaction_type_in][]", "mcea_payment"),
        ("q[transaction_type_in][]", "returned_expenditure"),
        ("q[transaction_type_in][]", "returned_independent_expenditure"),
        ("q[transaction_type_in][]", ""),
        ("q[transaction_type_in][]", ""),
        ("q[filer_type_key_eq]", ""),
        ("q[amount_cents_gteq]", ""),
        ("q[amount_cents_lteq]", ""),
        ("q[date_gteq]", ""),
        ("q[date_lteq]", ""),
        ("q[s][]", "date desc"),
        ("q[s][]", "filer_name asc"),
        ("q[s][]", "contact_name asc"),
        ("q[s][]", "amount_cents desc"),
        ("q[s][]", "id asc"),
        ("commit", "Create Search"),
        ("page", str(page_number)),
        ("limit", "50"),
    ]

    query_string = urllib.parse.urlencode(params)
    full_url = f"{BASE_URL}?{query_string}"

    req = urllib.request.Request(full_url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.read().decode("utf-8")

st.set_page_config(
    page_title="Maine Campaign Finance Scraper", page_icon="📊"
)

st.title("📊 Maine Campaign Finance Data Scraper")
st.write(
    "Scrape transactions from the Maine Campaign Finance Disclosure database and export directly to CSV."
)

st.sidebar.header("Scraper Options")
search_term = st.sidebar.text_input(
    "Search Term", value="Senate Democratic Campaign Committee"
)
max_pages = st.sidebar.number_input(
    "Pages to Scrape (50 records/page)", min_value=1, max_value=200, value=5
)
base_delay = st.sidebar.slider(
    "Base delay between requests (seconds)",
    min_value=0.5,
    max_value=3.0,
    value=1.0,
)

if st.button("Start Scraping", type="primary"):
    all_records = []

    progress_bar = st.progress(0)
    status_text = st.empty()

    for page in range(1, max_pages + 1):
        status_text.text(f"Scraping Page {page} of {max_pages}...")

        try:
            html_data = fetch_page(page, search_term)

            parser = TableHTMLParser()
            parser.feed(html_data)
            
            data_rows = [
                r for r in parser.rows if len(r) >= 5 and r[0] != "Filer Name"
            ]

            if not data_rows:
                st.warning(f"No more data rows found on page {page}. Stopping.")
                break

            for row in data_rows:
                all_records.append(
                    {
                        "filer_name": row[0],
                        "transaction_type": row[1],
                        "source": row[2],
                        "date": row[3],
                        "amount": row[4],
                    }
                )

        except Exception as e:
            st.error(f"Error scraping page {page}: {e}")
            break

        progress_bar.progress(page / max_pages)
        
        if page < max_pages:
            random_jitter = random.uniform(0.8, 1.4)
            actual_delay = base_delay * random_jitter

            status_text.text(
                f"Page {page}/{max_pages} complete. Random pause: {actual_delay:.2f}s..."
            )
            time.sleep(actual_delay)

    status_text.success(
        f"Scraping Complete! Collected {len(all_records)} total records."
    )

    if all_records:
        df = pd.DataFrame(all_records)

        st.subheader("Data Preview")
        st.dataframe(df)
        
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_bytes = csv_buffer.getvalue().encode("utf-8")

        st.download_button(
            label="📥 Download Scraped Data as CSV",
            data=csv_bytes,
            file_name="maine_campaign_finance.csv",
            mime="text/csv",
        )
