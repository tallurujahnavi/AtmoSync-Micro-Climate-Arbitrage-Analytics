"""
test_role_views.py – Unit tests verifying strict RBAC separation across all three personas.
"""

import ast
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "views"))


VIEW_FILES = {
    "Commodities Trader": os.path.join(os.path.dirname(__file__), "..", "src", "views", "cold_chain_view.py"),
    "Agronomist": os.path.join(os.path.dirname(__file__), "..", "src", "views", "agro_view.py"),
    "Supply Chain Analyst": os.path.join(os.path.dirname(__file__), "..", "src", "views", "supply_chain_view.py"),
}


class TestRoleViewSeparation(unittest.TestCase):

    def test_all_view_modules_importable(self):
        import auth_view
        import cold_chain_view
        import agro_view
        import supply_chain_view
        self.assertTrue(callable(auth_view.render_auth_page))
        self.assertTrue(callable(cold_chain_view.render_cold_chain_view))
        self.assertTrue(callable(agro_view.render_agro_suitability_view))
        self.assertTrue(callable(supply_chain_view.render_supply_chain_view))

    def test_views_have_distinct_non_overlapping_tabs(self):
        tab_sets = {}
        for role, path in VIEW_FILES.items():
            with open(path, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
            tabs_found = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "tabs":
                    if node.args and isinstance(node.args[0], ast.List):
                        for elt in node.args[0].elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                tabs_found.add(elt.value)
            self.assertGreaterEqual(len(tabs_found), 5, f"{role} must define >= 5 exclusive tabs")
            tab_sets[role] = tabs_found

        # Verify zero overlap across all pairs of role workspaces
        self.assertEqual(tab_sets["Commodities Trader"] & tab_sets["Agronomist"], set())
        self.assertEqual(tab_sets["Commodities Trader"] & tab_sets["Supply Chain Analyst"], set())
        self.assertEqual(tab_sets["Agronomist"] & tab_sets["Supply Chain Analyst"], set())

    def test_app_py_strict_rbac_routing(self):
        app_path = os.path.join(os.path.dirname(__file__), "..", "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("ROLE_WORKSPACE_MAP", src)
        self.assertIn("render_cold_chain_view", src)
        self.assertIn("render_agro_suitability_view", src)
        self.assertIn("render_supply_chain_view", src)
        # Ensure shared analytical switcher radio was removed
        self.assertNotIn("st.sidebar.radio", src)

    def test_src_module_registry_complete(self):
        import __init__ as pkg
        self.assertTrue(hasattr(pkg, "MODULE_REGISTRY"))
        self.assertGreaterEqual(len(pkg.MODULE_REGISTRY), 19)
        for mod_name in pkg.MODULE_REGISTRY:
            __import__(mod_name)

    def test_role_views_include_export_controls(self):
        for role, path in VIEW_FILES.items():
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("download_button", content, f"{role} view should expose CSV/report export")

    def test_app_py_has_unique_role_themes(self):
        app_path = os.path.join(os.path.dirname(__file__), "..", "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("ROLE_THEME_CONFIG", src)
        for role in ["Commodities Trader", "Agronomist", "Supply Chain Analyst"]:
            self.assertIn(f'"{role}"', src)

    def test_role_views_include_filters_and_caching(self):
        with open(VIEW_FILES["Commodities Trader"], "r", encoding="utf-8") as f:
            trader_src = f.read()
        with open(VIEW_FILES["Supply Chain Analyst"], "r", encoding="utf-8") as f:
            sc_src = f.read()
        with open(VIEW_FILES["Agronomist"], "r", encoding="utf-8") as f:
            agro_src = f.read()

        self.assertIn("trader_comm_filter", trader_src)
        self.assertIn("sc_corridor_filter", sc_src)
        self.assertIn("cache_resource", agro_src)
        self.assertIn("agro_season_filter", agro_src)

    def test_requirements_txt_includes_core_dependencies(self):
        req_path = os.path.join(os.path.dirname(__file__), "..", "requirements.txt")
        with open(req_path, "r", encoding="utf-8") as f:
            req_text = f.read().lower()
        for pkg in ["streamlit", "pandas", "numpy", "plotly", "scikit-learn", "scipy"]:
            self.assertIn(pkg, req_text, f"{pkg} must be listed in requirements.txt")

    def test_no_deprecated_use_container_width_in_views(self):
        app_path = os.path.join(os.path.dirname(__file__), "..", "app.py")
        all_ui_files = [app_path, os.path.join(os.path.dirname(__file__), "..", "src", "views", "auth_view.py")]
        all_ui_files.extend(VIEW_FILES.values())
        for path in all_ui_files:
            with open(path, "r", encoding="utf-8") as f:
                self.assertNotIn("use_container_width", f.read(), f"Deprecated use_container_width found in {path}")

    def test_app_py_has_role_quick_pulse(self):
        app_path = os.path.join(os.path.dirname(__file__), "..", "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("Role Quick-Pulse", src)
        self.assertIn("get_alert_history", src)
        self.assertIn("GLOBAL_AUDIT_LEDGER", src)

    def test_audit_ledger_recent_events_formatting(self):
        from audit_logger import SecurityAuditLedger
        ledger = SecurityAuditLedger()
        ledger.log_event("test@atmosync.org", "Supply Chain Analyst", "EXPORT", "RPT-1", "ALLOWED")
        recent = ledger.get_recent_events(limit=5)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0]["Action"], "EXPORT")
        self.assertTrue(recent[0]["Hash"].endswith("…"))

    def test_release_docs_and_changelog_present(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        for rel_path in [
            "CHANGELOG.md",
            os.path.join("docs", "MODULE_REFERENCE.md"),
            os.path.join("docs", "VIVA_QA.md"),
            os.path.join("docs", "PROJECT_REPORT.md"),
        ]:
            self.assertTrue(os.path.isfile(os.path.join(root, rel_path)), f"Missing {rel_path}")

    def test_trader_session_reroute_tracking(self):
        with open(VIEW_FILES["Commodities Trader"], "r", encoding="utf-8") as f:
            trader_src = f.read()
        self.assertIn("rerouted_containers", trader_src)
        self.assertIn("Approved this session", trader_src)

    def test_profit_and_alert_csv_exports_present(self):
        with open(VIEW_FILES["Commodities Trader"], "r", encoding="utf-8") as f:
            trader_src = f.read()
        with open(VIEW_FILES["Agronomist"], "r", encoding="utf-8") as f:
            agro_src = f.read()
        self.assertIn("atmosync_alert_history.csv", trader_src)
        self.assertIn("_profit_rankings.csv", agro_src)

    def test_supply_chain_map_syncs_with_filters_and_clean_auth_defaults(self):
        with open(VIEW_FILES["Supply Chain Analyst"], "r", encoding="utf-8") as f:
            sc_src = f.read()
        self.assertIn("map_df = fleet_df[fleet_df[\"container_id\"].isin(filtered_gdf[\"Container\"])]", sc_src)

        auth_path = os.path.join(os.path.dirname(__file__), "..", "src", "auth.py")
        with open(auth_path, "r", encoding="utf-8") as f:
            auth_src = f.read()
        self.assertNotIn("B.Tech", auth_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
