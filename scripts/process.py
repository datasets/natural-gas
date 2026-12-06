#!/usr/bin/python
# -*- coding: utf8 -*-

import os
import csv
import xlrd
import json
import time
import datetime
import requests

# An .xls file is an OLE2 compound document and starts with these bytes.
XLS_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
USER_AGENT = 'datahub-core-refresh/1.0 (+https://github.com/datasets/natural-gas)'

def setup():
    '''
        Creates the archive directory if it doesn't exist
    '''
    archive_dir = os.path.join(os.path.dirname(__file__), '..', 'archive')
    if not os.path.exists(archive_dir):
        os.mkdir(archive_dir)

def fetch(url, dest, tries=5):
    '''
        Downloads url to dest. Fails on HTTP errors and on anything that is
        not an .xls file (e.g. an HTML error page), retrying with backoff.
    '''
    for attempt in range(1, tries + 1):
        try:
            response = requests.get(url, timeout=60, headers={'User-Agent': USER_AGENT})
            response.raise_for_status()
            if not response.content.startswith(XLS_MAGIC):
                raise ValueError('%s did not return an .xls file' % url)
            with open(dest, 'wb') as f:
                f.write(response.content)
            return dest
        except (requests.RequestException, ValueError) as e:
            if attempt == tries:
                raise
            wait = 30 * attempt
            print('fetch %s failed (%s), retrying in %ss' % (url, e, wait))
            time.sleep(wait)

def retrieve():
    '''
        Downloads the xls files from the source and returns the destination of the files
    '''
    source_daily = 'https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDd.xls'
    source_monthly = 'https://www.eia.gov/dnav/ng/hist_xls/RNGWHHDm.xls'

    archive_dir = os.path.join(os.path.dirname(__file__), '..', 'archive')

    daily_dest = fetch(source_daily, os.path.join(archive_dir, 'natural-gas-daily.xls'))
    monthly_dest = fetch(source_monthly, os.path.join(archive_dir, 'natural-gas-monthly.xls'))

    return daily_dest, monthly_dest

def get_data(dest, format):
    '''
        Gets the data from xls file and returns a list of lists
    '''
    with xlrd.open_workbook(dest) as xls_data:
        sheet = xls_data.sheet_by_index(1)
        col_num = sheet.ncols
        row_num = sheet.nrows
        data = []
        for row in range(3, row_num):
            for col in range(col_num):
                if col < 1:
                    # Float returned by XLS file is exactly 693594 less then ordinal number in python
                    raw_date = datetime.date(1997, 1, 7).fromordinal(int(sheet.cell_value(row, col) + 693594))
                    
                    # Check the format and apply formatting
                    if format == 'monthly':
                        formated_date = raw_date.strftime('%Y-%m')  # YYYY-MM format
                    elif format == 'daily':
                        formated_date = raw_date.strftime('%Y-%m-%d')  # YYYY-MM-DD format
                    else:
                        raise ValueError("Invalid format: Please choose 'monthly' or 'daily'")
                else:
                    price = sheet.cell_value(row, col)
            data.append([formated_date, price])
        return data

def update_datapackage():
    '''
        Updates the datapackage.json file with the new data
    '''
    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
    
    with open(os.path.join(data_dir, 'daily.csv'), 'r') as csv_file:
        daily_len = len(csv_file.readlines()) - 1
    with open(os.path.join(data_dir, 'monthly.csv'), 'r') as csv_file:
        monthly_len = len(csv_file.readlines()) - 1   

    # Count total size and len of rows in both files    
    total_len = daily_len + monthly_len
    total_size = os.path.getsize(os.path.join(data_dir, 'daily.csv')) + os.path.getsize(os.path.join(data_dir, 'monthly.csv'))

    # Append values to the datapackage.json file
    with open(os.path.join(os.path.dirname(__file__), '..', 'datapackage.json'), 'r') as json_file:
        data = json.load(json_file)
        data['count_of_rows'] = total_len
        data['bytes'] = total_size

    with open(os.path.join(os.path.dirname(__file__), '..', 'datapackage.json'), 'w') as json_file:
        json.dump(data, json_file, indent=2)
        
def read_existing(path):
    '''
        Returns {date: price} from an existing csv, or {} if there is none
    '''
    if not os.path.exists(path):
        return {}
    with open(path, 'r') as f:
        reader = csv.reader(f)
        next(reader, None)
        return {row[0]: row[1] for row in reader if row}

def merge(existing, fetched):
    '''
        Merges fetched rows onto the existing history. EIA sometimes serves a
        file with whole years missing, so a date is never dropped just because
        upstream left it out. Upstream wins for dates it does have (so
        revisions come through), except that an empty upstream value does not
        overwrite a known one.
    '''
    merged = dict(existing)
    seen = {}
    for date, price in fetched:
        price = '' if price == '' else str(price)
        if date in seen and seen[date] != price:
            raise ValueError('upstream has conflicting rows for %s: %s, %s' % (date, seen[date], price))
        seen[date] = price
        if price == '' and merged.get(date, '') != '':
            continue
        merged[date] = price
    return sorted(merged.items())

def process(data_dest):
    '''
        Processes the data and merges it into the csv file
    '''
    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')

    if 'month' in data_dest:
        header = ['Month', 'Price']
        title = 'monthly.csv'
        data = get_data(data_dest, 'monthly')
    else:
        title = 'daily.csv'
        header = ['Date', 'Price']
        data = get_data(data_dest, 'daily')

    path = os.path.join(data_dir, title)
    rows = merge(read_existing(path), data)

    with open(path, 'w') as csv_file:
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(header)
        for row in rows:
            csv_writer.writerow(row)

def process_monthly_processed():
    '''
        Derives monthly-processed.csv from monthly.csv by converting YYYY-MM
        dates to YYYY-MM-DD (always the first of the month), for use in
        charting tools that require full date values.
    '''
    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
    rows = []
    with open(os.path.join(data_dir, 'monthly.csv'), 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            date = datetime.datetime.strptime(row['Month'], '%Y-%m').date()
            rows.append([date.strftime('%Y-%m-%d'), row['Price']])

    with open(os.path.join(data_dir, 'monthly-processed.csv'), 'w') as f:
        writer = csv.writer(f)
        writer.writerow(['Date', 'Price'])
        writer.writerows(rows)


if __name__ == '__main__':
    setup()
    dests = retrieve()
    for dest in dests:
        process(dest)
    process_monthly_processed()
    update_datapackage()
