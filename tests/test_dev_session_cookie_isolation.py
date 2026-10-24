def test_development_session_cookie_name_isolated_from_flask_default(tmp_path, monkeypatch):
    import app as presensi

    database = tmp_path / "session_cookie_isolation.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(database))
    monkeypatch.setenv("PRESENSI_DB_PATH", str(database))
    monkeypatch.setenv("FLASK_SECRET", "test-only-session-cookie-isolation")
    monkeypatch.setenv("ENABLE_SEED_DATA", "0")
    monkeypatch.setenv("HRIS_SESSION_COOKIE_NAME", "hris_saas_1_dev_session")

    application = presensi.create_app()

    assert application.config["SESSION_COOKIE_NAME"] == "hris_saas_1_dev_session"
    assert application.config["SESSION_COOKIE_NAME"] != "session"
    assert database.is_file()

    with application.test_client() as client:
        with client.session_transaction() as flask_session:
            flask_session["cookie_isolation_probe"] = True
        assert client.get_cookie("hris_saas_1_dev_session") is not None
        assert client.get_cookie("session") is None

    monkeypatch.delenv("HRIS_SESSION_COOKIE_NAME")
    default_application = presensi.create_app()
    assert default_application.config["SESSION_COOKIE_NAME"] == "session"
