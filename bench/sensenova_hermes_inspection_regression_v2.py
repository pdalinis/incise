"""Adapter regressions with explicit new exact-ID auto expectations."""
import sensenova_hermes_family_regression_v1 as driver
from sensenova_hermes_inspection_v2 import build_plugin as build_candidate
from sensenova_auto_profile_v1 import hermes_test_contract


def build_plugin(directory):
    build_candidate(directory);hermes_test_contract(directory)


driver.build_plugin=build_plugin

if __name__=='__main__':raise SystemExit(driver.main())
