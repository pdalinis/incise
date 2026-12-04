use incise_core::{
    apply_op, frontmatter_get,
    json::{self, Value},
};

fn set(content: &str, value: Value) -> String {
    let args = Value::Object(vec![
        ("key".into(), Value::Str("field".into())),
        ("value".into(), value),
    ]);
    apply_op(content, "frontmatter-set-typed", Some(&args)).unwrap()
}

#[test]
fn typed_strings_round_trip_as_strings_without_touching_other_bytes() {
    let before = "---\n# Keep this comment\nfield: old # inline\nother: 8\n---\n\n# Notes\n\nKeep the body.\n";
    for input in [
        "true",
        "false",
        "null",
        "7",
        "3.5",
        "2026-09-12",
        "0.5.0",
        "yes",
        "on",
        "~",
        "",
        " café 🐦 ",
        "a\nb\tc\r\u{85}\u{2028}\u{2029}",
        "\\\"quoted",
    ] {
        let value = Value::Str(input.into());
        let after = set(before, value.clone());
        let state = frontmatter_get(&after, None).unwrap();
        let entry = state.keys.iter().find(|key| key.path == "field").unwrap();
        assert_eq!(entry.value_type, "string", "{input:?}");
        assert_eq!(json::parse(&entry.value), Some(value), "{input:?}");
        assert_eq!(
            after,
            before.replacen("field: old", &format!("field: {}", entry.value), 1)
        );
        assert_eq!(set(&after, Value::Str(input.into())), after);
    }
}

#[test]
fn typed_nonstrings_keep_their_json_types_and_legacy_setter_is_unchanged() {
    for (value, kind) in [
        (Value::Bool(true), "boolean"),
        (Value::Bool(false), "boolean"),
        (Value::Int(7), "integer"),
        (Value::Int(-3), "integer"),
        (Value::Float(1.5), "number"),
        (Value::Float(-1.5), "number"),
        (Value::Null, "null"),
    ] {
        let after = set("---\nfield: old\n---\n\nBody.\n", value);
        assert_eq!(
            frontmatter_get(&after, None).unwrap().keys[0].value_type,
            kind
        );
    }
    let args = json::parse(r#"{"key":"field","value":"true"}"#).unwrap();
    let before = "---\nfield: old\n---\n";
    assert_eq!(
        apply_op(before, "frontmatter-set", Some(&args)).unwrap(),
        "---\nfield: true\n---\n"
    );
    assert_eq!(
        apply_op(before, "frontmatter-set-typed", Some(&args)).unwrap(),
        "---\nfield: \"true\"\n---\n"
    );
}

#[test]
fn typed_set_retains_existence_and_collection_refusals() {
    for (before, args) in [
        (
            "---\nfield: old\n---\n",
            r#"{"key":"field","value":"new","must_absent":true}"#,
        ),
        (
            "---\nother: old\n---\n",
            r#"{"key":"field","value":"new","must_exist":true}"#,
        ),
        (
            "---\nfield: [a, b]\n---\n",
            r#"{"key":"field","value":"new"}"#,
        ),
        (
            "---\nfield:\n  child: old\n---\n",
            r#"{"key":"field","value":"new"}"#,
        ),
    ] {
        let args = json::parse(args).unwrap();
        let old = apply_op(before, "frontmatter-set", Some(&args)).unwrap_err();
        let typed = apply_op(before, "frontmatter-set-typed", Some(&args)).unwrap_err();
        assert_eq!(old.message(), typed.message());
    }
}

#[test]
fn typed_nonfinite_numbers_refuse_before_returning_a_document() {
    for number in [f64::INFINITY, f64::NEG_INFINITY, f64::NAN] {
        let args = Value::Object(vec![
            ("key".into(), Value::Str("field".into())),
            ("value".into(), Value::Float(number)),
        ]);
        let error = apply_op(
            "---\nfield: old\n---\n",
            "frontmatter-set-typed",
            Some(&args),
        )
        .unwrap_err();
        assert!(error.message().contains("must be finite"));
    }
}
