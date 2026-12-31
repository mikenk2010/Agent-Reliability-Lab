from partialdata.power import parse


def test_parse_reads_timestamp_and_watts():
    text = '"PowerTelemetryData" = {"SystemLoad"=25846}\n "UpdateTime" = 1798709844'
    assert parse(text) == (1798709844, 25.846)


def test_parse_returns_none_without_a_sensor():
    assert parse("no battery here") is None
