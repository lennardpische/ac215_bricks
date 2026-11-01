from trainer.single_shot import clean


def test_clean_brickspec_and_program():
    assert clean('Here:\n```json\n{"tiers": [{"top_m": 10}]}\n```') == '{"tiers": [{"top_m": 10}]}'
    assert clean('{"tiers": []} trailing') == '{"tiers": []}'
    assert clean("ok\nmodule.exports = 1;").startswith("module.exports")
