from app.seed.initial_data import random_password


def test_random_password_is_random_and_sufficient_length():
    a = random_password()
    b = random_password()
    assert len(a) == 24
    assert a != b


def test_bootstrap_will_not_store_plaintext_in_model():
    from app.core.security import hash_password, verify_password
    pwd = random_password()
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed)
