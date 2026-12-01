"""Auto/prepared candidate regression contracts, with prior assertions retained."""
import sensenova_hermes_family_regression_v1 as driver
from sensenova_hermes_inspection_v3 import build_plugin as build_candidate
from sensenova_auto_profile_v1 import hermes_test_contract as auto_contract
from sensenova_prepared_guard_v1 import hermes_test_contract as prepared_contract


def build_plugin(directory):
    build_candidate(directory);auto_contract(directory);prepared_contract(directory)


driver.build_plugin=build_plugin

if __name__=='__main__':raise SystemExit(driver.main())
