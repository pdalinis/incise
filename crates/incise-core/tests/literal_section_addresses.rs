//! Explicit section identities and byte-preserving edit expectations, not
//! differential agreement with another resolver making the same decision.
use incise_core::heading::find_sections;
use incise_core::json::{self, Value};
use incise_core::ops::section::{resolve_section, section_address_fields, section_append};

#[test]
fn literal_headings_and_legacy_paths_never_choose_another_section() {
    let Value::Array(cases) = json::parse(include_str!("fixtures/literal_section_addresses.json"))
        .expect("shared public regression vectors")
    else {
        panic!("expected an array of cases");
    };
    assert!(cases.len() >= 20);
    for case in cases {
        let name = case.get("name").unwrap().as_str().unwrap();
        let source = case.get("source").unwrap().as_str().unwrap();
        let address = section_address_fields(case.get("address"));
        let actual = resolve_section(source, &address);
        if let Some(Value::Int(index)) = case.get("expected_index") {
            let sections = find_sections(source);
            let expected = &sections[*index as usize];
            let selected = actual.unwrap_or_else(|e| panic!("{name}: {e}"));
            assert_eq!(selected.start, expected.start, "{name}");
            assert_eq!(selected.path, expected.path, "{name}");
            if let Some(after) = case.get("expected_after").and_then(Value::as_str) {
                let edited = section_append(source, &address, Some("Added."), None).unwrap();
                assert_eq!(edited, after, "{name}: unrelated bytes must survive");
            }
        } else {
            let refused = actual.expect_err(name).to_string();
            if let Some(expected) = case.get("expected_error").and_then(Value::as_str) {
                assert_eq!(refused, expected, "{name}");
            } else {
                let part = case
                    .get("expected_error_contains")
                    .unwrap()
                    .as_str()
                    .unwrap();
                assert!(refused.contains(part), "{name}: {refused}");
            }
            let edit = section_append(source, &address, Some("Added."), None);
            assert_eq!(edit.expect_err(name).to_string(), refused, "{name}");
        }
    }
}
