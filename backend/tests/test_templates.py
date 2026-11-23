from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_prompt_templates_crud():
    # List seeded
    list_res = client.get("/prompt-templates")
    assert list_res.status_code == 200
    initial = list_res.json()
    assert isinstance(initial, list)
    assert len(initial) > 0

    # Create new
    payload = {
        "title": "Custom Test Template",
        "description": "For unit testing",
        "category": "Testing",
        "template": "Please test {{target}}",
    }
    create_res = client.post("/prompt-templates", json=payload)
    assert create_res.status_code == 201
    tpl = create_res.json()
    assert tpl["title"] == "Custom Test Template"
    new_id = tpl["id"]

    # Delete
    del_res = client.delete(f"/prompt-templates/{new_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    # Verify 404
    del_res_again = client.delete(f"/prompt-templates/{new_id}")
    assert del_res_again.status_code == 404
