def test_rupees_to_paise_example():
    # Financial amounts are represented as integer paise to avoid float rounding.
    rupees = 50000
    amount_paise = rupees * 100
    assert amount_paise == 5_000_000
