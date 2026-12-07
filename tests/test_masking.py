from telemetry_demo.masking import mask


def test_mask():
    assert mask("arn:aws:iam::123456789012:role/x") == "arn:aws:iam::<ACCOUNT>:role/x"
    assert mask("space 1234-5678-9012") == "space <ACCOUNT>"
    assert mask("a 123456789012 b 234567890123") == "a <ACCOUNT> b <ACCOUNT>"
    assert mask("ts 1765105264123") == "ts 1765105264123"  # 13 digits: not an account number
