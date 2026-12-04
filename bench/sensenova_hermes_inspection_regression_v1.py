"""Run the established private adapter contract against the inspection candidate."""
import sensenova_hermes_family_regression_v1 as driver
from sensenova_hermes_inspection_v1 import build_plugin

driver.build_plugin=build_plugin

if __name__=='__main__':raise SystemExit(driver.main())
