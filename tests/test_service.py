from app.service import extract_bill


def test_empty_invoice_does_not_capture_following_amount():
    result = extract_bill(
        "VENDOR: Cafe\nDATE: 2026-01-01\nINVOICE: \nAMOUNT: 450.00\nCATEGORY: meal\n"
    )

    assert result["invoice_number"] == ""
    assert result["amount"] == 450.0


def test_empty_vendor_is_preserved_and_date_is_extracted():
    result = extract_bill("VENDOR: \nDATE: 2026-01-01\nAMOUNT: 50.00\n")

    assert result["vendor"] == ""
    assert result["bill_date"] == "2026-01-01"


def test_empty_amount_is_not_invented_or_taken_from_next_field():
    result = extract_bill("VENDOR: Cafe\nAMOUNT: \nCATEGORY: meal\n")

    assert "amount" not in result
    assert result["category"] == "meal"


def test_missing_fields_are_omitted():
    result = extract_bill("VENDOR: Cafe\nAMOUNT: 25.00\n")

    assert result == {"vendor": "Cafe", "amount": 25.0}


def test_extra_horizontal_whitespace_and_crlf_are_handled():
    result = extract_bill(
        "  vendor \t: \t Green Cafe  \t\r\n"
        "DATE : 2026-01-01\r\n"
        "AMOUNT:\t1,234.50 \t\r\n"
    )

    assert result == {
        "vendor": "Green Cafe",
        "bill_date": "2026-01-01",
        "amount": 1234.5,
    }


def test_malformed_amount_is_omitted_without_affecting_other_fields():
    result = extract_bill("VENDOR: Cafe\nAMOUNT: 1O0.00\nCATEGORY: meal\n")

    assert "amount" not in result
    assert result["vendor"] == "Cafe"
    assert result["category"] == "meal"


def test_malformed_unlabeled_line_does_not_create_a_field():
    result = extract_bill("VENDOR Cafe\nDATE: 2026-01-01\n")

    assert "vendor" not in result
    assert result["bill_date"] == "2026-01-01"
