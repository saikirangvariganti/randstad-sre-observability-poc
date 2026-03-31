"""Integration tests validating configuration file structure and correctness."""
import json
import os
import pytest
import yaml

PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def load_yaml(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return yaml.safe_load(f)


def load_json(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return json.load(f)


class TestPrometheusConfig:
    """Validate Prometheus configuration files."""

    def test_prometheus_yml_has_scrape_configs(self):
        config = load_yaml("prometheus/prometheus.yml")
        assert "scrape_configs" in config
        assert len(config["scrape_configs"]) > 0

    def test_prometheus_yml_has_rule_files(self):
        config = load_yaml("prometheus/prometheus.yml")
        assert "rule_files" in config
        assert "rules/recording_rules.yml" in config["rule_files"]
        assert "rules/alerting_rules.yml" in config["rule_files"]

    def test_prometheus_yml_has_alertmanager(self):
        config = load_yaml("prometheus/prometheus.yml")
        assert "alerting" in config
        assert "alertmanagers" in config["alerting"]

    def test_recording_rules_has_groups(self):
        config = load_yaml("prometheus/rules/recording_rules.yml")
        assert "groups" in config
        assert len(config["groups"]) >= 2

    def test_recording_rules_golden_signals_group(self):
        config = load_yaml("prometheus/rules/recording_rules.yml")
        group_names = [g["name"] for g in config["groups"]]
        assert "sre_golden_signals" in group_names

    def test_recording_rules_slo_group(self):
        config = load_yaml("prometheus/rules/recording_rules.yml")
        group_names = [g["name"] for g in config["groups"]]
        assert "slo_calculations" in group_names

    def test_alerting_rules_has_groups(self):
        config = load_yaml("prometheus/rules/alerting_rules.yml")
        assert "groups" in config
        assert len(config["groups"]) >= 3

    def test_alerting_rules_have_severity_labels(self):
        config = load_yaml("prometheus/rules/alerting_rules.yml")
        for group in config["groups"]:
            for rule in group["rules"]:
                assert "severity" in rule.get("labels", {}), \
                    f"Alert {rule.get('alert', 'unknown')} missing severity label"

    def test_federation_config_valid(self):
        config = load_yaml("prometheus/federation/federation_config.yml")
        assert "scrape_configs" in config
        for sc in config["scrape_configs"]:
            assert sc["metrics_path"] == "/federate"
            assert sc["honor_labels"] is True


class TestGrafanaDashboards:
    """Validate Grafana dashboard JSON files."""

    def test_golden_signals_dashboard_structure(self):
        data = load_json("grafana/dashboards/sre_golden_signals.json")
        assert "dashboard" in data
        assert "panels" in data["dashboard"]
        assert len(data["dashboard"]["panels"]) == 4

    def test_golden_signals_has_all_signals(self):
        data = load_json("grafana/dashboards/sre_golden_signals.json")
        panel_titles = [p["title"] for p in data["dashboard"]["panels"]]
        assert any("Latency" in t for t in panel_titles)
        assert any("Traffic" in t for t in panel_titles)
        assert any("Error" in t for t in panel_titles)
        assert any("Saturation" in t for t in panel_titles)

    def test_slo_burn_rate_dashboard_structure(self):
        data = load_json("grafana/dashboards/slo_burn_rate.json")
        assert "dashboard" in data
        assert len(data["dashboard"]["panels"]) >= 4

    def test_dashboards_have_uid(self):
        for fname in ["sre_golden_signals.json", "slo_burn_rate.json"]:
            data = load_json(f"grafana/dashboards/{fname}")
            assert "uid" in data["dashboard"]


class TestElasticsearchConfig:
    """Validate Elasticsearch configuration files."""

    def test_index_template_has_mappings(self):
        data = load_json("elk/elasticsearch/index_template.json")
        assert "template" in data
        assert "mappings" in data["template"]

    def test_index_template_has_timestamp_field(self):
        data = load_json("elk/elasticsearch/index_template.json")
        props = data["template"]["mappings"]["properties"]
        assert "@timestamp" in props
        assert props["@timestamp"]["type"] == "date"

    def test_index_template_has_ilm_setting(self):
        data = load_json("elk/elasticsearch/index_template.json")
        settings = data["template"]["settings"]
        assert "index.lifecycle.name" in settings

    def test_ilm_policy_has_all_phases(self):
        data = load_json("elk/elasticsearch/ilm_policy.json")
        phases = data["policy"]["phases"]
        assert "hot" in phases
        assert "warm" in phases
        assert "cold" in phases
        assert "delete" in phases

    def test_ilm_hot_phase_has_rollover(self):
        data = load_json("elk/elasticsearch/ilm_policy.json")
        hot = data["policy"]["phases"]["hot"]
        assert "rollover" in hot["actions"]


class TestAlertingConfig:
    """Validate alerting configuration files."""

    def test_pagerduty_config_has_routes(self):
        config = load_yaml("alerting/pagerduty_integration.yml")
        assert "route" in config
        assert "routes" in config["route"]

    def test_pagerduty_config_has_receivers(self):
        config = load_yaml("alerting/pagerduty_integration.yml")
        assert "receivers" in config
        assert len(config["receivers"]) >= 3

    def test_pagerduty_config_has_inhibit_rules(self):
        config = load_yaml("alerting/pagerduty_integration.yml")
        assert "inhibit_rules" in config

    def test_escalation_policy_has_policies(self):
        config = load_yaml("alerting/escalation_policy.yml")
        assert "policies" in config
        assert len(config["policies"]) >= 2

    def test_escalation_policy_has_schedules(self):
        config = load_yaml("alerting/escalation_policy.yml")
        assert "on_call_schedules" in config
        assert len(config["on_call_schedules"]) >= 2


class TestProjectStructure:
    """Validate overall project structure."""

    def test_readme_exists(self):
        assert os.path.isfile(os.path.join(PROJECT_ROOT, "README.md"))

    def test_requirements_exists(self):
        assert os.path.isfile(os.path.join(PROJECT_ROOT, "requirements.txt"))

    def test_minimum_file_count(self):
        file_count = 0
        for root, dirs, files in os.walk(PROJECT_ROOT):
            # Skip __pycache__ and .git
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
            file_count += len(files)
        assert file_count >= 20, f"Expected 20+ files, found {file_count}"
