from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from imdbinfo import services, transport
from imdbinfo.config import Settings, config, configure, next_proxy, reset_config
from imdbinfo.helpers import get_locale, get_proxy, set_locale, set_proxy
from imdbinfo.locale import _get_country_code_from_lang_locale


def test_settings_defaults():
    settings = Settings(_env_file=None)
    assert settings.locale == "en"
    assert settings.proxies is None


def test_configure_and_assignment_update_runtime_values():
    configure(locale="fr", proxies="http://proxy.example:8080")
    assert config.locale == "fr"
    assert config.proxies == {
        "http": "http://proxy.example:8080",
        "https": "http://proxy.example:8080",
    }

    config.proxies = {"https": "https://proxy.example:8443"}
    assert config.proxies == {"https": "https://proxy.example:8443"}


def test_locale_helpers_use_central_configuration():
    set_locale(" IT ")
    assert get_locale() == "it"
    assert _get_country_code_from_lang_locale() == "IT"


def test_proxy_helpers_share_the_central_configuration():
    set_proxy("http://proxy.example:8080")
    assert get_proxy() == config.proxies
    assert get_proxy()["https"] == "http://proxy.example:8080"

    set_proxy(None)
    assert config.proxies is None


def test_http_transports_receive_configured_proxy(monkeypatch):
    proxies = {"https": "http://proxy.example:8080"}
    config.proxies = proxies
    received = {}

    def fake_post(url, headers, json, proxies=None):
        received.update(proxies=proxies)
        return SimpleNamespace(status_code=200, json=dict)

    monkeypatch.setattr(transport.niquests, "post", fake_post, raising=False)

    services._request_graphql_url({}, "term", {"query": "{}"}, "https://example.test")

    assert received["proxies"] == proxies


@pytest.mark.parametrize(
    "field,value",
    [
        ("locale", "unsupported"),
        ("proxies", 123),
        ("proxies", "not-a-url"),
    ],
)
def test_settings_assignment_rejects_invalid_values(field, value):
    with pytest.raises(ValidationError):
        setattr(config, field, value)


def test_environment_variables_are_loaded_and_proxy_url_is_normalized(monkeypatch):
    monkeypatch.setenv("IMDBINFO_LOCALE", " IT ")
    monkeypatch.setenv("IMDBINFO_PROXIES", "http://proxy.example:8080")

    settings = Settings(_env_file=None)

    assert settings.locale == "it"
    assert settings.proxies == {
        "http": "http://proxy.example:8080",
        "https": "http://proxy.example:8080",
    }


def test_multiple_proxies_are_accepted_and_rotated_round_robin():
    configure(proxies=["http://proxy1.example:8080", "http://proxy2.example:8080"])
    assert config.proxies == [
        "http://proxy1.example:8080",
        "http://proxy2.example:8080",
    ]

    assert next_proxy() == {
        "http": "http://proxy1.example:8080",
        "https": "http://proxy1.example:8080",
    }
    assert next_proxy() == {
        "http": "http://proxy2.example:8080",
        "https": "http://proxy2.example:8080",
    }
    assert next_proxy() == {
        "http": "http://proxy1.example:8080",
        "https": "http://proxy1.example:8080",
    }
    reset_config()


def test_multiple_proxies_can_mix_urls_and_protocol_mappings():
    configure(
        proxies=[
            "socks5://proxy1.example:1080",
            {"http": "http://proxy2.example:8080", "https": "https://proxy2.example:8443"},
        ]
    )
    assert next_proxy() == {
        "http": "socks5://proxy1.example:1080",
        "https": "socks5://proxy1.example:1080",
    }
    assert next_proxy() == {
        "http": "http://proxy2.example:8080",
        "https": "https://proxy2.example:8443",
    }
    reset_config()


def test_environment_variables_load_json_proxy_list(monkeypatch):
    monkeypatch.setenv(
        "IMDBINFO_PROXIES",
        '["http://proxy1.example:8080", "http://proxy2.example:8080"]',
    )

    settings = Settings(_env_file=None)

    assert settings.proxies == [
        "http://proxy1.example:8080",
        "http://proxy2.example:8080",
    ]


@pytest.mark.parametrize(
    "value",
    [
        [],
        ["not-a-url"],
        [123],
        {"http": "not-a-url"},
    ],
)
def test_invalid_proxy_lists_are_rejected(value):
    with pytest.raises(ValidationError):
        config.proxies = value


def test_graphql_transport_rotates_configured_proxies(monkeypatch):
    configure(proxies=["http://proxy1.example:8080", "http://proxy2.example:8080"])
    received = []

    def fake_post(url, headers, json, proxies=None):
        received.append(proxies)
        return SimpleNamespace(status_code=200, json=dict)

    monkeypatch.setattr(transport.niquests, "post", fake_post, raising=False)

    services._request_graphql_url({}, "term1", {"query": "{}"}, "https://example.test")
    services._request_graphql_url({}, "term2", {"query": "{}"}, "https://example.test")

    assert received == [
        {"http": "http://proxy1.example:8080", "https": "http://proxy1.example:8080"},
        {"http": "http://proxy2.example:8080", "https": "http://proxy2.example:8080"},
    ]
    reset_config()


def test_reset_config_restores_import_time_values():
    reset_config()
    initial_locale = config.locale
    initial_proxies = config.proxies
    configure(locale="it", proxies="http://proxy.example:8080")

    reset_config()

    assert config.locale == initial_locale
    assert config.proxies == initial_proxies
