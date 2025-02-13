from dhis2 import Api

# Correct the base URL to include the protocol
api = Api('https://play.dhis2.org/2.33.4', 'admin', 'district')

# Step 1: Query Data Elements Metadata and store to dictionary
# format: {id:name}
de_list = {}

try:
    r = api.get('dataElements', params={'paging': 'false', 'fields': 'id,name'})
    r.raise_for_status()  # Raise an error for bad responses
    de_data = r.json()

    for de in de_data['dataElements']:
        de_list[de['id']] = de['name']
except Exception as e:
    print(f"Error fetching data elements: {e}")

# Step 2: Query DataValueSets
dvalue_data = {}  # Initialize dvalue_data to avoid NameError
try:
    # Replace 'YOUR_DATASET_ID', 'YOUR_PERIOD', and 'YOUR_ORG_UNIT_ID' with actual values
    t = api.get('dataValueSets', params={'dataSet': 'QX4ZTUbOt3a', 'period': '202006', 'orgUnit': 'DiszpKrYNg8'})
    t.raise_for_status()  # Raise an error for bad responses
    dvalue_data = t.json()
except Exception as e:
    print(f"Error fetching data value sets: {e}")

# Step 3: Iterate over data values and de dictionary & print
print("DE_ID, DE_Name, Period, OrgUnit, Value")
if 'dataValues' in dvalue_data:
    for dvalue in dvalue_data['dataValues']:
        de_id = dvalue['dataElement']
        period = dvalue['period']
        org_unit = dvalue['orgUnit']
        value = dvalue['value']
        print(de_id, ',', de_list.get(de_id, 'Unknown DE Name'), ',', period, ',', org_unit, ',', value)
else:
    print("No data values found.")