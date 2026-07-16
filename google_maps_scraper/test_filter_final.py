"""Test location_filter.py against the exact bad data the user reported."""
from location_filter import is_valid_for_country

# Exact records the user reported getting (Kenya data)
kenya_records = [
    {"Business_Name": "The Drexel House Kenya",     "Address": "Rhino, 1452 - 00502, Nairobi",   "Phone": "0759 320598"},
    {"Business_Name": "Qaribu inn",                  "Address": "Waiyaki Wy, North",              "Phone": "0717 818898"},
    {"Business_Name": "Hyatt Place Nairobi Westlands","Address": "10 Lower Kabete Rd, Nairobi",   "Phone": "0709 785000"},
    {"Business_Name": "CHAK Guest House",            "Address": "Musa Gitau Rd, Nairobi",         "Phone": "020 8155978"},
    {"Business_Name": "Mercure Nairobi Upper Hill",  "Address": "Longonot Rd, Nairobi",           "Phone": "0719 096000"},
    {"Business_Name": "Hyatt Regency Nairobi",       "Address": "38 Muthithi Rd, Nairobi",        "Phone": "020 3631234"},
    {"Business_Name": "Best Western Premier Westlands","Address": "Karuna Road, Westlands",       "Phone": "0746 444444"},
    {"Business_Name": "Hillpark Hotel",              "Address": "Lower Hill Rd, Nairobi",         "Phone": "0724 256201"},
]

# Legitimate UK records (should NOT be filtered out)
uk_records = [
    {"Business_Name": "The Ritz London",         "Address": "150 Piccadilly, London W1J 9BR",        "Phone": "+44 20 7493 8181"},
    {"Business_Name": "Premier Inn Birmingham",  "Address": "11 Holliday St, Birmingham B1 1TJ",     "Phone": "+44 871 527 8040"},
    {"Business_Name": "Holiday Inn Manchester",  "Address": "Oxford Rd, Manchester M60 7HA",         "Phone": "+44 161 236 8414"},
    {"Business_Name": "Travelodge London",       "Address": "City Rd, London EC1V 2NX",              "Phone": "0871 984 6117"},
]

print("=" * 60)
print("SHOULD ALL BE REJECTED (Kenya data):")
print("=" * 60)
all_rejected = True
for biz in kenya_records:
    valid, reason = is_valid_for_country(biz, "UK")
    status = "[ REJECTED ]" if not valid else "[!! PASSED - BUG !!]"
    if valid:
        all_rejected = False
    print(f"  {status} | {biz['Business_Name']!r:40s} | Reason: {reason}")

print()
print("=" * 60)
print("SHOULD ALL PASS (legitimate UK data):")
print("=" * 60)
all_passed = True
for biz in uk_records:
    valid, reason = is_valid_for_country(biz, "UK")
    status = "[ PASSED ]" if valid else "[!! REJECTED - false positive !!]"
    if not valid:
        all_passed = False
    print(f"  {status} | {biz['Business_Name']!r:40s} | Reason: {reason}")

print()
print("=" * 60)
if all_rejected and all_passed:
    print("PASS: ALL TESTS PASSED - filter is working correctly.")
else:
    print("FAIL: SOME TESTS FAILED - check output above.")
print("=" * 60)
