def test_v1_cultivar_has_new_optional_field(client, auth_headers):
    assert "description" in response.json()