import requests
import logging
import traceback
from collections import defaultdict
from requests.auth import HTTPBasicAuth
import csv
import pandas as pd
from sqlalchemy import create_engine, Table, MetaData, Column, Integer, String, Float, ForeignKey
from sqlalchemy import text
import json
from urllib.parse import urlencode
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import time
# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define API credentials and endpoints
BASE_URL = "https://hmis-staging.moh.gov.et"
USERNAME = "publicdb"  # Set your username here
PASSWORD = "Ba6i@Jr5"  # Set your password here

# Create a session object to maintain the login session
session = requests.Session()
session.auth = (USERNAME, PASSWORD)  # Basic authentication for the session
def fetch_org_units(target_org_unit_id):
    url = f"{BASE_URL}/api/organisationUnits.json"
    org_units = []    
    while url:
        response = session.get(url)
        response.raise_for_status()        
        # Get the organization units from the current page
        page_data = response.json()

        # Look for the specific organization unit in the current page
        target_unit = next((unit for unit in page_data.get('organisationUnits', []) if unit['id'] == target_org_unit_id), None)
        
        if target_unit:
            # If the target unit is found, add it to the list and stop fetching further pages
            org_units.append(target_unit)
            logger.info(f"Found the target organization unit: {target_unit}")
            break  # Stop fetching more pages once the target unit is found

        # Update the URL to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    if org_units:
        logger.info(f"Found the organization unit with ID: {target_org_unit_id}")
    else:
        logger.warning(f"Organization unit with ID {target_org_unit_id} not found.")
    
    return org_units
# Function to fetch period types
def fetch_period_types():
    url = f"{BASE_URL}/api/periodTypes.json"
    period_types = []
    try:
        logger.info(f"Fetching URL: {url}")
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from {url}: {e}")
        return period_types

    page_data = response.json()
    for period_type in page_data.get('periodTypes', []):
        period_type_info = {
            'name': period_type.get('name'),
            'isoDuration': period_type.get('isoDuration'),
            'isoFormat': period_type.get('isoFormat'),
            'frequencyOrder': period_type.get('frequencyOrder')
        }
        period_types.append(period_type_info)

    logger.info(f"Fetched a total of {len(period_types)} period types.")
    return period_types
#=============PERIOD===================+++++++=
# Constants
ETHIOPIAN_YEAR_OFFSET = 8
ETHIOPIAN_MONTHS = [
    "Meskerem", "Tikimit", "Hidar", "Tahesas", "Tir", "Yekatit", "Megabit", 
    "Miazia", "Genbot", "Sene", "Hamle", "Nehase", "Pagume"
]

def ethiopian_to_gregorian(year, month, day):
  
    return datetime(year + ETHIOPIAN_YEAR_OFFSET, month, day)

def gregorian_to_ethiopian(date):
   
    return (date.year - ETHIOPIAN_YEAR_OFFSET, date.month, date.day)

def generate_periods(periodtype, year=None, start_date=None, end_date=None, period_group=['fixed']):
    today = datetime.today()
    current_ethiopian_year = today.year - ETHIOPIAN_YEAR_OFFSET
    year = year if year else current_ethiopian_year  # Use default year if not specified

    all_periods = []

    # Iterate over each period group (relative, fixed, etc.)
    for group in period_group:
        periods = []

        if group == 'fixed':
            # Fixed Periods
            if periodtype == 'daily':
                start_date = ethiopian_to_gregorian(year, 1, 1) if not start_date else start_date
                end_date = ethiopian_to_gregorian(year, 13, 6) if not end_date else end_date

                current_date = start_date
                while current_date <= end_date:
                    eth_year, eth_month, eth_day = gregorian_to_ethiopian(current_date)
                    period_name = f"{eth_year}-{eth_month:02d}-{eth_day:02d}"
                    period_id = f"{eth_year}{eth_month:02d}{eth_day:02d}"  # YYYYMMDD format
                    periods.append({"period_id": period_id, "period_name": period_name})
                    current_date += timedelta(days=1)

            elif periodtype == 'Weekly':
                start_date = ethiopian_to_gregorian(year, 1, 1) if not start_date else start_date
                end_date = ethiopian_to_gregorian(year, 13, 6) if not end_date else end_date

                current_date = start_date
                week_number = 1
                while current_date <= end_date:
                    end_week = current_date + timedelta(days=6)  # 7 days = 1 week
                    eth_start = gregorian_to_ethiopian(current_date)
                    eth_end = gregorian_to_ethiopian(end_week)
                    period_name = f"{eth_start[0]}-{eth_start[1]:02d}-{eth_start[2]:02d} to {eth_end[0]}-{eth_end[1]:02d}-{eth_end[2]:02d}"
                    period_id = f"{eth_start[0]}W{week_number}"  # YYYYWn format
                    periods.append({"period_id": period_id, "period_name": period_name})
                    current_date += timedelta(days=7)
                    week_number += 1

            elif periodtype == 'Monthly':
                # Generate periods for the last 10 years
                for year_offset in range(2):
                    target_year = current_ethiopian_year - year_offset
                    for month_index, month in enumerate(ETHIOPIAN_MONTHS, start=1):
                        period_name = f"{month} {target_year}"
                        period_id = f"{target_year}{month_index:02d}"  # YYYYMM format
                        periods.append({"period_id": period_id, "period_name": period_name})

            elif periodtype == 'yearly':
                # Generate periods for the last 10 years
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    period_name = f"{target_year}"
                    period_id = f"{target_year}"  # YYYY format
                    periods.append({"period_id": period_id, "period_name": period_name})

        elif group == 'relative':
            # Relative Periods
            if periodtype == 'Monthly':
                # Last Month
                periods.append({
                    "period_id": "LAST_MONTH",
                    "period_name": "LAST_MONTH"
                })

                # This Month
                periods.append({
                    "period_id": "THIS_MONTH",
                    "period_name": "THIS_MONTH"
                })
                      # This Month
                periods.append({
                    "period_id": "LAST_3_MONTHS",
                    "period_name": "LAST_3_MONTHS"
                })

                # Last 6 Months
                periods.append({
                    "period_id": "LAST_6_MONTHS",
                    "period_name": "LAST_6_MONTHS"
                })

                # Last 12 Months
                periods.append({
                    "period_id": "LAST_12_MONTHS",
                    "period_name": "LAST_12_MONTHS"
                })

        else:
            print(f"Unsupported period group: {group}")

        all_periods.extend(periods)  # Collect all periods for both 'relative' and 'fixed'

    return all_periods


# Function to fetch datasets
def fetch_datasets():
    url = f"{BASE_URL}/api/dataSets.json?fields=id,periodType,dataInputPeriods,dataSetElements(dataElement(id,name))"
    data_sets = []

    while url:
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()
        page_data = response.json()

        for data_set in page_data.get('dataSets', []):
            data_set_info = {
                'periodType': data_set.get('periodType'),
                'dataElements': [
                    {
                        'id': element['dataElement']['id'],
                        'name': element['dataElement']['name']
                    }
                    for element in data_set.get('dataSetElements', [])
                ]
            }
            data_sets.append(data_set_info)

        url = page_data.get('pager', {}).get('nextPage')

    logger.info(f"Fetched a total of {len(data_sets)} data sets.")
    return data_sets

def group_data_elements_by_period_type(data_sets):
    grouped_data = {}

    for data_set in data_sets:
        # Check if data_set is a dictionary
        if not isinstance(data_set, dict):
            print(f"Warning: Skipping non-dictionary item: {data_set}")
            continue  # Skip this item and move to the next one

        # Safely extract periodType and dataElements
        period_type = data_set.get('periodType', {}).get('name')
        if period_type not in grouped_data:
            grouped_data[period_type] = []

        grouped_data[period_type].extend(data_set.get('dataElements', []))

    return grouped_data
def validate_data_sets(data_sets):
    valid_data_sets = []
    for item in data_sets:
        if isinstance(item, dict) and 'periodType' in item and 'dataElements' in item:
            valid_data_sets.append(item)
        else:
            print(f"Invalid data set skipped: {item}")
    return valid_data_sets

def fetch_data_elements():
    de_url = f"{BASE_URL}/api/dataElements.json"
    data_elements = []    
    while de_url:
        response = session.get(de_url)
        response.raise_for_status()        
        # Get the data elements from the current page
        page_data = response.json()
        data_elements.extend(page_data.get('dataElements', []))    
               
        # Update the de_url to the next page if available
        de_url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(data_elements)} data elements.")
    return data_elements
def filter_maternal_and_child_health_data_elements(data_elements):
    # Define a list of keywords related to maternal and child health
    maternal_child_keywords = [
        "Maternal", "Child", "Pregnancy", "Delivery", "Newborn", "Infant", 
        "Antenatal", "Postnatal", "ANC", "Post-abortion", "Family Planning", 
        "Contraceptive", "IUD", "Implanon", "Sterilization", "MVA", "Post-abortion care"
    ]
    
    # Filter the data elements based on displayName containing maternal and child health keywords
    filtered_elements = [
        de for de in data_elements 
        if any(keyword.lower() in de['displayName'].lower() for keyword in maternal_child_keywords)
    ]
    
    logger.info(f"Filtered {len(filtered_elements)} maternal and child health data elements.")
    return filtered_elements
def fetch_mch_data_elements():
    de_url = f"{BASE_URL}/api/dataElements.json"
    mch_keywords = [
        "abortion", "postpartum", "IUD", "contraceptive", "oxytocin", 
        "misoprostol", "maternal", "child", "maternity", "delivery", "family planning", "pregnancy"
    ]
    
    mch_data_elements = []
    
    while de_url:
        response = session.get(de_url)
        response.raise_for_status()
        
        # Get the data elements from the current page
        page_data = response.json()
        data_elements = page_data.get('dataElements', [])
        
        # Filter data elements related to MCH
        for element in data_elements:
            if any(keyword.lower() in element['displayName'].lower() for keyword in mch_keywords):
                mch_data_elements.append(element)
        
        # Update de_url to the next page if available
        de_url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(mch_data_elements)} MCH-related data elements.")
    return mch_data_elements
# Function to fetch indicators using the Analytics API
def fetch_indicators():
    url = f"{BASE_URL}/api/indicators.json"
    indicators = []
    
    while url:
        response = session.get(url, params={'fields': 'id,name'})
        response.raise_for_status()        
        # Get the indicator data from the current page
        page_data = response.json()
        indicators.extend(page_data.get('indicators', []))
        # Update the url to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(indicators)} indicators.")
    return indicators


##   USING MULTI-PROCESSING/MULTI-THREADING ############
import concurrent.futures

def fetch_data_parallel(data_elements, org_units, periods):
    data_value_sets = []

    # Function to fetch data for a specific combination
    def fetch_data_for_combination(data_element, org_unit, period):
        analytics_url = f"{BASE_URL}/api/40/analytics"
        dimensions = [
            f'dx:{data_element["id"]}',
            f'pe:{period}',
            f'ou:{org_unit["id"]}'
        ]
        params = {'dimension': ','.join(dimensions), 'outputType': 'json'}

        try:
            response = session.get(analytics_url, params=params)
            if response.status_code == 200:
                data = response.json()
                if 'rows' in data and data['rows']:
                    for row in data['rows']:
                        data_value_sets.append({
                            'data_element_id': data_element['id'],
                            'period': period,
                            'org_unit_id': org_unit['id'],
                            'data_value': row[2]  # Assuming data value is in 3rd column
                        })
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching data for {data_element['id']}, {org_unit['id']}, {period}: {e}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = []
        for de in data_elements:
            for ou in org_units:
                for period in periods:
                    futures.append(executor.submit(fetch_data_for_combination, de, ou, period))
        
        # Wait for all futures to complete
        concurrent.futures.wait(futures)
    return data_value_sets

###       END OF PARALLEL PROCESSING                   ###



# Function to check data availability
def check_data_availability(data_elements, org_units, periods):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here
    for org_unit in org_units:
        for data_element in data_elements:
            for period in periods:
                # Construct the dimensions string
                dimensions = [
                    f'dx:{data_element["id"]}',  # Data element ID
                    f'pe:{period}',              # Period ID
                    f'ou:{org_unit["id"]}'       # Organization unit ID
                ]
                params = {
                    'dimension': ','.join(dimensions),  # Join dimensions with commas
                    'filter': f'ou:{org_unit["id"]}',  # Filter for organization unit
                    'displayProperty': 'NAME',         # Display property
                    'includeNumDen': 'true',          # Include numerator and denominator
                    'skipMeta': 'true',               # Skip metadata
                    'skipData': 'false',              # Don't skip data
                    'outputType': 'json'              # Output in JSON format
                }
                try:
                    response = session.get(analytics_url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        if 'rows' in data and data['rows']:
                            logger.info(f"Data exists for data element {data_element['id']}, org unit {org_unit['id']}, period {period}.")
                        else:
                            logger.warning(f"No data found for data element {data_element['id']}, org unit {org_unit['id']}, period {period}.")
                    else:
                        logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error checking data availability for data element {data_element['id']}, org unit {org_unit['id']}, period {period}: {e}")
def extract_periods_from_analytics(analytics_url, data_elements, org_units):
    
    periods = set()  # Using a set to avoid duplicates
    try:
        for data_element in data_elements:
            for org_unit in org_units:
                # Construct the dimension string
                dimensions = [
                    f'dx:{data_element}',  # Data element ID
                    f'ou:{org_unit}',       # Organization unit ID
                ]
                
                params = {
                    'dimension': ','.join(dimensions),  # Join dimensions with commas
                    'outputType': 'json',               # Set output type to JSON
                    'skipMeta': 'false',                # Don't skip metadata (for periods)
                    'skipData': 'true',                 # Skip actual data, only need metadata
                }
                # Request data from the API
                response = requests.get(analytics_url, params=params)
                response.raise_for_status()  # Raise an error for 4xx and 5xx responses
                logger.info(f"Response status code: {response.status_code}")
                logger.info(f"Raw response: {response.text}")
                data = response.json()

                # Check if the metadata contains periods (this is where the periods are typically found)
                if 'metaData' in data and 'dimensions' in data['metaData']:
                    # Extract periods from the dimensions part of the metadata
                    if 'pe' in data['metaData']['dimensions']:
                        periods.update(data['metaData']['dimensions']['pe'])  # Assuming 'pe' is the period key

                # Logging the available periods for this data element and org unit
                logger.info(f"Available periods for data element {data_element} and org unit {org_unit}: {periods}")
        
        # Convert the set to a sorted list
        return sorted(list(periods))

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from the analytics endpoint: {e}")
        return []
def save_dict_to_csv(dictionary, filename):
    def print_dict_as_table(dictionary):
        """Print the dictionary as a table with a vertical line separator between 'id' and 'displayname'."""
        print(f"{'id':<15}| {'displayname'}")  # Header with vertical line separator
        print('-' * 30)  # Line separator
        for key, value in dictionary.items():
            print(f"{key:<15}| {value}")  # Print each key-value pair with vertical line separator

    try:
        # Print the table format first
        print_dict_as_table(dictionary)

        # Save the data to the CSV file with vertical line separator
        with open(filename, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['id', 'displayname'])  # Write header with columns
            
            # Write each key-value pair with vertical line as a separator in the file
            for key, value in dictionary.items():
                file.write(f"{key}|{value}\n")  # Use vertical line as separator between columns

        print(f"Dictionary saved to {filename}")
    except Exception as e:
        print(f"Error saving dictionary to {filename}: {e}")

def check_specific_data_availability(data_element_id, org_unit_id, period_id):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here

    # Verify the period format and print it for debugging
    logger.debug(f"Checking data availability for data element {data_element_id}, org unit {org_unit_id}, period {period_id}")

    # Ensure the period_id is correctly passed in the format "pe:{period_id}"
    dimensions = [
        f'dx:{data_element_id}',  # Data element ID
        f'pe:{period_id}',         # Correct period reference using "pe" and period_id
        f'ou:{org_unit_id}'       # Organization unit ID (passed as a filter)
    ]

    params = {
        'dimension': ','.join(dimensions),  # Join dimensions with commas
        'outputType': 'json'                # Output in JSON format
    }

    try:
        response = session.get(analytics_url, params=params)
        logger.debug(f"Request URL: {analytics_url}")
        logger.debug(f"Request Params: {params}")
        
        if response.status_code == 200:
            data = response.json()
            logger.debug(f"Response Data: {data}")
            if 'rows' in data and data['rows']:
                logger.info(f"Data exists for data element {data_element_id}, org unit {org_unit_id}, period {period_id}.")
                return True  # Data exists
            else:
                logger.warning(f"No data found for data element {data_element_id}, org unit {org_unit_id}, period {period_id}.")
                return False  # No data
        else:
            logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
            return False  # Request failed
    except requests.exceptions.RequestException as e:
        logger.error(f"Error checking data availability for data element {data_element_id}, org unit {org_unit_id}, period {period_id}: {e}")
        return False  # Exception during request


def fetch_data_value_sets(data_elements, org_units, periods):
    data_value_sets = []
    for de in data_elements:
        for ou in org_units:
            for period in periods:
                # Ensure org_unit is a dictionary with 'id' key, or use it directly as an ID
                org_unit_id = ou['id'] if isinstance(ou, dict) else ou

                # Fetch the data
                analytics_url = f"{BASE_URL}/api/40/analytics"
                dimensions = [
                    f'dx:{de["id"]}',  # Data element ID
                    f'pe:{period}',     # Period ID
                    f'ou:{org_unit_id}' # Organization unit ID (now explicitly part of dimension)
                ]
                params = {
                    'dimension': ','.join(dimensions),  # List of dimensions
                    'outputType': 'json',               # Ensure JSON output
                    'skipData': 'false'                 # Ensure data is included
                }

                try:
                    response = session.get(analytics_url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        logger.debug(f"Response Data: {data}")  # Log the response for debugging
                        if 'rows' in data and data['rows']:
                            for row in data['rows']:
                                # Ensure org_unit_id is in the row (it should be the 3rd item in the row)
                                if len(row) > 2:
                                    org_unit_from_row = row[2]  # Assuming org_unit_id is at position 2 in the row
                                    if org_unit_from_row != org_unit_id:
                                        logger.warning(f"Org unit mismatch: Expected {org_unit_id}, found {org_unit_from_row}")
                                    else:
                                        data_value_sets.append(row)
                                else:
                                    logger.warning(f"Missing org_unit_id in row: {row}")
                    else:
                        logger.error(f"Failed to fetch data value sets: {response.status_code} - {response.content}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error fetching data value sets: {e}")

    return data_value_sets


def fetch_data_if_available(data_elements, org_units, periods):
    if not data_elements or not org_units or not periods:
        print("Error: Data elements, organization units, and periods must be non-empty lists.")
        return []

    data_value_sets = []

    for de in data_elements:
        for ou in org_units:
            org_unit_id = ou['id'] if isinstance(ou, dict) else ou

            for period in periods:
                # Extract period_id from the period dictionary
                period_id = period.get('period_id')  # Use .get() to avoid KeyError

                if not period_id:
                    logger.warning(f"Missing 'period_id' in period: {period}")
                    continue  # Skip this period if 'period_id' is missing

                # Debugging output to ensure the period is correct
                logger.debug(f"Checking data availability for period_id {period_id}")

                if check_specific_data_availability(de['id'], org_unit_id, period_id):
                    logger.info(f"Fetching data for data element {de['id']}, org unit {org_unit_id}, period_id {period_id}.")
                    fetched_data = fetch_data_value_sets([de], [ou], [period_id])
                    data_value_sets.extend(fetched_data)

    print(f"Fetched {len(data_value_sets)} data value sets.")
    
    try:
        if data_value_sets:
            print(json.dumps(data_value_sets, indent=2))
    except Exception as e:
        print(f"Error printing data value sets: {e}")

    return data_value_sets

# Function to fetch indicator groups
def fetch_indicator_groups():
    url = f"{BASE_URL}/api/indicatorGroups.json"
    indicator_groups = []
    
    while url:
        try:
            # Make a GET request to the API with basic authentication
            response = requests.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching data from {url}: {e}")
            break  # Exit the loop if there's an error

        # Get the indicator group data from the current page
        page_data = response.json()

        # Add all indicator groups from the current page
        indicator_groups.extend(page_data.get('indicatorGroups', []))

        # Update the URL to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(indicator_groups)} indicator groups.")
    return indicator_groups

# Function to fetch details of the specific indicators based on their IDs
def fetch_indicator_details(indicator_ids):
    indicators = []
    for indicator_id in indicator_ids:
        url = f"{BASE_URL}/api/indicators/{indicator_id}.json"
        try:
            # Make a GET request to the API for the indicator
            response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
            indicator_data = response.json()
            indicators.append(indicator_data)
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching indicator {indicator_id}: {e}")
    
    return indicators

# Function to fetch and filter maternal and child health indicators using the Analytics API
def fetch_indicators_in_groups(group_names=["01 - Reproductive and Maternal Health", "04 - Child Health"]):
    # Initialize a list to store the combined indicators
    all_indicators = []

    # Step 1: Fetch all indicator groups
    indicator_groups = fetch_indicator_groups()

    for group_name in group_names:
        # Step 2: Find the ID for the target group (either "Reproductive and Maternal Health" or "04 - CHILD Health")
        target_group_id = None
        for group in indicator_groups:
            if group.get('displayName') == group_name:
                target_group_id = group.get('id')
                break

        if not target_group_id:
            logger.error(f"Indicator group '{group_name}' not found.")
            continue

        # Step 3: Fetch the indicator group details using the group ID
        url = f"{BASE_URL}/api/indicatorGroups/{target_group_id}.json"
        try:
            response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
            group_data = response.json()

            # Extract only the indicator IDs
            indicator_ids = [indicator['id'] for indicator in group_data.get('indicators', [])]

            # Step 4: Fetch indicator details (names) using the indicator IDs
            indicators_details = fetch_indicator_details(indicator_ids)

            # Step 5: Combine the indicator IDs with their names
            indicators_with_names = []
            for indicator in indicators_details:
                indicator_info = {
                    'id': indicator.get('id'),
                    'name': indicator.get('name')  # Assuming 'name' is the key for the indicator's name
                }
                indicators_with_names.append(indicator_info)

            logger.info(f"Fetched a total of {len(indicators_with_names)} indicators for '{group_name}'.")
            all_indicators.extend(indicators_with_names)  # Add the indicators to the combined list

        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching indicator group data for '{group_name}': {e}")

    # Return the combined list of all indicators from both groups
    return all_indicators

# Function to check data availability for specific parameters (indicator, orgunit, period)
def check_specific_indicator_availability(indicator_id, org_unit_id, period):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here

    # Construct the dimensions string
    dimensions = [
        f'dx:{indicator_id}',  # Indicator ID
        f'pe:{period}',         # Period ID
        f'ou:{org_unit_id}'     # Organization unit ID
    ]

    params = {
        'dimension': ','.join(dimensions),  # Join dimensions with commas
        'outputType': 'json'                # Output in JSON format
    }

    try:
        response = session.get(analytics_url, params=params)
        logger.debug(f"Request URL: {analytics_url}")
        logger.debug(f"Request Params: {params}")
        
        if response.status_code == 200:
            data = response.json()
            logger.debug(f"Response Data: {data}")
            if 'rows' in data and data['rows']:
                logger.info(f"Data exists for indicator {indicator_id}, org unit {org_unit_id}, period {period}.")
                return True  # Data exists
            else:
                logger.warning(f"No data found for indicator {indicator_id}, org unit {org_unit_id}, period {period}.")
                return False  # No data
        else:
            logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
            return False  # Request failed
    except requests.exceptions.RequestException as e:
        logger.error(f"Error checking data availability for indicator {indicator_id}, org unit {org_unit_id}, period {period}: {e}")
        return False  # Exception during request


# Function to fetch data value sets when data is available
def fetch_indicator_value_sets(indicators, org_units, periods):
    indicator_value_sets = []
    
    # Assuming you have implemented the logic to fetch indicator value sets
    for indicator in indicators:
        for org_unit in org_units:
            for period in periods:
                # Fetch the data using your method (this is an example)
                analytics_url = f"{BASE_URL}/api/40/analytics"
                dimensions = [
                    f'dx:{indicator["id"]}',  # Indicator ID
                    f'pe:{period}',           # Period ID
                    f'ou:{org_unit["id"]}'    # Organization unit ID
                ]
                params = {
                    'dimension': ','.join(dimensions),
                    'outputType': 'json'
                }
                try:
                    response = session.get(analytics_url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        if 'rows' in data and data['rows']:
                            indicator_value_sets.extend(data['rows'])
                    else:
                        logger.error(f"Failed to fetch indicator value sets: {response.status_code} - {response.content}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error fetching indicator value sets: {e}")
    
    return indicator_value_sets


# Updated function to integrate both indicator availability check and data fetch
def fetch_indicators_if_available(indicators, org_units, periods):
    # Validate inputs
    if not indicators or not org_units or not periods:
        print("Error: Indicators, organization units, and periods must be provided.")
        return []

    indicator_value_sets = []
    
    # Step 1: Check Indicator Availability for each combination of indicators, org units, and periods
    for indicator in indicators:
        for org_unit in org_units:
            if isinstance(org_unit, dict):  # Ensure org_unit is a dictionary
                org_unit_id = org_unit['id']  # Access the 'id' field from the dictionary
            else:
                # If org_unit is a string (just an ID), use it directly
                org_unit_id = org_unit

            for period in periods:
                # Ensure period is a dictionary and has the correct key
                if isinstance(period, dict) and 'period_id' in period:
                    period_id = period['period_id']
                else:
                    logger.error(f"Invalid period format: {period}")
                    continue

                # Step 2: Check if data exists for this combination
                if check_specific_indicator_availability(indicator['id'], org_unit_id, period_id):
                    # Step 3: If data exists, fetch data using fetch_indicator_value_sets
                    logger.info(f"Fetching data for indicator {indicator['id']}, org unit {org_unit_id}, period {period_id}.")
                    fetched_data = fetch_indicator_value_sets([indicator], [org_unit], [period_id])
                    indicator_value_sets.extend(fetched_data)

    print(f"Fetched {len(indicator_value_sets)} indicator value sets.")
    return indicator_value_sets

# Function to create tables in PostgreSQL with Star Schema structure
def create_star_schema_tables(engine):
    metadata = MetaData()
    
    # Create the period dimension table
    dim_period = Table('dim_period', metadata,
                       Column('period_id', String, primary_key=True),
                       Column('period_name', String, unique=True))
    
    # Create the organization unit dimension table
    dim_org_unit = Table('dim_organization_unit', metadata,
                         Column('org_unit_id', String, primary_key=True),
                         Column('org_unit_name', String))
    
    # Create the data element dimension table (replacing the dataset dimension)
    dim_data_element = Table('dim_data_element', metadata,
                             Column('data_element_id', String, primary_key=True),
                             Column('data_element_name', String))
    # Create the indicator dimension table
    dim_indicator = Table('dim_indicator', metadata,
                          Column('indicator_id', String, primary_key=True),
                          Column('indicator_name', String))
        # Create the fact table for indicator data values
    dim_indicator_data_value = Table('dim_indicator_data_value', metadata,
                                 Column('fact_id', Integer, primary_key=True, autoincrement=True),
                                 Column('data_value', Float),
                                 Column('period_id', Integer, ForeignKey('dim_period.period_id')),
                                 Column('org_unit_id', String, ForeignKey('dim_organization_unit.org_unit_id')),
                                 Column('indicator_id', String, ForeignKey('dim_indicator.indicator_id')))
    
    # Create the fact data table
    fact_data = Table('fact_data', metadata,
                      Column('fact_id', Integer, primary_key=True),
                      Column('data_value', Float),
                      Column('period_id', Integer, ForeignKey('dim_period.period_id')),
                      Column('org_unit_id', String, ForeignKey('dim_organization_unit.org_unit_id')),
                      Column('data_element_id', String, ForeignKey('dim_data_element.data_element_id')))
    
    # Create all tables in the database
    try:
        metadata.create_all(engine)
        logger.info("Star schema tables created successfully.")
    except Exception as e:
        logger.error(f"Error creating star schema tables: {e}")


def load_to_database(data_value_sets, org_units, data_elements, engine):
    with engine.connect() as conn:
        with conn.begin():
            try:
                periods_to_insert = []
                org_units_to_insert = []
                data_elements_to_insert = []
                fact_data_to_insert = []

                # Populate org_units_to_insert
                for org_unit in org_units:
                    org_unit_id = org_unit.get('id')
                    org_unit_name = org_unit.get('displayName')
                    if org_unit_id and org_unit_name:
                        org_units_to_insert.append((org_unit_id, org_unit_name))

                # Populate data_elements_to_insert from data_value_sets
                for data_value_set in data_value_sets:
                    if isinstance(data_value_set, list):
                        data_element_id = data_value_set[0]
                        data_element_name = None  # We'll get this later from the data_elements parameter

                        # Add data_element if not already in the list
                        if data_element_id and data_element_id not in [item[0] for item in data_elements_to_insert]:
                            for data_element in data_elements:
                                if data_element['id'] == data_element_id:
                                    data_element_name = data_element.get('displayName')
                                    data_elements_to_insert.append((data_element_id, data_element_name))

                # Populate periods_to_insert from data_value_sets
                unique_periods = set()  # Use a set to track unique periods
                for data_value_set in data_value_sets:
                    if isinstance(data_value_set, list) and len(data_value_set) >= 2:
                        period = data_value_set[1]  # The period is the second element in the list
                        if period and period not in unique_periods:
                            unique_periods.add(period)
                            # Validate the period format (YYYYMM)
                            if len(period) == 6 and period.isdigit():
                                year = period[:4]  # Extract the year (first 4 digits)
                                month_index = int(period[4:6]) - 1  # Convert to 0-based index
                                logger.debug(f"Processing period: {period}, year: {year}, month_index: {month_index}")

                                if 0 <= month_index < len(ETHIOPIAN_MONTHS):
                                    period_name = f"{ETHIOPIAN_MONTHS[month_index]} {year}"
                                    logger.debug(f"Mapped period_name: {period_name}")
                                    periods_to_insert.append((period, period_name))
                                else:
                                    logger.warning(f"Invalid month index in period: {period}")
                            else:
                                logger.warning(f"Invalid period format: {period}")

                # Insert into dim_period table
                if periods_to_insert:
                    conn.execute(text("""
                        INSERT INTO dim_period (period_id, period_name) 
                        VALUES (:period_id, :period_name) 
                        ON CONFLICT (period_id) DO NOTHING
                    """), [{'period_id': period[0], 'period_name': period[1]} for period in periods_to_insert])

                # Rest of the function remains the same...
            except Exception as e:
                logger.error(f"Error loading data into the database: {e}")
                raise
def load_indicator_data_to_database(data_value_sets, indicators, engine):
    with engine.connect() as con:
        with con.begin():
            try:
                indicators_to_insert = []
                indicator_data_to_insert = []

                # Populate indicators_to_insert from indicators
                for indicator in indicators:
                    indicator_id = indicator.get('id')
                    indicator_name = indicator.get('name')
                    if indicator_id and indicator_name:
                        indicators_to_insert.append((indicator_id, indicator_name))
                # Process the data_value_sets
                for data_value_set in data_value_sets:
                    if not (isinstance(data_value_set, list) and len(data_value_set) == 4):
                        logger.error(f"Invalid data_value_set format: {data_value_set}")
                        continue
                    try:
                        indicator_id = data_value_set[0]
                        period_name = data_value_set[1]
                        org_unit_id = data_value_set[2]
                        data_value = float(data_value_set[3])
                        indicator_data_to_insert.append((period_name, org_unit_id, indicator_id, data_value))
                    except (ValueError, IndexError) as e:
                        logger.error(f"Error processing data_value_set {data_value_set}: {e}")

                # Insert into dim_indicator table only if there are indicators to insert
                if indicators_to_insert:
                    con.execute(text("""
                        INSERT INTO dim_indicator (indicator_id, indicator_name) 
                        VALUES (:indicator_id, :indicator_name) 
                        ON CONFLICT (indicator_id) DO NOTHING
                        """), [{'indicator_id': indicator[0], 'indicator_name': indicator[1]} for indicator in indicators_to_insert])

                # Fetch the IDs from the dimension tables
                period_ids = con.execute(text("SELECT period_name, period_id FROM dim_period")).fetchall()
                org_unit_ids = con.execute(text("SELECT org_unit_id, org_unit_name FROM dim_organization_unit")).fetchall()
                indicator_ids = con.execute(text("SELECT indicator_id, indicator_name FROM dim_indicator")).fetchall()

                # Create dictionaries for quick lookup
                period_id_map = {period_name: period_id for period_name, period_id in period_ids}
                org_unit_id_map = {org_unit_id: org_unit_id for org_unit_id, _ in org_unit_ids}
                indicator_id_map = {indicator_id: indicator_name for indicator_id, _ in indicator_ids}

                # Check for missing period_name values
                period_names_in_data = {data_value_set[1] for data_value_set in data_value_sets if isinstance(data_value_set, list) and len(data_value_set) == 4}
                period_names_in_db = {period_name for period_name, _ in period_ids}
                missing_period_names = period_names_in_data - period_names_in_db

                # Insert missing periods into dim_period
                if missing_period_names:
                    logger.info(f"Inserting missing periods into dim_period: {missing_period_names}")
                    con.execute(text("""
                        INSERT INTO dim_period (period_name) 
                        VALUES (:period_name) 
                        ON CONFLICT (period_name) DO NOTHING
                        """), [{'period_name': period_name} for period_name in missing_period_names])

                    # Refresh period_id_map after inserting missing periods
                    period_ids = con.execute(text("SELECT period_name, period_id FROM dim_period")).fetchall()
                    period_id_map = {period_name: period_id for period_name, period_id in period_ids}

                # Prepare indicator data with foreign keys
                valid_indicator_data = []
                for period_name, org_unit_id, indicator_id, data_value in indicator_data_to_insert:
                    period_id = period_id_map.get(period_name)
                    org_unit_id_from_db = org_unit_id_map.get(org_unit_id)
                    indicator_name = indicator_id_map.get(indicator_id)

                    if period_id is None:
                        logger.debug(f"Missing period_id for period_name: {period_name}")
                    if org_unit_id_from_db is None:
                        logger.debug(f"Missing org_unit_id for org_unit_id: {org_unit_id}")
                    if indicator_name is None:
                        logger.debug(f"Missing indicator_name for indicator_id: {indicator_id}")

                    if period_id is not None and org_unit_id_from_db is not None and indicator_name is not None:
                        valid_indicator_data.append((data_value, period_id, org_unit_id_from_db, indicator_id))
                    else:
                        missing_keys = []
                        if period_id is None:
                            missing_keys.append('period_id')
                        if org_unit_id_from_db is None:
                            missing_keys.append('org_unit_id')
                        if indicator_name is None:
                            missing_keys.append('indicator_id')
                        logger.warning(f"Skipping indicator_data_value_set due to missing foreign key(s): {', '.join(missing_keys)}")

                # Bulk insert into dim_indicator_data_value table
                if valid_indicator_data:
                    batch_size = 1000
                    for i in range(0, len(valid_indicator_data), batch_size):
                        batch = valid_indicator_data[i:i + batch_size]
                        con.execute(text("""
                            INSERT INTO dim_indicator_data_value (data_value, period_id, org_unit_id, indicator_id) 
                            VALUES (:data_value, :period_id, :org_unit_id, :indicator_id)
                            """), [{'data_value': data[0], 'period_id': data[1], 'org_unit_id': data[2], 'indicator_id': data[3]} for data in batch])
                else:
                    logger.warning("No valid indicator data to insert.")

                logger.info("Indicator data loaded into the database successfully.")
            except Exception as e:
                logger.error(f"Error loading indicator data to database: {e}")
                logger.debug(f"Data Value Sets: {data_value_sets}")
def save_data_value_sets_to_json(data_value_sets, filename):
    try:
        with open(filename, 'w') as json_file:
            json.dump(data_value_sets, json_file, indent=4)  # Write data to JSON file with indentation
        logger.info(f"Data value sets saved to {filename} successfully.")
    except Exception as e:
        logger.error(f"Error saving data value sets to JSON file: {e}")

# Main function
def main(db_host, db_user, db_password, db_name, db_port):
    logger.info("Starting the data extraction process")    
    # Fetch organization units, data elements, and datasets
    

  # Call the function with the specific organization unit ID
    org_units = fetch_org_units('QeomUYeJijB')
    if org_units:
        logger.info(f"Found the organization unit: {org_units[0]}")
    else:
        logger.info("Organization unit not found.")
    data_elements = fetch_data_elements()
    filtered_data_elements = filter_maternal_and_child_health_data_elements(data_elements)
    indicators = fetch_indicators()
    datasets = fetch_datasets()
    
    if not org_units or not datasets:
        logger.error("Failed to fetch necessary data from API.")
        return
    # # Get start and end dates from datasets
    # start_date, end_date = get_start_end_dates()
    period_types = fetch_period_types()
    data_sets = fetch_datasets()
    #     # Validate data_sets before processing
    # data_sets = validate_data_sets(data_sets)
    # # Group data elements by period type
    # grouped_data = group_data_elements_by_period_type(data_sets)
    # for period_type, data_elements in grouped_data.items():
    #     logger.info(f"Period Type: {period_type}")
    #     for element in data_elements:
    #         logger.info(f"  Data Element: {element['name']} (ID: {element['id']})")
    # periods = fetch_periods(start_date, end_date)
    periods = generate_periods('Monthly', period_group=['fixed', 'relative'])
    save_dict_to_csv(data_elements, 'data_elements.csv')
    save_dict_to_csv(org_units, 'org_units.csv') 
    # periods = extract_periods_from_analytics(analytics_url, data_elements, org_units)
    # logger.info(f"Extracted periods: {periods}")
    logger.info("Metadata fetched successfully. Proceeding with database operations.")
    engine = create_engine(f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
    create_star_schema_tables(engine)
    # check = check_specific_data_availability(filtered_data_elements, org_units, periods)
    # Define a list of keywords that identify maternal and child health data elements
    
    indicator_groups = fetch_indicator_groups()
    logger.info(f"Indicator groups fetched: {indicator_groups[:5]}")  # Just print the first 5 filtered indicator groups as an example
    # Fetch indicators specifically for "Reproductive and Maternal Health" group
    indicators_in_group = fetch_indicators_in_groups(["01 - Reproductive and Maternal Health", "04 - Child Health"])
    logger.info(f"Filtered Indicators for 'Reproductive and Maternal Health' fetched: {indicators_in_group[:5]}")  # Just print the first 5 indicators as an example
    
    # fetched_data = fetch_data_if_available(filtered_data_elements, org_units, periods)
    # # Fetch data value sets and process them+
    data_value_sets =fetch_data_if_available(filtered_data_elements,org_units, periods)
     # Step 6: Fetch data values for the indicators and organization unit
    indicator_ids = indicators_in_group  # Pass the entire list of dictionaries
    ind_data_values = fetch_indicators_if_available(indicator_ids, org_units, periods)
    # data_value_sets = fetch_data_value_sets(data_elements, org_units, periods)
    save_data_value_sets_to_json(data_value_sets, 'data_value_sets.json')
    # Load the data_value_sets into the database
    load_to_database(data_value_sets, org_units, filtered_data_elements, engine)
    load_indicator_data_to_database(ind_data_values, indicator_ids,engine)

if __name__ == "__main__":
    db_host = 'localhost'
    db_user = 'superset'
    db_password = 'superset'
    db_name = "superset_new"
    db_port = 5432
    main(db_host, db_user, db_password, db_name, db_port)
