import app as a

def client(tmp_path, user, company):
    a.app.config["DB"] = str(tmp_path / "t.db")
    c = a.app.test_client()
    c.get("/login")
    post(c, "/login", username=user, password="password123", company=company, mode="create")
    c.get("/")
    return c

def post(c, url, **data):
    with c.session_transaction() as s:
        data["csrf"] = s["csrf"]
    return c.post(url, data=data)

def test_companies_are_isolated(tmp_path):
    one = client(tmp_path, "one", "One Co")
    post(one, "/workers", name="Ramu")
    two = client(tmp_path, "two", "Two Co")
    assert "Ramu" not in two.get("/").text
    assert post(two, "/mark/1", action="in").status_code == 404

def test_month_sheet(tmp_path):
    c = client(tmp_path, "one", "One Co")
    post(c, "/workers", name="Sita")
    c.get("/kiosk")
    post(c, "/mark/1", action="in")
    post(c, "/mark/1", action="out")
    post(c, "/login", username="one", password="password123", mode="login")
    assert "<td>P</td>" in c.get("/month").text
    assert "Sita" in c.get("/export.csv").text
