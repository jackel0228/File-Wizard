from file_wizard.common import format_size, parse_extensions


def test_parse_extensions_handles_spaces_dots_and_case():
    # The old parser turned " .min" into ". .min", so only the first default
    # CAD extension ever matched.
    assert parse_extensions(".ppf, .min, .nc, .sldprt") == [".ppf", ".min", ".nc", ".sldprt"]
    assert parse_extensions("PPF,min ; .NC,,") == [".ppf", ".min", ".nc"]


def test_parse_extensions_empty_means_no_filter():
    assert parse_extensions("") is None
    assert parse_extensions("  , ,") is None


def test_format_size():
    assert format_size(512) == "0.5 KB"
    assert format_size(5 * 1024 * 1024) == "5.0 MB"
    assert format_size(3 * 1024 ** 3) == "3.00 GB"
