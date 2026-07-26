"""The push success message must not reprint the raw gateway URL when the
endpoint is already saved — `praxis connect` reads it from cloud.json, and the
raw run.app URL is infra detail we don't want to surface on every push."""
URL = "https://praxis-gateway-457338286117.us-central1.run.app"


def test_saved_session_hides_url():
    from surfaces.cli.commands.push import _consume_hint  # local: don't import the app singleton at collection
    assert _consume_hint({"url": URL, "token": "t"}, URL) == "praxis connect"


def test_no_saved_session_falls_back_to_explicit_url():
    from surfaces.cli.commands.push import _consume_hint
    # A partner who pushed via env vars has no cloud.json url — don't strand them.
    assert _consume_hint({}, URL) == f"praxis connect --remote {URL}"
